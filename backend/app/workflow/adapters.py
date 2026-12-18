"""Validated boundaries between resume, agent, and workflow contracts."""

from __future__ import annotations

import inspect
import asyncio
from functools import partial
from typing import Any

from pydantic import ValidationError

from app.agents.errors import (
    InvalidProfileResponseError, ProfilerConfigurationError, ProfilerProviderError,
    ProfilerTimeoutError, ProfilerRateLimitError,
)
from app.market.errors import (
    MarketConfigurationError, MarketAuthenticationError, MarketRateLimitError,
    MarketTimeoutError, MarketProviderError, InvalidMarketResponseError,
    MarketAnalysisError,
)
from app.schemas.market_research import MarketResearchResult
from app.schemas.student_profile import StudentProfile
from app.workflow.exceptions import (
    InvalidAgentOutputError, InvalidStudentProfileError, MarketProviderFailureError,
    ResumeExtractionFailureError, WorkflowExecutionFailureError,
)
from app.workflow.state import CareerReport
from app.workflow.exceptions import CareerWorkflowError
from app.intelligence.readiness_score import ReadinessScoringConfig

MIN_READINESS_POSTINGS = 10


def extract_resume_input(value: Any, extractor: Any) -> tuple[str, dict[str, Any]]:
    """Adapt immutable workflow bytes/filename input to Member 2 extraction."""
    if not isinstance(value, dict):
        raise ResumeExtractionFailureError("Resume input must include bytes and filename.")
    payload, filename = value.get("file_bytes"), value.get("filename")
    if not isinstance(payload, (bytes, bytearray)) or not payload or not isinstance(filename, str) or not filename.strip():
        raise ResumeExtractionFailureError("Resume input must include non-empty bytes and filename.")
    try:
        text = extractor(bytes(payload), filename.strip())
    except Exception as exc:
        raise ResumeExtractionFailureError("Resume extraction failed.", details={"source_type": type(exc).__name__}) from exc
    if not isinstance(text, str) or not text.strip():
        raise ResumeExtractionFailureError("Resume extraction returned no readable text.")
    return text.strip(), {"filename": filename.strip(), "extracted": True}


def adapt_student_profile(value: Any, resume_text: str) -> tuple[dict[str, Any], StudentProfile]:
    """Validate profile and expose only technical skills to the existing matcher."""
    try:
        profile = value if isinstance(value, StudentProfile) else StudentProfile.model_validate(value, strict=True)
    except (ValidationError, TypeError, ValueError) as exc:
        raise InvalidStudentProfileError("Profiler output failed StudentProfile validation.",
                                         details={"source_type": type(exc).__name__}) from exc
    evidence = [{"skill_name": item.name, "evidence": item.evidence,
                 "origin": item.origin, "category": "technical"}
                for item in profile.technical_skills]
    # Member 3's matcher reads both skills and skill_evidence. Supplying evidence
    # for technical skills only prevents soft skills entering by the evidence path.
    return ({"skills": [item.name for item in profile.technical_skills],
             "skill_evidence": evidence,
             "target_role": "", "data_mode": "unknown",
             "source_profile": profile.model_dump(mode="json"),
             "technical_skills": [item.model_dump(mode="json") for item in profile.technical_skills],
             "soft_skills": [item.model_dump(mode="json") for item in profile.soft_skills]}, profile)


def adapt_market_result(value: Any, target_role: str, location: str | None) -> dict[str, Any]:
    try:
        market = value if isinstance(value, MarketResearchResult) else MarketResearchResult.model_validate(value, strict=True)
    except (ValidationError, TypeError, ValueError) as exc:
        raise MarketProviderFailureError("Market result failed contract validation.",
                                         details={"source_type": type(exc).__name__}) from exc
    if market.target_role.strip().casefold() != target_role.strip().casefold():
        raise MarketProviderFailureError("Market result target role does not match the request.")
    if (location or "").strip() and (market.location or "").strip().casefold() != location.strip().casefold():
        raise MarketProviderFailureError("Market result location does not match the request.")
    skills = [item.model_dump(mode="json") for item in market.skills]
    eligible = [
        {**item, "skill_name": item["name"]}
        for item in skills if item["category"] == "technical"
    ]
    excluded = [item for item in skills if item["category"] != "technical"]
    warnings = list(market.warnings)
    if any(item["category"] == "mixed" for item in excluded):
        warnings.append("Mixed-category market skills were excluded from technical readiness scoring.")
    if any(item["category"] == "unknown" for item in excluded):
        warnings.append("Unclassified market skills were excluded from technical readiness scoring.")
    if any(item["category"] == "soft" for item in excluded):
        warnings.append("Soft market skills were retained as evidence and excluded from technical readiness scoring.")
    if market.sample_size < MIN_READINESS_POSTINGS:
        warnings.append(f"Insufficient evidence for readiness scoring: {market.sample_size} analyzed postings; at least {MIN_READINESS_POSTINGS} are required.")
    return {"schema_version": market.schema_version, "target_role": market.target_role,
            "target_location": market.location, "location": market.location,
            "retrieved_at": market.retrieved_at, "data_mode": market.data_mode,
            "postings": [item.model_dump(mode="json") for item in market.postings],
            "sample_size": market.sample_size, "market_skills": eligible,
            "all_market_skills": skills, "warnings": warnings,
            "source_metadata": {"schema_version": market.schema_version,
                                 "retrieved_at": market.retrieved_at,
                                 "data_mode": market.data_mode,
                                 "excluded_market_skills": excluded},
            "technical_score_eligible": market.sample_size >= MIN_READINESS_POSTINGS and bool(eligible)}


