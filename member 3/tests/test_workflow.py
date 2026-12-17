"""Unit and integration tests for Member 3 workflow orchestration (state.py & graph.py)."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.skill_matcher import (  # noqa: E402
    SemanticModelUnavailableError,
    SemanticSkillMatcher,
)
from app.workflow.exceptions import (  # noqa: E402
    InsufficientMarketDataError,
    InvalidAgentOutputError,
    InvalidStudentProfileError,
    MarketProviderFailureError,
    MentorGenerationFailureError,
    ResumeExtractionFailureError,
    SemanticModelUnavailabilityError,
    WorkflowExecutionFailureError,
)
from app.workflow.graph import (  # noqa: E402
    WorkflowDependencies,
    build_workflow_graph,
    run_career_workflow,
    run_career_workflow_state,
)
from app.workflow.state import CareerReport  # noqa: E402
from tests.test_skill_matcher_semantic import _build_eval_fake_model  # noqa: E402

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_workflow_end_to_end_synthetic_success() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")

    deps = WorkflowDependencies(
        extract_resume=lambda inp: {"cleaned_text": f"Extracted resume for {inp['filename']}"},
        profile_resume=lambda text: profile,
        research_market=lambda role, loc: market,
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )

    result = run_career_workflow_state(
        {
            "resume_input": {"filename": "resume.pdf", "file_bytes": b"%PDF-1.4"},
            "target_role": "Junior Data Analyst",
            "target_location": "Remote",
            "available_hours_per_week": 10,
            "use_llm": False,
        },
        dependencies=deps,
    )

    assert result["status"] == "completed"
    assert result["errors"] == []
    report = result["career_report"]
    assert isinstance(report, CareerReport)
    assert report.student_id == "syn-student-001"
    assert report.target_role == "Junior Data Analyst"
    assert report.target_location == "Remote"
    assert report.readiness_score == 50.0
    assert len(report.roadmap.weeks) == 8
    assert report.data_mode == "synthetic"

    trace = result["execution_trace"]
    assert set(trace[:3]) == {"resume_extraction", "profiler", "market_research"}
    assert trace[3:] == ["gap_analysis", "mentor", "assemble_report"]


def test_workflow_parallel_profiling_and_market_research() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    active_threads: list[str] = []
    barrier = threading.Barrier(2, timeout=2.0)

    def slow_profiler(text: str) -> dict:
        active_threads.append(threading.current_thread().name)
        barrier.wait()
        return profile

    def slow_market(role: str, loc: str | None) -> dict:
        active_threads.append(threading.current_thread().name)
        barrier.wait()
        return market

    deps = WorkflowDependencies(
        extract_resume=lambda inp: "Python SQL Pandas",
        profile_resume=slow_profiler,
        research_market=slow_market,
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )

    result = run_career_workflow_state(
        {
            "resume_text": "Python SQL Pandas",
            "target_role": "Junior Data Analyst",
            "available_hours_per_week": 8,
        },
        dependencies=deps,
    )

    # Barrier.wait() only succeeds if profiler and market_research executed concurrently
    assert len(set(active_threads)) == 2
    assert result["status"] == "completed"
    assert result["career_report"] is not None


def test_workflow_routes_to_failed_on_extraction_error() -> None:
    market = _load_fixture("synthetic_market_research.json")

    def broken_extractor(_: object) -> str:
        raise ValueError("Corrupted PDF bytes")

    deps = WorkflowDependencies(
        extract_resume=broken_extractor,
        profile_resume=lambda _: _load_fixture("synthetic_student_profile.json"),
        research_market=lambda r, l: market,
    )

    result = run_career_workflow_state(
        {
            "resume_input": {"filename": "bad.pdf", "file_bytes": b"bad"},
            "target_role": "Junior Data Analyst",
            "available_hours_per_week": 8,
        },
        dependencies=deps,
    )

    assert result["status"] == "failed"
    assert result["career_report"] is None
    assert len(result["errors"]) == 1
    assert result["errors"][0].node == "resume_extraction"
    assert "Corrupted PDF bytes" in result["errors"][0].message
    assert "gap_analysis" not in result["execution_trace"]
    assert "mentor" not in result["execution_trace"]
    assert "assemble_report" not in result["execution_trace"]


def test_workflow_rejects_invalid_boundary_data_and_missing_dependencies() -> None:
    # 1. Invalid profiler output (missing 'skills' list)
    deps_bad_profile = WorkflowDependencies(
        profile_resume=lambda _: {"student_id": "x"},  # missing skills
        research_market=lambda r, l: _load_fixture("synthetic_market_research.json"),
    )
    res_bad_prof = run_career_workflow_state(
        {"resume_text": "Python", "target_role": "Data Analyst"},
        dependencies=deps_bad_profile,
    )
    assert res_bad_prof["status"] == "failed"
    assert res_bad_prof["career_report"] is None
    assert res_bad_prof["errors"][0].node == "profiler"
    assert "gap_analysis" not in res_bad_prof["execution_trace"]

    # 2. Missing Member 2 dependencies when not injected
    graph = build_workflow_graph(WorkflowDependencies())
    res_missing = graph.invoke(
        {"resume_text": "Python", "target_role": "Data Analyst"}
    )
    assert res_missing["status"] == "failed"
    assert res_missing["career_report"] is None
    assert any(e.error_type == "WorkflowDependencyError" for e in res_missing["errors"])


def test_public_entry_point_run_career_workflow_and_data_modes() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")

    deps = WorkflowDependencies(
        extract_resume=lambda inp: f"Extracted {inp['filename']}",
        profile_resume=lambda text: profile,
        research_market=lambda role, loc: market,
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )

    # Production default (allow_synthetic_data=False) MUST reject synthetic data
    with pytest.raises(InvalidAgentOutputError, match="Synthetic data is not permitted"):
        run_career_workflow(
            b"%PDF-1.4",
            "resume.pdf",
            "Junior Data Analyst",
            "Remote",
            10,
            dependencies=deps,
        )

    # Explicitly allowing synthetic data returns validated CareerReport
    report = run_career_workflow(
        b"%PDF-1.4",
        "resume.pdf",
        "Junior Data Analyst",
        "Remote",
        10,
        allow_synthetic_data=True,
        dependencies=deps,
    )
    assert isinstance(report, CareerReport)
    assert report.readiness_score == 50.0
    assert report.data_mode == "synthetic"
    assert report.gap_report.source_metadata == market["source_metadata"]
    assert len(report.roadmap.weeks) == 8

    # Live/cached mode works with allow_synthetic_data=False
    live_profile = {**profile, "data_mode": "live"}
    cached_market = {**market, "data_mode": "cached"}
    live_deps = WorkflowDependencies(
        extract_resume=lambda inp: "Python SQL",
        profile_resume=lambda text: live_profile,
        research_market=lambda role, loc: cached_market,
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )
    cached_report = run_career_workflow(
        b"%PDF-1.4",
        "resume.pdf",
        "Junior Data Analyst",
        "Remote",
        10,
        dependencies=live_deps,
    )
    assert cached_report.data_mode == "cached"


def test_public_entry_point_typed_errors() -> None:
    profile = {**_load_fixture("synthetic_student_profile.json"), "data_mode": "live"}
    market = {**_load_fixture("synthetic_market_research.json"), "data_mode": "live"}

    # 1. ResumeExtractionFailureError
    with pytest.raises(ResumeExtractionFailureError):
        run_career_workflow(b"", "resume.pdf", "Data Analyst")

    # 2. InvalidStudentProfileError
    with pytest.raises(InvalidStudentProfileError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: {"student_id": "missing-skills"},
                research_market=lambda r, l: market,
            ),
        )

    # 3. MarketProviderFailureError
    def failing_market(r: str, l: str | None) -> dict:
        raise RuntimeError("Market API 503")

    with pytest.raises(MarketProviderFailureError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: profile,
                research_market=failing_market,
            ),
        )

    # 4. InsufficientMarketDataError
    empty_market = {**_load_fixture("synthetic_empty_market.json"), "data_mode": "live"}
    with pytest.raises(InsufficientMarketDataError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            require_sufficient_market_data=True,
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: profile,
                research_market=lambda r, l: empty_market,
            ),
        )

    # 5. SemanticModelUnavailabilityError
    with pytest.raises(SemanticModelUnavailabilityError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            require_semantic=True,
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: profile,
                research_market=lambda r, l: market,
                semantic_matcher=SemanticSkillMatcher(
                    model_loader=lambda _: (_ for _ in ()).throw(
                        SemanticModelUnavailableError("No model")
                    )
                ),
            ),
        )

    # 6. MentorGenerationFailureError
    def broken_mentor(*args, **kwargs):
        raise RuntimeError("Mentor crashed")

    with pytest.raises(MentorGenerationFailureError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: profile,
                research_market=lambda r, l: market,
                semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
                build_roadmap_fn=broken_mentor,
            ),
        )

    # 7. InvalidAgentOutputError (gap_analysis returns wrong type)
    with pytest.raises(InvalidAgentOutputError):
        run_career_workflow(
            b"%PDF",
            "resume.pdf",
            "Data Analyst",
            dependencies=WorkflowDependencies(
                extract_resume=lambda _: "text",
                profile_resume=lambda _: profile,
                research_market=lambda r, l: market,
                analyze_gaps_fn=lambda *a, **kw: {"not": "SkillGapReport"},  # type: ignore[arg-type,return-value]
            ),
        )

    # 8. WorkflowExecutionFailureError (missing target_role)
    with pytest.raises(WorkflowExecutionFailureError):
        run_career_workflow(b"%PDF", "resume.pdf", "")


@pytest.mark.parametrize("first", ["profiler", "market_research"])
def test_langgraph_joins_both_completion_orders_once(first: str) -> None:
    from unittest.mock import Mock

    release = threading.Event()
    fixtures = {
        "profiler": _load_fixture("synthetic_student_profile.json"),
        "market_research": _load_fixture("synthetic_market_research.json"),
    }

    def output(node: str) -> dict:
        if node != first:
            assert release.wait(timeout=5), "First branch did not finish"
        return fixtures[node]

    deps = WorkflowDependencies(
        profile_resume=lambda _: output("profiler"),
        research_market=lambda *_: output("market_research"),
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )
    gap = Mock(wraps=deps.analyze_gaps_fn)
    mentor = Mock(wraps=deps.build_roadmap_fn)
    deps.analyze_gaps_fn = gap
    deps.build_roadmap_fn = mentor
    graph = build_workflow_graph(deps)
    assert graph.backend == "langgraph"
    completed = []
    updates = {}
    try:
        for event in graph.stream({"resume_text": "Synthetic resume", "target_role": "Data Analyst"}):
            for node, update in event.items():
                completed.append(node)
                updates[node] = update
                if node == first:
                    gap.assert_not_called()
                    mentor.assert_not_called()
                    release.set()
    finally:
        release.set()

    second = "market_research" if first == "profiler" else "profiler"
    assert completed == ["resume_extraction", first, second, "validate_inputs",
                         "gap_analysis", "mentor", "assemble_report"]
    gap.assert_called_once_with(fixtures["profiler"], fixtures["market_research"],
                                semantic_matcher=deps.semantic_matcher)
    mentor.assert_called_once()
    assert mentor.call_args.args[0] is updates["gap_analysis"]["gap_report"]
    report = updates["assemble_report"]["career_report"]
    assert isinstance(report, CareerReport)
    assert report.data_mode == "synthetic"


def test_parallel_failures_preserve_both_errors_and_stop() -> None:
    def fail(*args):
        raise RuntimeError("Synthetic provider failure")

    state = run_career_workflow_state(
        {"resume_text": "Synthetic resume", "target_role": "Data Analyst"},
        dependencies=WorkflowDependencies(profile_resume=fail, research_market=fail),
    )
    assert state["status"] == "failed"
    assert state["career_report"] is None
    assert sorted(error.node for error in state["errors"]) == ["market_research", "profiler"]
    assert set(state["execution_trace"]) == {"resume_extraction", "profiler", "market_research"}


def test_missing_resume_stops_before_parallel_work() -> None:
    state = run_career_workflow_state({"target_role": "Data Analyst"})
    assert state["career_report"] is None
    assert state["status"] == "failed"
    assert state["execution_trace"] == ["resume_extraction"]
    assert state["errors"][0].error_type == "ValidationError"


def test_valid_empty_synthetic_market_preserves_absent_score() -> None:
    empty = _load_fixture("synthetic_empty_market.json")
    deps = WorkflowDependencies(
        extract_resume=lambda _: "Synthetic resume",
        profile_resume=lambda _: _load_fixture("synthetic_student_profile.json"),
        research_market=lambda *_: empty,
        semantic_matcher=SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model()),
    )
    report = run_career_workflow(
        b"synthetic", "synthetic.pdf", "Data Analyst", dependencies=deps, allow_synthetic_data=True
    )
    assert report.market_research == empty
    assert report.data_mode == "synthetic"
    assert report.readiness_score is None
    assert report.gap_report.sample_size == 0
