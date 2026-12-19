"""Offline synthetic demonstration by default; --live explicitly enables JSearch."""

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

from app.market.errors import MarketError
from app.market.jsearch_provider import JSearchProvider
from app.market.job_provider import collect_jobs
from app.schemas.job_posting import JobPosting


class SyntheticProvider:
    identity="synthetic-fixture"; country="in"; language="en"; max_pages=1
    def __init__(self, jobs): self.jobs=jobs
    async def search(self, target_role, location): return self.jobs, ["Synthetic fixture data; not live vacancies."]


async def run(args):
    if args.live:
        result=await collect_jobs(args.role,args.location,provider=JSearchProvider(max_pages=args.max_pages))
    else:
        fixture=Path(__file__).resolve().parents[2]/"tests"/"member2"/"fixtures"/"synthetic_jsearch_response.json"
        envelope=json.loads(fixture.read_text(encoding="utf-8"))
        jobs=[]
        for raw in envelope["data"]["jobs"]:
            try:
                loc=raw.get("job_location") or ", ".join(str(raw[k]) for k in ("job_city","job_state","job_country") if raw.get(k)) or None
                jobs.append(JobPosting(source_id=raw.get("job_id"),source="JSearch",source_url=raw.get("job_apply_link"),title=raw.get("job_title"),company=raw.get("employer_name"),location=loc,posted_at=raw.get("job_posted_at_datetime_utc"),description=raw.get("job_description")))
            except Exception:
                continue
        result=await collect_jobs(args.role,args.location,provider=SyntheticProvider(jobs),clock=lambda: datetime.now(timezone.utc))
        result.data_mode="synthetic"
        result.warnings.insert(0,"SYNTHETIC fixture output; these are fictional test records.")
    print(f"Data mode: {result.data_mode}")
    print(f"Target role: {result.target_role}")
    print(f"Effective location: {result.location}")
    print(f"Retrieved at: {result.retrieved_at}")
    print(f"Usable postings: {result.collected_count}")
    for item in result.postings:
        print(f"- {item.title} | {item.company or 'Company unavailable'} | {item.source_url or 'URL unavailable'} | description: {len(item.description)} chars")
    for warning in result.warnings: print(f"Warning: {warning}")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true",help="Make an explicitly requested live API call")
    parser.add_argument("--role",default="Data Analyst")
    parser.add_argument("--location",default="Bengaluru")
    parser.add_argument("--max-pages",type=int,default=1)
    args=parser.parse_args()
    try: asyncio.run(run(args))
    except MarketError as exc:
        print(f"Job market collection failed: {exc}",file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__": raise SystemExit(main())
