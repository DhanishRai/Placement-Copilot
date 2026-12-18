"""Member 3 LangGraph orchestration for the Placement Copilot pipeline.

LangGraph extracts the resume, runs profiling and market research in parallel,
and joins both outputs before gap analysis, mentoring and report assembly.
Failed nodes retain their errors and terminate without a report.

Uses ``langgraph.graph.StateGraph`` when ``langgraph`` is installed, and falls
back to a compatible local StateGraph runner when ``langgraph`` is not yet
installed in the environment (disclosing ``graph_backend='local_fallback'``).
"""

from __future__ import annotations

import asyncio
import operator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, get_type_hints

from app.agents.gap_agent import SkillGapReport, analyze_gaps
from app.agents.mentor_agent import LearningRoadmap, LLMJsonClient, build_roadmap
from app.intelligence.skill_matcher import SemanticSkillMatcher, _to_dict
from app.workflow.exceptions import (
    CareerWorkflowError,
    InsufficientMarketDataError,
    InvalidAgentOutputError,
    InvalidStudentProfileError,
    MarketProviderFailureError,
    MentorGenerationFailureError,
    ResumeExtractionFailureError,
    SemanticModelUnavailabilityError,
    WorkflowExecutionFailureError,
)
from app.workflow.state import CareerReport, CareerWorkflowState, WorkflowError

try:  # pragma: no cover - exercised when langgraph is installed
    from langgraph.graph import END as _LG_END
    from langgraph.graph import START as _LG_START
    from langgraph.graph import StateGraph as _LGStateGraph

    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False
    _LG_START = "__start__"
    _LG_END = "__end__"
    _LGStateGraph = None


class WorkflowDependencyError(RuntimeError):
    """Raised when a required upstream Member 2 dependency is not available."""


@dataclass
class WorkflowDependencies:
    """Injectable dependencies for Member 2 upstream nodes and Member 3 agents."""

    extract_resume: Callable[[Any], Any] | None = None
    profile_resume: Callable[[str], Any] | None = None
    research_market: Callable[[str, str | None], Any] | None = None
    analyze_gaps_fn: Callable[..., SkillGapReport] = analyze_gaps
    build_roadmap_fn: Callable[..., LearningRoadmap] = build_roadmap
    semantic_matcher: SemanticSkillMatcher | None = None
    llm_client: LLMJsonClient | None = None


def _resolve_extractor(deps: WorkflowDependencies) -> Callable[[Any], Any]:
    if deps.extract_resume is not None:
        return deps.extract_resume
    try:
        from app.resume.extractor import extract_resume  # type: ignore[import-not-found]

        return extract_resume
    except ImportError as exc:
        raise WorkflowDependencyError(
            "Member 2 resume extractor (app.resume.extractor.extract_resume) is unavailable."
        ) from exc


def _resolve_profiler(deps: WorkflowDependencies) -> Callable[[str], Any]:
    if deps.profile_resume is not None:
        return deps.profile_resume
    try:
        from app.agents.profiler import profile_resume  # type: ignore[import-not-found]

        return profile_resume
    except ImportError as exc:
        raise WorkflowDependencyError(
            "Member 2 profiler agent (app.agents.profiler.profile_resume) is unavailable."
        ) from exc


def _resolve_market_researcher(deps: WorkflowDependencies) -> Callable[[str, str | None], Any]:
    if deps.research_market is not None:
        return deps.research_market
    try:
        from app.market import research_market  # type: ignore[import-not-found]

        return research_market
    except ImportError as exc:
        raise WorkflowDependencyError(
            "Member 2 market research module (app.market.research_market) is unavailable."
        ) from exc


def _merge_state_update(state: dict[str, Any], update: dict[str, Any]) -> None:
    """Merge node output into state, honoring list-append semantics for reducer keys."""
    reducer_keys = {"errors", "warnings", "execution_trace"}
    for key, val in update.items():
        if key in reducer_keys and isinstance(val, list):
            existing = list(state.get(key, []) or [])
            state[key] = existing + val
        else:
            state[key] = val


