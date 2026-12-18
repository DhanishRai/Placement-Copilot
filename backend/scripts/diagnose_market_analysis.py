"""Isolated, gated JSearch-to-Gemini market-analysis diagnostic.

Unlike the full workflow runner, this never invokes the Gemini Profiler.
It sends at most four collected job descriptions in one market batch.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from scripts.run_c5_live_workflow import (
    BACKEND_DIR,
    _failure_details,
    _install_diagnostic_hooks,
    _prepare_request_caps,
    _safe_stats,
)


async def _run() -> dict:
    from app.agents.market_agent import MarketResearchAgent

    result = await MarketResearchAgent().research_market("Data Analyst", "India")
    return {
        "workflow_status": "completed",
        "failed_stage": None,
        "target_role": result.target_role,
        "target_location": result.location,
        "market_data_mode": result.data_mode,
        "collected_and_analyzed_posting_count": result.sample_size,
        "market_skill_count": len(result.skills),
        "warning_count": len(result.warnings),
    }


def main() -> int:
    if os.getenv("C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI", "").strip().casefold() != "yes":
        print("Blocked: explicit C5_APPROVE_LIVE_POSTING_TEXT_TO_GEMINI=yes approval is required before sending job descriptions to Gemini.")
        return 2

    from dotenv import load_dotenv
    load_dotenv(BACKEND_DIR / ".env", override=False)
    missing = [name for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "JSEARCH_API_KEY")
               if not os.getenv(name, "").strip()]
    if missing:
        print(json.dumps({"workflow_status": "blocked", "missing_configuration_names": missing}))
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
        print(json.dumps(_failure_details(exc, stats), sort_keys=True))
        return 1
    finally:
        uninstall_diagnostics()

    result.update(_safe_stats(stats))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
