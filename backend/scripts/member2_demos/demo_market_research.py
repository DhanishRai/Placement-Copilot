"""Offline synthetic, synthetic-plus-Gemini, and permission-gated live demos."""

import argparse
import asyncio
from dataclasses import replace
import json
from pathlib import Path
import sys

from app.agents.market_agent import MarketAnalysisConfig, MarketResearchAgent
from app.market.errors import MarketError
from app.market.market_analyzer import aggregate_market_research
from app.schemas.job_posting import JobCollectionResult
from app.schemas.market_research import MarketResearchResult, PostingAnalysisBatch

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "member2" / "fixtures"


def _synthetic_inputs():
    data = json.loads((FIXTURES / "synthetic_market_extractions.json").read_text(encoding="utf-8"))
    collection = JobCollectionResult(
        target_role="Data Analyst", location="Bengaluru", retrieved_at="2026-01-10T08:00:00Z",
        data_mode="synthetic", postings=data["postings"],
        warnings=["Synthetic fixture data; not live market postings."],
    )
    batch = PostingAnalysisBatch.model_validate({"analyses": data["analyses"]}, strict=True)
    return collection, batch


def _print_report(report: MarketResearchResult, *, evidence=False, batch=None):
    print(f"Data mode: {report.data_mode}")
    print(f"Target role: {report.target_role}")
    print(f"Effective location: {report.location or 'unspecified'}")
    print(f"Job retrieval timestamp: {report.retrieved_at}")
    print(f"Analyzed postings: {report.sample_size}")
    for skill in report.skills:
        print(f"- {skill.name}: {skill.posting_count}/{report.sample_size} ({skill.demand_frequency * 100:.1f}%)")
        print(f"  Evidence posting IDs: {', '.join(skill.evidence_posting_ids)}")
    print("Postings:")
    for posting in report.postings:
        print(f"- {posting.title} | {posting.company or 'Company unavailable'} | {posting.source_url or 'URL unavailable'}")
    for warning in report.warnings:
        print(f"Warning: {warning}")
    if evidence and batch is not None:
        print("Synthetic internal evidence:")
        for analysis in batch.analyses:
            for item in [*analysis.technical_skills, *analysis.soft_skills]:
                print(f"- {analysis.posting_id}: {item.name} [{item.requirement}] :: {item.evidence}")


async def _run(args):
    if args.mode == "offline":
        collection, batch = _synthetic_inputs()
        report = aggregate_market_research(collection, batch)
        _print_report(report, evidence=args.show_evidence, batch=batch)
    elif args.mode == "gemini-synthetic":
        collection, _ = _synthetic_inputs()
        config = MarketAnalysisConfig.from_environment()
        config = replace(config, allow_synthetic_llm=True)
        agent = MarketResearchAgent(config=config)
        report = await agent.analyze_collection(collection)
        _print_report(report, evidence=args.show_evidence)
        print("Gemini analyzed fictional synthetic job descriptions; data provenance remains synthetic.")
    else:
        config = MarketAnalysisConfig.from_environment()
        from app.market.job_provider import collect_jobs
        from app.market.jsearch_provider import JSearchProvider

        provider = JSearchProvider(max_pages=args.max_pages)

        async def collector(role, location):
            return await collect_jobs(role, location, provider=provider)

        agent = MarketResearchAgent(collector=collector, config=config)
        report = await agent.research_market(args.role, args.location)
        _print_report(report)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--gemini-synthetic", action="store_true", help="Send only fictional fixture postings to Gemini")
    mode.add_argument("--live", action="store_true", help="Collect live postings and analyze them; requires explicit processing permission")
    parser.add_argument("--role", default="Data Analyst")
    parser.add_argument("--location", default="Bengaluru")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--show-evidence", action="store_true", help="Display fixture evidence in offline mode")
    args = parser.parse_args()
    args.mode = "live" if args.live else "gemini-synthetic" if args.gemini_synthetic else "offline"
    if not 1 <= args.max_pages <= 5:
        parser.error("--max-pages must be between 1 and 5")
    try:
        asyncio.run(_run(args))
    except MarketError as exc:
        print(f"Market analysis failed: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
