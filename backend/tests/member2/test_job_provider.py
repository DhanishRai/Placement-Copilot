"""Collection pipeline tests use an injected fake and never access a network."""
import asyncio
from datetime import datetime, timezone
from app.market.job_provider import collect_jobs
from app.market.job_cache import JobCache
from app.schemas.job_posting import JobPosting


class FakeProvider:
    identity="fake"; country="in"; language="en"; max_pages=1
    def __init__(self): self.calls=0
    async def search(self, role, location):
        self.calls += 1
        return [JobPosting(source_id="1",source="JSearch",source_url=None,title="Junior Data Analyst",company="X",location="Pune, India",posted_at=None,description="Fictional listing")], []


def test_collection_and_cache_provenance():
    async def scenario():
        provider=FakeProvider(); cache=JobCache()
        clock=lambda: datetime(2026,1,1,tzinfo=timezone.utc)
        first=await collect_jobs(" Data   Analyst ","Pune",provider=provider,cache=cache,clock=clock)
        second=await collect_jobs("Data Analyst","Pune",provider=provider,cache=cache,clock=clock)
        assert first.data_mode == "live" and second.data_mode == "cached"
        assert second.collected_count == 1 and provider.calls == 1
    asyncio.run(scenario())
