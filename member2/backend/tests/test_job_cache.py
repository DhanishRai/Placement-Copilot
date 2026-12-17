"""TTL and defensive-copy tests use an injected monotonic clock."""
from app.market.job_cache import JobCache
from app.schemas.job_posting import JobCollectionResult


def test_cache_hit_copy_and_expiry():
    now=[0.0]; cache=JobCache(ttl_seconds=5,max_entries=2,clock=lambda:now[0])
    result=JobCollectionResult(target_role="Data Analyst",location="India",retrieved_at="2026-01-01T00:00:00Z",data_mode="live",postings=[],warnings=[])
    cache.set("a",result); hit=cache.get("a")
    assert hit.data_mode=="cached" and hit.retrieved_at==result.retrieved_at
    hit.warnings.append("mutated")
    assert cache.get("a").warnings==[]
    now[0]=5
    assert cache.get("a") is None
