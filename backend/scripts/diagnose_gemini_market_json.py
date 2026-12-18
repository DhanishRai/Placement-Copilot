"""One-call, fictional-input diagnostic for Gemini market JSON completeness.

Run from backend with C5_APPROVE_FICTIONAL_GEMINI_MARKET_DIAGNOSTIC=yes only
after explicitly approving the external Gemini request. It never calls JSearch
or the Profiler and never prints response content.
"""

from __future__ import annotations

import asyncio
import json
import os


def _fictional_collection():
    from app.schemas.job_posting import JobCollectionResult, JobPosting

    descriptions = [
        "At fictional Northstar Metrics, Data Analyst applicants need SQL and Excel. Communication is valued.",
        "Fictional Juniper Ledger seeks a Data Analyst. Power BI is required; Python is preferred.",
        "At made-up Harbor Signals, analysts use Tableau and SQL. Clear written communication is useful.",
        "Fictional Kite Orchard requests Statistics and Excel for its Data Analyst role. SQL is a plus.",
    ]
    postings = [JobPosting(
        source_id=f"synthetic-gemini-json-{index}", source="synthetic_fixture",
        source_url=None, title="Data Analyst", company=f"Fictional Employer {index}",
        location="Fictional location", posted_at=None, description=description,
    ) for index, description in enumerate(descriptions, start=1)]
    return JobCollectionResult(
        target_role="Data Analyst", location="Fictional test location",
        retrieved_at="2026-12-18T00:00:00Z", data_mode="synthetic", postings=postings,
        warnings=["Synthetic fictional diagnostic input; not job-market evidence."],
    )


async def _run(stats: dict) -> dict:
    from app.agents.gemini_provider import GeminiProvider
    from app.agents.market_agent import MarketAnalysisConfig, MarketResearchAgent

    provider = GeminiProvider()
    result = await MarketResearchAgent(
        provider=provider,
        config=MarketAnalysisConfig(
            batch_size=4, max_postings=4, min_sample_size=10,
            allow_synthetic_llm=True,
        ),
    ).analyze_collection(_fictional_collection())
    from scripts.run_c5_live_workflow import _safe_response_summary
    return {
        "workflow_status": "completed",
        "provider_attempt_budget": 1,
        "provider_attempts": {
            "jsearch_http": stats["jsearch_http_attempts"],
            "gemini_profiler": stats["gemini_profiler_attempts"],
            "gemini_market_analysis": stats["gemini_market_analysis_attempts"],
        },
        "fictional_postings_analyzed": result.sample_size,
        "market_skill_count": len(result.skills),
        "response": _safe_response_summary(provider.last_response_metadata),
    }


def main() -> int:
    gate = "C5_APPROVE_FICTIONAL_GEMINI_MARKET_DIAGNOSTIC"
    if os.getenv(gate, "").strip().casefold() != "yes":
        print(f"Blocked: set {gate}=yes only after approving one Gemini request with fictional inputs.")
        return 2

    from app.agents.gemini_provider import load_local_environment
    load_local_environment()
    if not os.getenv("GEMINI_API_KEY", "").strip() or not os.getenv("GEMINI_MODEL", "").strip():
        print(json.dumps({"workflow_status": "blocked", "safe_error_category": "missing_gemini_configuration"}))
        return 2

    # Keep both application and SDK attempts at one for this isolated request.
    import app.agents.gemini_provider as gemini_provider
    from google.genai import types

    gemini_provider.MAX_ATTEMPTS = 1
    original_http_options = types.HttpOptions

    def single_attempt_http_options(**kwargs):
        kwargs["retry_options"] = types.HttpRetryOptions(attempts=1)
        return original_http_options(**kwargs)

    gemini_provider.types.HttpOptions = single_attempt_http_options
    from scripts.run_c5_live_workflow import _install_diagnostic_hooks
    stats = {
        "jsearch_http_attempts": 0,
        "jsearch_http_status": None,
        "parsed_posting_count": None,
        "collected_posting_count": None,
        "analyzed_posting_count": 4,
        "gemini_profiler_attempts": 0,
        "gemini_market_analysis_attempts": 0,
    }
    uninstall_diagnostics = _install_diagnostic_hooks(stats)
    try:
        result = asyncio.run(_run(stats))
    except Exception as exc:
        from scripts.run_c5_live_workflow import _failure_details
        result = _failure_details(exc, stats)
        print(json.dumps(result, sort_keys=True))
        return 1
    finally:
        uninstall_diagnostics()
        gemini_provider.types.HttpOptions = original_http_options

    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