class _LocalCompiledGraph:
    """Lightweight StateGraph runner matching LangGraph's invoke() & parallel fan-out."""

    def __init__(self, nodes: dict[str, Callable[[CareerWorkflowState], dict[str, Any]]]) -> None:
        self._nodes = nodes
        self.backend = "local_fallback"

    def invoke(self, initial_state: CareerWorkflowState) -> CareerWorkflowState:
        state: dict[str, Any] = {
            "status": "running",
            "errors": [],
            "warnings": [],
            "execution_trace": [],
            "career_report": None,
            **dict(initial_state),
        }

        # Branch A: resume_extraction -> (if ok) profiler
        def _run_profiling_branch() -> list[dict[str, Any]]:
            updates: list[dict[str, Any]] = []
            res_ext = self._nodes["resume_extraction"](state)  # type: ignore[arg-type]
            updates.append(res_ext)
            if not res_ext.get("errors"):
                temp_state = dict(state)
                _merge_state_update(temp_state, res_ext)
                res_prof = self._nodes["profiler"](temp_state)  # type: ignore[arg-type]
                updates.append(res_prof)
            return updates

        # Branch B: market_research (independent, runs in parallel)
        def _run_market_branch() -> dict[str, Any]:
            return self._nodes["market_research"](state)  # type: ignore[arg-type]

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_prof = pool.submit(_run_profiling_branch)
            fut_mkt = pool.submit(_run_market_branch)
            for upd in fut_prof.result():
                _merge_state_update(state, upd)
            _merge_state_update(state, fut_mkt.result())

        # Conditional gate before gap_analysis
        if state.get("errors") or not state.get("student_profile") or not state.get("market_research"):
            state["status"] = "failed"
            state["career_report"] = None
            return state  # type: ignore[return-value]

        _merge_state_update(state, self._nodes["gap_analysis"](state))  # type: ignore[arg-type]
        if state.get("errors") or not state.get("gap_report"):
            state["status"] = "failed"
            state["career_report"] = None
            return state  # type: ignore[return-value]

        _merge_state_update(state, self._nodes["mentor"](state))  # type: ignore[arg-type]
        if state.get("errors") or not state.get("roadmap"):
            state["status"] = "failed"
            state["career_report"] = None
            return state  # type: ignore[return-value]

        _merge_state_update(state, self._nodes["assemble_report"](state))  # type: ignore[arg-type]
        return state  # type: ignore[return-value]