async def invoke_agent(function: Any, *args: Any) -> Any:
    """Call sync or async injected agents without creating another event loop."""
    result = function(*args)
    if inspect.isawaitable(result):
        return await result
    return result


async def run_adapted_workflow_async(file_bytes: bytes, filename: str, target_role: str,
                                    location: str | None = None,
                                    hours_per_week: float | int | None = None, *,
                                    use_llm: bool = False,
                                    allow_synthetic_data: bool = False,
                                    require_semantic: bool = False,
                                    dependencies: Any = None) -> CareerReport:
    """Resolve async Member 2 providers concurrently, then use the shared LangGraph."""
    from app.agents.gap_agent import analyze_gaps
    from app.agents.mentor_agent import build_roadmap
    from app.resume.extractor import extract_resume
    from app.agents.profiler_agent import profile_resume
    from app.agents.market_agent import research_market
    from app.workflow.graph import WorkflowDependencies, run_career_workflow

    if not isinstance(file_bytes, (bytes, bytearray)) or not file_bytes:
        raise ResumeExtractionFailureError("file_bytes must be a non-empty bytes payload.")
    text, _ = await asyncio.to_thread(
        extract_resume_input,
        {"file_bytes": bytes(file_bytes), "filename": filename},
        extract_resume,
    )
    profiler_fn = dependencies.profile_resume if dependencies and dependencies.profile_resume else profile_resume
    market_fn = dependencies.research_market if dependencies and dependencies.research_market else research_market
    try:
        raw_profile, raw_market = await asyncio.gather(
            invoke_agent(profiler_fn, text), invoke_agent(market_fn, target_role, location)
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        raise translate_provider_error(exc, "market_research") from exc
    adapted_profile, profile = adapt_student_profile(raw_profile, text)
    adapted_market = adapt_market_result(raw_market, target_role, location)
    original = dependencies or WorkflowDependencies()
    gap_function = original.analyze_gaps_fn
    if gap_function is analyze_gaps:
        def score_eligible_gaps(*args: Any, **kwargs: Any):
            return analyze_gaps(*args, **kwargs, readiness_config=ReadinessScoringConfig(min_sample_size=10))
        gap_function = score_eligible_gaps
    deps = WorkflowDependencies(
        extract_resume=lambda _: text,
        profile_resume=lambda _: adapted_profile,
        research_market=lambda *_: adapted_market,
        analyze_gaps_fn=gap_function,
        build_roadmap_fn=original.build_roadmap_fn or build_roadmap,
        semantic_matcher=original.semantic_matcher,
        llm_client=original.llm_client,
    )
    report = await asyncio.to_thread(
        run_career_workflow, file_bytes, filename, target_role, location, hours_per_week,
        use_llm=use_llm, allow_synthetic_data=allow_synthetic_data,
        require_sufficient_market_data=False, require_semantic=require_semantic,
        dependencies=deps,
    )
    # Preserve the complete validated profile and market evidence in the report.
    return dataclass_replace_report(report, profile, raw_market, adapted_market)


def dataclass_replace_report(report: CareerReport, profile: StudentProfile,
                             raw_market: Any, adapted_market: dict[str, Any]) -> CareerReport:
    from dataclasses import replace
    market = raw_market.model_dump(mode="json") if isinstance(raw_market, MarketResearchResult) else raw_market
    score = report.readiness_score if adapted_market["technical_score_eligible"] else None
    gap_report = replace(report.gap_report, readiness_score=score)
    return replace(report, student_profile=profile.model_dump(mode="json"),
                   market_research=market,
                   gap_report=gap_report, readiness_score=score,
                   warnings=list(dict.fromkeys([*report.warnings, *adapted_market["warnings"]])))


def translate_provider_error(exc: Exception, node: str) -> Exception:
    """Map known provider categories to safe workflow exceptions."""
    details = {"source_type": type(exc).__name__}
    if isinstance(exc, CareerWorkflowError):
        return exc
    if isinstance(exc, (ProfilerConfigurationError, ProfilerProviderError,
                        ProfilerTimeoutError, ProfilerRateLimitError)):
        return MarketProviderFailureError("Profiler provider is unavailable.", node="profiler", details=details)
    if isinstance(exc, InvalidProfileResponseError):
        return InvalidStudentProfileError("Profiler response failed validation.", node="profiler", details=details)
    if isinstance(exc, (MarketConfigurationError, MarketAuthenticationError,
                        MarketRateLimitError, MarketTimeoutError, MarketProviderError,
                        InvalidMarketResponseError, MarketAnalysisError)):
        return MarketProviderFailureError("Market research provider failed.", node="market_research", details=details)
    return WorkflowExecutionFailureError("An unexpected workflow dependency failed.", node=node, details=details)


def serialize_career_report(report: CareerReport) -> dict[str, Any]:
    """Serialize validated workflow dataclasses while preserving nullable score and provenance."""
    if not isinstance(report, CareerReport):
        raise InvalidAgentOutputError("Workflow did not produce a CareerReport.")
    result = report.to_dict()
    if report.readiness_score is not None and not 0 <= report.readiness_score <= 100:
        raise InvalidAgentOutputError("CareerReport readiness score is outside its valid range.")
    if not report.target_role.strip() or not report.generated_at:
        raise InvalidAgentOutputError("CareerReport is missing required identity or timestamp fields.")
    if report.readiness_score != report.gap_report.readiness_score:
        raise InvalidAgentOutputError("CareerReport readiness score does not match its gap report.")
    if report.gap_report.sample_size < MIN_READINESS_POSTINGS and report.readiness_score is not None:
        raise InvalidAgentOutputError("CareerReport includes a score below the minimum market sample.")
    return result
