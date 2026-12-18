"""Offline boundary checks for the explicitly gated local C5 runner."""

import asyncio
import json

import pytest

from scripts import run_c5_live_workflow as runner
from app.agents.errors import (
    ProfilerConfigurationError, ProfilerProviderError,
    ProfilerRateLimitError, ProfilerTimeoutError,
)


def test_runner_requires_explicit_gate_before_loading_configuration_or_running(monkeypatch, capsys):
    monkeypatch.delenv("C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI", raising=False)
    monkeypatch.setattr(runner, "_prepare_request_caps",
                        lambda: pytest.fail("provider setup must not run before approval"))

    assert runner.main() == 2
    assert "Blocked" in capsys.readouterr().out


@pytest.mark.parametrize("cap", ["2", "4"])
def test_runner_applies_single_attempt_and_four_posting_process_caps(monkeypatch, cap):
    monkeypatch.setenv("C5_ANALYSIS_CAP", cap)
    import app.agents.gemini_provider as gemini
    import app.market.jsearch_provider as jsearch

    for name in (
        "JOB_MARKET_MAX_PAGES", "JOB_MARKET_CACHE_TTL_SECONDS",
        "MARKET_ANALYSIS_BATCH_SIZE", "MARKET_ANALYSIS_MAX_POSTINGS",
        "MARKET_ANALYSIS_MIN_SAMPLE_SIZE", "MARKET_ANALYSIS_ALLOW_LIVE_LLM",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(gemini, "MAX_ATTEMPTS", gemini.MAX_ATTEMPTS)
    monkeypatch.setattr(gemini.types, "HttpOptions", gemini.types.HttpOptions)
    monkeypatch.setattr(jsearch, "MAX_ATTEMPTS_PER_PAGE", jsearch.MAX_ATTEMPTS_PER_PAGE)
    runner._prepare_request_caps()

    assert gemini.MAX_ATTEMPTS == 1
    assert jsearch.MAX_ATTEMPTS_PER_PAGE == 1
    assert gemini.types.HttpOptions().retry_options.attempts == 1
    assert runner.os.environ["JOB_MARKET_MAX_PAGES"] == "1"
    assert runner.os.environ["JOB_MARKET_CACHE_TTL_SECONDS"] == "0"
    assert runner.os.environ["MARKET_ANALYSIS_BATCH_SIZE"] == cap
    assert runner.os.environ["MARKET_ANALYSIS_MAX_POSTINGS"] == cap
    assert runner.os.environ["MARKET_ANALYSIS_MIN_SAMPLE_SIZE"] == "10"
    assert runner.os.environ["MARKET_ANALYSIS_ALLOW_LIVE_LLM"] == "true"


def test_runner_calls_canonical_workflow_once_and_rejects_an_unexpected_score(monkeypatch):
    import app.workflow.adapters as adapters
    import app.workflow.graph as graph

    calls = []

    async def mocked_workflow(*args, **kwargs):
        calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(graph, "run_career_workflow_async", mocked_workflow)
    monkeypatch.setattr(adapters, "serialize_career_report", lambda _: {
        "target_role": "Data Analyst",
        "target_location": "India",
        "readiness_score": None,
        "market_research": {"data_mode": "live", "sample_size": 4, "postings": [{}, {}, {}, {}]},
        "roadmap": {"weeks": [{}, {}, {}, {}, {}, {}, {}, {}]},
    })

    result = asyncio.run(runner._run())

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[1:4] == ("fictional-career-copilot-test.docx", "Data Analyst", "India")
    assert kwargs == {
        "use_llm": False,
        "allow_synthetic_data": False,
        "require_sufficient_market_data": False,
        "require_semantic": False,
    }
    assert result["readiness_score"] is None
    assert result["analyzed_posting_sample_size"] == 4


def test_runner_fails_closed_if_four_posting_score_invariant_breaks(monkeypatch):
    import app.workflow.adapters as adapters
    import app.workflow.graph as graph

    async def mocked_workflow(*args, **kwargs):
        return object()

    monkeypatch.setattr(graph, "run_career_workflow_async", mocked_workflow)
    monkeypatch.setattr(adapters, "serialize_career_report", lambda _: {
        "target_role": "Data Analyst",
        "target_location": "India",
        "readiness_score": 72,
        "market_research": {"data_mode": "live", "sample_size": 4, "postings": [{}, {}, {}, {}]},
        "roadmap": {"weeks": []},
    })

    with pytest.raises(RuntimeError, match="below the approved sample threshold"):
        asyncio.run(runner._run())


@pytest.mark.parametrize(("exception", "category", "stage", "status"), [
    ("jsearch_request", "jsearch_request_failure", "jsearch_request", None),
    ("jsearch_response", "jsearch_response_validation_failure", "jsearch_response_validation", 200),
    ("market_config", "market_collection_failure", "market_collection", None),
    ("gemini_config", "gemini_market_analysis_configuration_failure", "gemini_market_analysis", None),
    ("profiler_config", "gemini_profiler_configuration_failure", "gemini_profiler", None),
    ("profiler_auth", "gemini_authentication_failure", "gemini_profiler", 403),
    ("profiler_quota", "gemini_rate_limit_failure", "gemini_profiler", 429),
    ("profiler_timeout", "gemini_timeout", "gemini_profiler", None),
    ("gemini_auth", "gemini_authentication_failure", "gemini_market_analysis", 403),
    ("gemini_quota", "gemini_rate_limit_failure", "gemini_market_analysis", 429),
    ("gemini_timeout", "gemini_timeout", "gemini_market_analysis", None),
    ("gemini_invalid", "invalid_structured_gemini_response", "gemini_market_analysis", None),
    ("adapter", "market_aggregation_or_adapter_validation_failure", "market_adapter_validation", None),
])
def test_sanitized_failure_diagnostics_classify_known_failure_paths(exception, category, stage, status):
    from app.market.errors import (
        InvalidMarketResponseError, MarketAnalysisBatchError,
        MarketAnalysisConfigurationError, MarketAnalysisTimeoutError, MarketConfigurationError,
        MarketProviderError,
    )
    from app.workflow.exceptions import MarketProviderFailureError

    secret_marker = "DO_NOT_PRINT_SENSITIVE_MESSAGE"
    if exception == "jsearch_request":
        root = OSError(secret_marker)
        error = MarketProviderError(secret_marker)
        error.__cause__ = root
    elif exception == "jsearch_response":
        error = InvalidMarketResponseError(secret_marker)
    elif exception == "market_config":
        error = MarketConfigurationError(secret_marker)
    elif exception == "gemini_config":
        error = MarketAnalysisConfigurationError(
            secret_marker, original_exception_type="ProfilerConfigurationError", category="configuration")
    elif exception == "profiler_config":
        error = ProfilerConfigurationError(secret_marker)
    elif exception == "profiler_auth":
        error = ProfilerProviderError(secret_marker, http_status=403, category="authentication")
    elif exception == "profiler_quota":
        error = ProfilerRateLimitError(secret_marker, http_status=429, category="quota")
    elif exception == "profiler_timeout":
        error = ProfilerTimeoutError(secret_marker, category="timeout")
    elif exception == "gemini_auth":
        error = MarketAnalysisBatchError(
            secret_marker, original_exception_type="Forbidden", http_status=403, category="authentication")
    elif exception == "gemini_quota":
        error = MarketAnalysisBatchError(
            secret_marker, original_exception_type="ResourceExhausted", http_status=429, category="quota")
    elif exception == "gemini_timeout":
        error = MarketAnalysisTimeoutError(
            secret_marker, original_exception_type="TimeoutError", category="timeout")
    elif exception == "gemini_invalid":
        error = MarketAnalysisBatchError(
            secret_marker, original_exception_type="ResponseValidationError", category="invalid_response")
    else:
        error = MarketProviderFailureError(secret_marker, node="market_research", details={"source_type": "ValueError"})
        error.__cause__ = ValueError(secret_marker)

    stats = {
        "jsearch_http_attempts": 1,
        "jsearch_http_status": status,
        "parsed_posting_count": 8,
        "collected_posting_count": 3,
        "analyzed_posting_count": 3,
        "gemini_profiler_attempts": 1,
        "gemini_market_analysis_attempts": 1,
    }
    diagnostic = runner._failure_details(error, stats)

    assert diagnostic["safe_error_category"] == category
    assert diagnostic["failed_stage"] == stage
    assert diagnostic["http_status"] == status
    assert diagnostic["provider_attempts"] == {
        "jsearch_http": 1, "gemini_profiler": 1, "gemini_market_analysis": 1,
    }
    assert diagnostic["collected_posting_count"] == 3
    assert secret_marker not in json.dumps(diagnostic)


def test_diagnostic_hooks_count_mocked_http_and_gemini_attempts_without_retaining_payloads(monkeypatch):
    import httpx
    from google.genai import models
    from app.agents.market_agent import MARKET_SYSTEM_INSTRUCTION

    async def mocked_generate(self, **kwargs):
        return object()

    monkeypatch.setattr(models.AsyncModels, "generate_content", mocked_generate)
    stats = {
        "jsearch_http_attempts": 0,
        "jsearch_http_status": None,
        "parsed_posting_count": None,
        "collected_posting_count": None,
        "analyzed_posting_count": 0,
        "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 0,
    }
    uninstall = runner._install_diagnostic_hooks(stats)

    async def exercise_mocked_boundaries():
        model_client = object.__new__(models.AsyncModels)
        await models.AsyncModels.generate_content(
            model_client,
            model="offline-test-model",
            contents=json.dumps({"postings": [
                {"posting_id": "offline-1", "description": "Fictional description A"},
                {"posting_id": "offline-2", "description": "Fictional description B"},
            ]}),
            config={"system_instruction": MARKET_SYSTEM_INSTRUCTION},
        )

        def handler(request):
            return httpx.Response(200, json={"status": "OK"}, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            response = await client.get("https://api.openwebninja.com/jsearch/search-v2")
            assert response.status_code == 200

    try:
        asyncio.run(exercise_mocked_boundaries())
    finally:
        uninstall()

    assert stats["jsearch_http_attempts"] == 1
    assert stats["jsearch_http_status"] == 200
    assert stats["gemini_market_analysis_attempts"] == 1
    assert stats["analyzed_posting_count"] == 2


def test_gemini_failure_does_not_misreport_successful_jsearch_status():
    from app.market.errors import MarketAnalysisConfigurationError

    diagnostic = runner._failure_details(
        MarketAnalysisConfigurationError("safe"),
        {"jsearch_http_attempts": 1, "jsearch_http_status": 200,
         "parsed_posting_count": 6, "collected_posting_count": 4,
         "analyzed_posting_count": 4, "gemini_profiler_attempts": 1,
         "gemini_market_analysis_attempts": 1},
    )

    assert diagnostic["safe_error_category"] == "gemini_market_analysis_configuration_failure"
    assert diagnostic["http_status"] is None
