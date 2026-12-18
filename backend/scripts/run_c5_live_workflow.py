"""Run one tightly bounded C5 live workflow from local PowerShell.

This script is intentionally gated because the Market Research Agent sends
collected job descriptions to Gemini. It never changes backend/.env and prints
only a sanitized report summary.
"""

from __future__ import annotations

import asyncio
from contextvars import ContextVar
from io import BytesIO
import json
import os
from pathlib import Path
import re


BACKEND_DIR = Path(__file__).resolve().parents[1]
_FAILURE_STAGE: ContextVar[str] = ContextVar("c5_failure_stage", default="career_workflow")
_SAFE_MARKET_CATEGORIES = {
    "authentication", "quota", "timeout", "unsupported_schema",
    "invalid_response", "sdk_compatibility", "configuration", "provider_request", "provider",
}
_MARKET_SCHEMA_FIELDS = {
    "analyses", "posting_id", "technical_skills", "soft_skills", "qualifications",
    "experience_requirements", "name", "evidence", "requirement", "classification",
}
_SAFE_VALIDATION_CODES = {
    "missing", "extra_forbidden", "string_type", "list_type", "literal_error",
    "model_type", "int_type", "int_parsing", "float_type", "float_parsing",
    "bool_type", "json_invalid", "string_pattern_mismatch", "too_short", "too_long",
    "greater_than_equal", "less_than_equal", "none_required", "dict_type", "bytes_type",
    "datetime_parsing", "value_error", "assertion_error",
}
_SAFE_FINISH_REASONS = {
    "FINISH_REASON_UNSPECIFIED", "STOP", "MAX_TOKENS", "SAFETY", "RECITATION", "LANGUAGE",
    "OTHER", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "MALFORMED_FUNCTION_CALL",
    "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT", "IMAGE_OTHER", "NO_IMAGE", "IMAGE_RECITATION",
}
_SAFE_EVIDENCE_REASONS = {
    "unknown_posting_id": "POSTING_ID_MISMATCH",
    "cross_posting_evidence": "POSTING_ID_MISMATCH",
    "evidence_excerpt_not_in_description": "EVIDENCE_NOT_FOUND",
    "requirement_excerpt_not_in_description": "EVIDENCE_NOT_FOUND",
    "skill_label_not_in_evidence": "UNSUPPORTED_SKILL",
    "requirement_label_not_in_evidence": "UNSUPPORTED_REQUIREMENT",
    "classification_lacks_required_evidence": "INVALID_CLASSIFICATION",
    "classification_lacks_preferred_evidence": "INVALID_CLASSIFICATION",
    "classification_conflicts_with_explicit_wording": "INVALID_CLASSIFICATION",
    "negated_requirement": "INVALID_CLASSIFICATION",
    "missing_posting_analysis": "MISSING_POSTING_ANALYSIS",
    "duplicate_posting_analysis": "DUPLICATE_POSTING_ANALYSIS",
}


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(chain) < 12:
        chain.append(current)
        seen.add(id(current))
        current = current.__cause__ or current.__context__
    return chain


def _safe_exception_name(exc: BaseException) -> str:
    name = type(exc).__name__
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", name):
        return "UnknownException"
    if re.search(r"(api.?key|secret|token|credential|password)", name, re.I):
        return "RedactedException"
    return name


def _safe_http_status(chain: list[BaseException]) -> int | None:
    for exc in chain:
        for value in (getattr(exc, "http_status", None), getattr(exc, "status_code", None),
                      getattr(exc, "code", None),
                      getattr(getattr(exc, "response", None), "status_code", None)):
            if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 599:
                return value
            if isinstance(value, str) and value.isascii() and value.isdigit() and 100 <= int(value) <= 599:
                return int(value)
    return None