def build_workflow_graph(dependencies: WorkflowDependencies | None = None) -> Any:
    """Build and compile the Member 3 multi-agent orchestration graph."""
    deps = dependencies or WorkflowDependencies()

    def resume_extraction_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["resume_extraction"]
        raw_text = state.get("resume_text")
        if isinstance(raw_text, str) and raw_text.strip():
            return {
                "resume_text": raw_text.strip(),
                "resume_result": {"text": raw_text.strip(), "source": "direct_text"},
                "execution_trace": trace,
            }

        resume_input = state.get("resume_input")
        if resume_input is None:
            return {
                "errors": [
                    WorkflowError(
                        node="resume_extraction",
                        error_type="ValidationError",
                        message="Neither resume_text nor resume_input was provided.",
                    )
                ],
                "execution_trace": trace,
            }

        try:
            extractor = _resolve_extractor(deps)
            result = extractor(resume_input)
            if isinstance(result, str):
                text = result.strip()
                res_dict = {"text": text}
            else:
                res_dict = _to_dict(result)
                text = str(res_dict.get("cleaned_text") or res_dict.get("text") or "").strip()
            if not text:
                raise ValueError("Extracted resume text is empty.")
            return {
                "resume_text": text,
                "resume_result": res_dict,
                "execution_trace": trace,
            }
        except Exception as exc:
            return {
                "errors": [
                    WorkflowError(
                        node="resume_extraction",
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                ],
                "execution_trace": trace,
            }

    def profiler_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["profiler"]
        resume_text = state.get("resume_text")
        if not isinstance(resume_text, str) or not resume_text.strip():
            return {
                "errors": [
                    WorkflowError(
                        node="profiler",
                        error_type="MissingUpstreamData",
                        message="Cannot run profiler without extracted resume_text.",
                    )
                ],
                "execution_trace": trace,
            }

        try:
            profiler = _resolve_profiler(deps)
            raw_profile = profiler(resume_text)
            profile_dict = _to_dict(raw_profile)
            if not isinstance(profile_dict.get("skills"), list):
                raise ValueError("Profiler output missing 'skills' list.")
            return {
                "student_profile": profile_dict,
                "execution_trace": trace,
            }
        except Exception as exc:
            return {
                "errors": [
                    WorkflowError(
                        node="profiler",
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                ],
                "execution_trace": trace,
            }

    def market_research_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["market_research"]
        target_role = str(state.get("target_role") or "").strip()
        if not target_role:
            return {
                "errors": [
                    WorkflowError(
                        node="market_research",
                        error_type="ValidationError",
                        message="target_role must be a non-empty string.",
                    )
                ],
                "execution_trace": trace,
            }

        try:
            researcher = _resolve_market_researcher(deps)
            raw_market = researcher(target_role, state.get("target_location"))
            market_dict = _to_dict(raw_market)
            if not isinstance(market_dict.get("market_skills"), list):
                raise ValueError("Market research output missing 'market_skills' list.")
            sample_size = market_dict.get("sample_size")
            if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size < 0:
                raise ValueError("Market research output missing valid non-negative 'sample_size'.")
            return {
                "market_research": market_dict,
                "execution_trace": trace,
            }
        except Exception as exc:
            return {
                "errors": [
                    WorkflowError(
                        node="market_research",
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                ],
                "execution_trace": trace,
            }

    def gap_analysis_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["gap_analysis"]
        if state.get("errors") or not state.get("student_profile") or not state.get("market_research"):
            return {
                "errors": [
                    WorkflowError(
                        node="gap_analysis",
                        error_type="MissingUpstreamData",
                        message="Gap analysis requires valid student_profile and market_research.",
                    )
                ],
                "execution_trace": trace,
            }

        try:
            report = deps.analyze_gaps_fn(
                state["student_profile"],
                state["market_research"],
                semantic_matcher=deps.semantic_matcher,
            )
            if not isinstance(report, SkillGapReport):
                raise TypeError("analyze_gaps must return a SkillGapReport.")
            return {
                "gap_report": report,
                "warnings": list(report.warnings),
                "execution_trace": trace,
            }
        except Exception as exc:
            return {
                "errors": [
                    WorkflowError(
                        node="gap_analysis",
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                ],
                "execution_trace": trace,
            }

    def mentor_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["mentor"]
        gap_report = state.get("gap_report")
        if state.get("errors") or gap_report is None:
            return {
                "errors": [
                    WorkflowError(
                        node="mentor",
                        error_type="MissingUpstreamData",
                        message="Mentor node requires a valid SkillGapReport.",
                    )
                ],
                "execution_trace": trace,
            }

        try:
            roadmap = deps.build_roadmap_fn(
                gap_report,
                state.get("available_hours_per_week"),
                use_llm=bool(state.get("use_llm", False)),
                llm_client=deps.llm_client,
            )
            if not isinstance(roadmap, LearningRoadmap) or len(roadmap.weeks) != 8:
                raise ValueError("Mentor node must return an 8-week LearningRoadmap.")
            return {
                "roadmap": roadmap,
                "warnings": [w for w in roadmap.warnings if w not in (state.get("warnings") or [])],
                "execution_trace": trace,
            }
        except Exception as exc:
            return {
                "errors": [
                    WorkflowError(
                        node="mentor",
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                ],
                "execution_trace": trace,
            }

    def assemble_report_node(state: CareerWorkflowState) -> dict[str, Any]:
        trace = ["assemble_report"]
        gap_report = state.get("gap_report")
        roadmap = state.get("roadmap")
        student_profile = state.get("student_profile")
        market_research = state.get("market_research")

        if (
            state.get("errors")
            or gap_report is None
            or roadmap is None
            or student_profile is None
            or market_research is None
        ):
            return {
                "status": "failed",
                "career_report": None,
                "errors": [
                    WorkflowError(
                        node="assemble_report",
                        error_type="MissingUpstreamData",
                        message="Cannot assemble CareerReport after upstream failure.",
                    )
                ],
                "execution_trace": trace,
            }

        merged_warnings: list[str] = []
        for w in [*(state.get("warnings") or []), *gap_report.warnings, *roadmap.warnings]:
            if isinstance(w, str) and w and w not in merged_warnings:
                merged_warnings.append(w)

        report = CareerReport(
            student_id=gap_report.student_id,
            target_role=gap_report.target_role,
            target_location=state.get("target_location"),
            readiness_score=gap_report.readiness_score,
            scoring_method=gap_report.scoring_method,
            student_profile=student_profile,
            market_research=market_research,
            gap_report=gap_report,
            roadmap=roadmap,
            warnings=merged_warnings,
            data_mode=gap_report.data_mode,
            generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )
        return {
            "status": "completed",
            "career_report": report,
            "execution_trace": trace,
        }

    nodes = {
        "resume_extraction": resume_extraction_node,
        "profiler": profiler_node,
        "market_research": market_research_node,
        "gap_analysis": gap_analysis_node,
        "mentor": mentor_node,
        "assemble_report": assemble_report_node,
    }

    if HAS_LANGGRAPH and _LGStateGraph is not None:  # pragma: no cover
        builder = _LGStateGraph(CareerWorkflowState)
        for name, fn in nodes.items():
            builder.add_node(name, fn)

        def validate_inputs(state: CareerWorkflowState) -> dict[str, Any]:
            if state.get("errors"):
                return {}
            for field, node in (("student_profile", "profiler"), ("market_research", "market_research")):
                if state.get(field) is None:
                    return {"errors": [WorkflowError(node, "MissingUpstreamData", f"Missing {field}.")]}
            return {}

        builder.add_node("validate_inputs", validate_inputs)
        builder.add_node("failed", lambda state: {"status": "failed", "career_report": None})
        builder.add_edge(_LG_START, "resume_extraction")
        builder.add_conditional_edges(
            "resume_extraction",
            lambda state: "failed" if state.get("errors") else ["profiler", "market_research"],
            ["failed", "profiler", "market_research"],
        )
        builder.add_edge(["profiler", "market_research"], "validate_inputs")
        builder.add_conditional_edges(
            "validate_inputs",
            lambda state: "failed" if state.get("errors") else "gap_analysis",
            ["failed", "gap_analysis"],
        )
        builder.add_conditional_edges(
            "gap_analysis",
            lambda state: "failed" if state.get("errors") or not state.get("gap_report") else "mentor",
            ["failed", "mentor"],
        )
        builder.add_conditional_edges(
            "mentor",
            lambda state: "failed" if state.get("errors") or not state.get("roadmap") else "assemble_report",
            ["failed", "assemble_report"],
        )
        builder.add_edge("failed", _LG_END)
        builder.add_edge("assemble_report", _LG_END)
        compiled = builder.compile()
        compiled.backend = "langgraph"
        return compiled

    return _LocalCompiledGraph(nodes)


def _raise_typed_workflow_error(errors: list[WorkflowError]) -> None:
    """Map the first WorkflowError into an approved typed CareerWorkflowError."""
    if not errors:
        raise WorkflowExecutionFailureError("Workflow execution failed without a specific error.")

    err = errors[0]
    if err.node == "resume_extraction":
        raise ResumeExtractionFailureError(err.message, node=err.node, details=err.to_dict())
    if err.node == "profiler":
        raise InvalidStudentProfileError(err.message, node=err.node, details=err.to_dict())
    if err.node == "market_research":
        raise MarketProviderFailureError(err.message, node=err.node, details=err.to_dict())
    if err.node == "gap_analysis":
        if err.error_type in {"TypeError", "ValueError"}:
            raise InvalidAgentOutputError(err.message, node=err.node, details=err.to_dict())
        raise WorkflowExecutionFailureError(err.message, node=err.node, details=err.to_dict())
    if err.node == "mentor":
        if err.error_type in {"TypeError", "ValueError"}:
            raise InvalidAgentOutputError(err.message, node=err.node, details=err.to_dict())
        raise MentorGenerationFailureError(err.message, node=err.node, details=err.to_dict())
    raise WorkflowExecutionFailureError(err.message, node=err.node, details=err.to_dict())


def run_career_workflow_state(
    initial_state: CareerWorkflowState,
    *,
    dependencies: WorkflowDependencies | None = None,
) -> CareerWorkflowState:
    """Compile and invoke the Career Copilot workflow graph, returning raw state."""
    graph = build_workflow_graph(dependencies)
    return graph.invoke(initial_state)


def run_career_workflow(
    file_bytes: bytes,
    filename: str,
    target_role: str,
    location: str | None = None,
    hours_per_week: float | int | None = None,
    *,
    use_llm: bool = False,
    allow_synthetic_data: bool = False,
    require_sufficient_market_data: bool = False,
    require_semantic: bool = False,
    dependencies: WorkflowDependencies | None = None,
) -> CareerReport:
    """Agreed synchronous Python workflow entry point returning a validated CareerReport.

    Raises typed ``CareerWorkflowError`` subclasses on failure; never converts failed
    upstream operations into fabricated successful reports, and never silently
    substitutes synthetic fixtures when ``allow_synthetic_data=False``.
    """
    if not isinstance(file_bytes, (bytes, bytearray)) or len(file_bytes) == 0:
        raise ResumeExtractionFailureError(
            "file_bytes must be a non-empty bytes payload.",
            node="resume_extraction",
        )
    if not isinstance(filename, str) or not filename.strip():
        raise ResumeExtractionFailureError(
            "filename must be a non-empty string.",
            node="resume_extraction",
        )
    if not isinstance(target_role, str) or not target_role.strip():
        raise WorkflowExecutionFailureError(
            "target_role must be a non-empty string.",
            node="workflow",
        )

    initial_state: CareerWorkflowState = {
        "resume_input": {
            "file_bytes": bytes(file_bytes),
            "filename": filename.strip(),
        },
        "target_role": target_role.strip(),
        "target_location": location.strip() if isinstance(location, str) and location.strip() else None,
        "available_hours_per_week": hours_per_week,
        "use_llm": use_llm,
    }

    final_state = run_career_workflow_state(initial_state, dependencies=dependencies)

    if final_state.get("status") != "completed" or final_state.get("errors"):
        _raise_typed_workflow_error(list(final_state.get("errors") or []))

    report = final_state.get("career_report")
    if not isinstance(report, CareerReport):
        raise WorkflowExecutionFailureError(
            "Workflow completed without a valid CareerReport.",
            node="assemble_report",
        )

    profile_mode = str(report.student_profile.get("data_mode") or "").lower()
    market_mode = str(report.market_research.get("data_mode") or "").lower()
    if not allow_synthetic_data and (
        profile_mode == "synthetic" or market_mode == "synthetic" or report.data_mode == "synthetic"
    ):
        raise InvalidAgentOutputError(
            "Synthetic data is not permitted in production execution (allow_synthetic_data=False).",
            node="workflow",
        )

    if require_semantic and not report.gap_report.semantic_available:
        raise SemanticModelUnavailabilityError(
            "Semantic similarity model is unavailable and require_semantic=True.",
            node="gap_analysis",
        )

    if require_sufficient_market_data and (
        report.gap_report.sample_size == 0 or report.readiness_score is None
    ):
        raise InsufficientMarketDataError(
            "Insufficient market data to compute a valid readiness score.",
            node="market_research",
        )

    return report


async def run_career_workflow_async(
    file_bytes: bytes,
    filename: str,
    target_role: str,
    location: str | None = None,
    hours_per_week: float | int | None = None,
    *,
    use_llm: bool = False,
    allow_synthetic_data: bool = False,
    require_sufficient_market_data: bool = False,
    require_semantic: bool = False,
    dependencies: WorkflowDependencies | None = None,
) -> CareerReport:
    """Run async M2 providers and the existing shared graph without nested loops."""
    from app.workflow.adapters import run_adapted_workflow_async
    report = await run_adapted_workflow_async(
        file_bytes, filename, target_role, location, hours_per_week,
        use_llm=use_llm, allow_synthetic_data=allow_synthetic_data,
        require_semantic=require_semantic, dependencies=dependencies,
    )
    if require_sufficient_market_data and report.readiness_score is None:
        raise InsufficientMarketDataError("Insufficient technical market evidence for readiness scoring.",
                                          node="market_research")
    return report