def _failure_details(exc: BaseException, stats: dict) -> dict:
    chain = _exception_chain(exc)
    names = [_safe_exception_name(item) for item in chain]
    name_set = set(names)
    categories = [getattr(item, "category", None) for item in chain]
    categories = [item for item in categories if isinstance(item, str) and item in _SAFE_MARKET_CATEGORIES]
    category_hint = categories[0] if categories else None

    if "InvalidMarketResponseError" in name_set:
        safe_category, stage = "jsearch_response_validation_failure", "jsearch_response_validation"
    elif name_set & {"MarketAuthenticationError", "MarketRateLimitError", "MarketTimeoutError", "MarketProviderError"}:
        safe_category, stage = "jsearch_request_failure", "jsearch_request"
    elif "MarketAnalysisConfigurationError" in name_set:
        safe_category, stage = "gemini_market_analysis_configuration_failure", "gemini_market_analysis"
    elif "ProfilerConfigurationError" in name_set:
        safe_category, stage = "gemini_profiler_configuration_failure", "gemini_profiler"
    elif "MarketAnalysisTimeoutError" in name_set or "ProfilerTimeoutError" in name_set or category_hint == "timeout":
        safe_category = "gemini_timeout"
        stage = "gemini_profiler" if "ProfilerTimeoutError" in name_set else "gemini_market_analysis"
    elif "InvalidMarketAnalysisResponseError" in name_set or category_hint in {"invalid_response", "unsupported_schema"}:
        safe_category, stage = "invalid_structured_gemini_response", "gemini_market_analysis"
    elif category_hint == "authentication":
        safe_category = "gemini_authentication_failure"
        stage = "gemini_profiler" if name_set & {"ProfilerProviderError", "ProfilerRateLimitError"} else "gemini_market_analysis"
    elif category_hint == "quota" or "ProfilerRateLimitError" in name_set:
        safe_category = "gemini_rate_limit_failure"
        stage = "gemini_profiler" if "ProfilerRateLimitError" in name_set else "gemini_market_analysis"
    elif "ProfilerProviderError" in name_set:
        safe_category, stage = "gemini_profiler_failure", "gemini_profiler"
    elif "MarketAnalysisBatchError" in name_set:
        safe_category, stage = "gemini_market_analysis_failure", "gemini_market_analysis"
    elif name_set & {"ValidationError", "InvalidAgentOutputError", "InvalidStudentProfileError"}:
        safe_category, stage = "market_aggregation_or_adapter_validation_failure", "market_adapter_validation"
    elif "MarketProviderFailureError" in name_set:
        safe_category, stage = "market_aggregation_or_adapter_validation_failure", "market_adapter_validation"
    elif name_set & {"MarketConfigurationError", "InvalidMarketQueryError", "MarketAnalysisError"}:
        safe_category, stage = "market_collection_failure", "market_collection"
    else:
        safe_category = "market_collection_failure"
        stage = _FAILURE_STAGE.get()

    # A Profiler error may be nested inside the market adapter's generic typed
    # failure. Keep stage accurate from the provider invocation counter.
    if stats.get("gemini_profiler_attempts", 0) and not stats.get("gemini_market_analysis_attempts", 0):
        if safe_category in {"gemini_authentication_failure", "gemini_rate_limit_failure", "gemini_timeout"}:
            stage = "gemini_profiler"

    original_type = names[-1] if names else "UnknownException"
    if chain:
        declared = getattr(chain[0], "original_exception_type", None)
        if isinstance(declared, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", declared):
            original_type = "RedactedException" if re.search(
                r"(api.?key|secret|token|credential|password)", declared, re.I) else declared

    status = _safe_http_status(chain)
    if status is None and safe_category.startswith("jsearch_"):
        status = stats.get("jsearch_http_status")

    diagnostic = {
        "workflow_status": "failed",
        "failed_stage": stage,
        "original_exception_type": original_type,
        "exception_chain": names,
        "safe_error_category": safe_category,
        "http_status": status,
        **_safe_stats(stats),
    }
    evidence_error = next((item for item in chain
                           if _safe_exception_name(item) == "UnsupportedMarketEvidenceError"), None)
    if evidence_error is not None:
        reason = getattr(evidence_error, "reason_code", None)
        safe_reason = _SAFE_EVIDENCE_REASONS.get(reason, "OTHER_EVIDENCE_VALIDATION_FAILURE")
        posting_id = getattr(evidence_error, "posting_id", None)
        index_map = stats.get("_posting_index_by_id", {})
        diagnostic["evidence_validation"] = {
            "reason_code": safe_reason,
            "reported_rejection_count": 1,
            "posting_index": index_map.get(posting_id) if isinstance(posting_id, str) else None,
        }
    from pydantic import ValidationError
    validation_error = next((item for item in chain if isinstance(item, ValidationError)), None)
    if validation_error is not None:
        diagnostic["validation"] = _safe_validation_summary(validation_error)
    response_metadata = next((getattr(item, "response_diagnostics", None) for item in chain
                              if isinstance(getattr(item, "response_diagnostics", None), dict)), None)
    if response_metadata is not None:
        diagnostic["gemini_response"] = _safe_response_summary(response_metadata)
    return diagnostic


def _safe_stats(stats: dict) -> dict:
    return {
        "provider_attempts": {
            "jsearch_http": stats.get("jsearch_http_attempts", 0),
            "gemini_profiler": stats.get("gemini_profiler_attempts", 0),
            "gemini_market_analysis": stats.get("gemini_market_analysis_attempts", 0),
        },
        "jsearch_http_status": stats.get("jsearch_http_status"),
        "parsed_posting_count": stats.get("parsed_posting_count"),
        "collected_posting_count": stats.get("collected_posting_count"),
        "analyzed_posting_count": stats.get("analyzed_posting_count", 0),
    }


def _safe_validation_summary(exc: BaseException) -> dict | None:
    """Expose only allowlisted Pydantic paths, indexes, and error codes."""
    try:
        errors = exc.errors(include_context=False, include_input=False)
    except (AttributeError, TypeError, ValueError):
        return None

    issues = []
    for error in errors[:25]:
        path = []
        for part in error.get("loc", ()):
            if isinstance(part, int) and not isinstance(part, bool) and 0 <= part <= 1_000_000:
                path.append(part)
            elif isinstance(part, str) and part in _MARKET_SCHEMA_FIELDS:
                path.append(part)
            else:
                # Stop before unknown response keys so they are never reflected.
                break
        raw_code = error.get("type")
        code = raw_code if isinstance(raw_code, str) and raw_code in _SAFE_VALIDATION_CODES else "other_validation_error"
        issues.append({"schema_path": path or None, "error_code": code})
    return {"total_error_count": len(errors), "issues": issues, "truncated": len(errors) > len(issues)}


def _safe_response_summary(value) -> dict | None:
    if not isinstance(value, dict):
        return None
    reason = value.get("finish_reason")
    return {
        "finish_reason": reason if reason in _SAFE_FINISH_REASONS else ("UNKNOWN" if reason is not None else None),
        "input_token_count": value.get("input_token_count") if _nonnegative_int(value.get("input_token_count")) else None,
        "output_token_count": value.get("output_token_count") if _nonnegative_int(value.get("output_token_count")) else None,
        "thinking_token_count": value.get("thinking_token_count") if _nonnegative_int(value.get("thinking_token_count")) else None,
        "total_token_count": value.get("total_token_count") if _nonnegative_int(value.get("total_token_count")) else None,
        "configured_max_output_tokens": value.get("configured_max_output_tokens") if _nonnegative_int(value.get("configured_max_output_tokens")) else None,
        "response_character_count": value.get("response_character_count") if _nonnegative_int(value.get("response_character_count")) else None,
        "response_text_empty": value.get("response_text_empty") if isinstance(value.get("response_text_empty"), bool) else None,
        "json_parse_succeeded": value.get("json_parse_succeeded") if isinstance(value.get("json_parse_succeeded"), bool) else None,
        "json_parse_error_position": value.get("json_parse_error_position") if _nonnegative_int(value.get("json_parse_error_position")) else None,
        "response_ends_with_json_closer": value.get("response_ends_with_json_closer") if isinstance(value.get("response_ends_with_json_closer"), bool) else None,
    }


def _nonnegative_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _install_diagnostic_hooks(stats: dict):
    """Count only provider calls and posting counts; never retain request text."""
    import httpx
    from google.genai import models as genai_models
    import app.agents.gemini_provider as gemini_provider
    import app.agents.market_agent as market_agent
    import app.market.job_provider as job_provider
    import app.market.jsearch_provider as jsearch_provider
    from app.agents.market_agent import MARKET_SYSTEM_INSTRUCTION
    from app.agents.profiler_agent import SYSTEM_INSTRUCTION as PROFILER_SYSTEM_INSTRUCTION

    restore = []

    def replace(obj, name, value):
        original = getattr(obj, name)
        setattr(obj, name, value)
        restore.append(lambda: setattr(obj, name, original))
        return original

    original_send = httpx.AsyncClient.send

    async def counted_send(client, request, *args, **kwargs):
        if request.url.host == "api.openwebninja.com":
            stats["jsearch_http_attempts"] += 1
            try:
                response = await original_send(client, request, *args, **kwargs)
            except Exception:
                raise
            stats["jsearch_http_status"] = response.status_code
            return response
        return await original_send(client, request, *args, **kwargs)

    replace(httpx.AsyncClient, "send", counted_send)

    original_search = jsearch_provider.JSearchProvider.search

    async def counted_search(provider, *args, **kwargs):
        try:
            postings, warnings = await original_search(provider, *args, **kwargs)
        except Exception:
            raise
        stats["parsed_posting_count"] = len(postings)
        return postings, warnings

    replace(jsearch_provider.JSearchProvider, "search", counted_search)

    original_collect = job_provider.collect_jobs

    async def counted_collect(*args, **kwargs):
        result = await original_collect(*args, **kwargs)
        stats["collected_posting_count"] = len(result.postings)
        return result

    replace(job_provider, "collect_jobs", counted_collect)

    original_build_batches = market_agent._build_batches

    def counted_build_batches(collection, config):
        result = original_build_batches(collection, config)
        selected = [posting for batch in result[0] for posting in batch]
        stats["analyzed_posting_count"] = len(selected)
        stats["_posting_index_by_id"] = {
            posting.source_id: index for index, posting in enumerate(selected)
        }
        return result

    replace(market_agent, "_build_batches", counted_build_batches)

    original_generate = genai_models.AsyncModels.generate_content

    async def counted_generate(model_client, *args, **kwargs):
        config = kwargs.get("config")
        instruction = getattr(config, "system_instruction", None)
        if isinstance(config, dict):
            instruction = config.get("system_instruction")
        if instruction == PROFILER_SYSTEM_INSTRUCTION:
            stats["gemini_profiler_attempts"] += 1
        elif instruction == MARKET_SYSTEM_INSTRUCTION:
            stats["gemini_market_analysis_attempts"] += 1
            content = kwargs.get("contents")
            if isinstance(content, str):
                try:
                    payload = json.loads(content)
                    stats["analyzed_posting_count"] = max(
                        stats["analyzed_posting_count"], len(payload.get("postings", [])))
                except (TypeError, ValueError):
                    pass
        return await original_generate(model_client, *args, **kwargs)

    replace(genai_models.AsyncModels, "generate_content", counted_generate)

    def uninstall():
        for undo in reversed(restore):
            undo()

    return uninstall


def _analysis_cap() -> int:
    value = os.getenv("C5_ANALYSIS_CAP", "4")
    if value not in {"2", "4"}:
        raise ValueError("C5_ANALYSIS_CAP must be 2 or 4.")
    return int(value)


def _prepare_request_caps() -> None:
    # One page, one request attempt, one market-analysis batch of at most four
    # postings, and a minimum sample threshold that keeps readiness nullable.
    os.environ["JOB_MARKET_MAX_PAGES"] = "1"
    os.environ["JOB_MARKET_CACHE_TTL_SECONDS"] = "0"
    os.environ["MARKET_ANALYSIS_BATCH_SIZE"] = str(_analysis_cap())
    os.environ["MARKET_ANALYSIS_MAX_POSTINGS"] = str(_analysis_cap())
    os.environ["MARKET_ANALYSIS_MIN_SAMPLE_SIZE"] = "10"
    os.environ["MARKET_ANALYSIS_ALLOW_LIVE_LLM"] = "true"

    import app.agents.gemini_provider as gemini_provider_module
    import app.market.jsearch_provider as jsearch_provider_module
    from google.genai import types as genai_types

    # Disable retries only in this process. Both the provider loop and Google
    # SDK transport are capped to a single attempt.
    gemini_provider_module.MAX_ATTEMPTS = 1
    original_http_options = gemini_provider_module.types.HttpOptions

    def single_attempt_http_options(**kwargs):
        kwargs["retry_options"] = genai_types.HttpRetryOptions(attempts=1)
        return original_http_options(**kwargs)

    gemini_provider_module.types.HttpOptions = single_attempt_http_options
    jsearch_provider_module.MAX_ATTEMPTS_PER_PAGE = 1


def _fictional_resume_bytes() -> bytes:
    from docx import Document

    document = Document()
    document.add_paragraph("Jordan Example")
    document.add_paragraph("Education: B.Sc. in Information Technology, graduating 2026.")
    document.add_paragraph("Skills: SQL, Excel, Python, Power BI.")
    document.add_paragraph(
        "Project: Analyzed a fictional retail dataset with SQL and Excel and built a Power BI dashboard."
    )
    output = BytesIO()
    document.save(output)
    return output.getvalue()


async def _run() -> dict:
    from app.workflow.adapters import serialize_career_report
    from app.workflow.graph import run_career_workflow_async

    report = await run_career_workflow_async(
        _fictional_resume_bytes(),
        "fictional-career-copilot-test.docx",
        "Data Analyst",
        "India",
        6,
        use_llm=False,  # Keep the Mentor Agent on its existing deterministic path.
        allow_synthetic_data=False,
        require_sufficient_market_data=False,
        require_semantic=False,
    )
    serialized = serialize_career_report(report)
    market = serialized.get("market_research") or {}
    roadmap = serialized.get("roadmap") or {}
    sample_size = market.get("sample_size")
    readiness_score = serialized.get("readiness_score")
    if not isinstance(sample_size, int) or sample_size > _analysis_cap():
        raise RuntimeError("Live workflow exceeded the approved analyzed-posting cap.")
    if readiness_score is not None:
        raise RuntimeError("Live workflow produced a score below the approved sample threshold.")
    return {
        "workflow_status": "completed",
        "target_role": serialized.get("target_role"),
        "target_location": serialized.get("target_location"),
        "market_data_mode": market.get("data_mode"),
        "analyzed_posting_sample_size": sample_size,
        "collected_posting_count": len(market.get("postings") or []),
        "readiness_score": readiness_score,
        "roadmap_week_count": len(roadmap.get("weeks") or []),
    }


def main() -> int:
    if os.getenv("C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI", "").strip().casefold() != "yes":
        print("Blocked: set C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI=yes only after explicitly approving the request budget and rights review.")
        return 2

    from dotenv import load_dotenv
    load_dotenv(BACKEND_DIR / ".env", override=False)
    missing = [name for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "JSEARCH_API_KEY")
               if not os.getenv(name, "").strip()]
    if missing:
        print("Blocked: missing local provider configuration: " + ", ".join(missing))
        return 2

    stats = {
        "jsearch_http_attempts": 0,
        "jsearch_http_status": None,
        "parsed_posting_count": None,
        "collected_posting_count": None,
        "analyzed_posting_count": 0,
        "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 0,
    }
    uninstall_diagnostics = lambda: None
    try:
        _prepare_request_caps()
        uninstall_diagnostics = _install_diagnostic_hooks(stats)
        result = asyncio.run(_run())
    except Exception as exc:
        # Print only safe metadata; exception messages and request/response bodies
        # can contain credentials, resume content, or job descriptions.
        print(json.dumps(_failure_details(exc, stats), sort_keys=True))
        return 1
    finally:
        uninstall_diagnostics()

    result.update(_safe_stats(stats))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
