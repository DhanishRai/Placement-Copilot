"""Provider-neutral collection pipeline; internal Phase 5 interface."""

from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import os
from typing import Protocol, Callable

from dotenv import load_dotenv
from pathlib import Path

from app.schemas.job_posting import JobCollectionResult, JobPosting
from .errors import InvalidMarketQueryError
from .job_cache import JobCache
from .job_filter import filter_postings, deduplicate_postings, search_role, search_location


class JobProvider(Protocol):
    identity: str
    country: str
    language: str
    max_pages: int
    async def search(self, target_role: str, location: str) -> tuple[list[JobPosting], list[str]]: ...


_default_cache: JobCache | None = None


def _configured_cache() -> JobCache:
    global _default_cache
    if _default_cache is None:
        try:
            ttl = int(os.getenv("JOB_MARKET_CACHE_TTL_SECONDS", "21600"))
        except ValueError as exc:
            from .errors import MarketConfigurationError
            raise MarketConfigurationError("JOB_MARKET_CACHE_TTL_SECONDS must be an integer.") from exc
        if ttl < 0:
            from .errors import MarketConfigurationError
            raise MarketConfigurationError("JOB_MARKET_CACHE_TTL_SECONDS must be nonnegative.")
        _default_cache = JobCache(ttl_seconds=ttl)
    return _default_cache


def _query_text(value: str, label: str, maximum: int) -> str:
    if not isinstance(value, str):
        raise InvalidMarketQueryError(f"{label} must be text")
    normalized = " ".join(value.split())
    if not normalized or len(normalized) > maximum:
        raise InvalidMarketQueryError(f"{label} must contain 1 to {maximum} characters")
    return normalized


async def collect_jobs(target_role: str, location: str | None = None, *,
                       provider: JobProvider | None = None, cache: JobCache | None = None,
                       clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> JobCollectionResult:
    """Collect validated jobs. This does not replace Phase 6 research_market()."""
    role = _query_text(target_role, "target_role", 120)
    requested_location = None if location is None else _query_text(location, "location", 120)
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
    if provider is None:
        selected = os.getenv("JOB_MARKET_PROVIDER", "jsearch").strip().lower()
        if selected != "jsearch":
            from .errors import MarketConfigurationError
            raise MarketConfigurationError("Unsupported JOB_MARKET_PROVIDER configuration.")
        from .jsearch_provider import JSearchProvider
        provider = JSearchProvider()
    effective_location = requested_location or "India"
    provider_role = search_role(role)
    provider_location = search_location(effective_location)
    if cache is None:
        cache = _configured_cache()
    identity = f"{provider.identity}:{provider.country}:{provider.language}:{provider.max_pages}:all-dates"
    normalized_key = "|".join((identity, role.casefold(), effective_location.casefold(), "entry-level-v2"))
    cache_key = hashlib.sha256(normalized_key.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    records, warnings = await provider.search(provider_role, provider_location)
    if provider_role != role:
        warnings.append(f"Requested role '{role}' searched as '{provider_role}'; related AI engineering titles were evaluated by explicit equivalence rules.")
    if provider_location != effective_location:
        warnings.append(f"Requested location '{effective_location}' searched as '{provider_location}'; only matching city evidence is eligible.")
    deduped, duplicates = deduplicate_postings(records)
    filtered, rejected = filter_postings(deduped, role, requested_location or "India")
    if duplicates:
        warnings.append(f"Removed {duplicates} duplicate posting(s).")
    if rejected:
        warnings.append(f"Filtered {rejected} posting(s) by conservative relevance/seniority/location rules.")
    if not filtered:
        warnings.append("Search completed with no usable postings after provider validation and filtering.")
    elif len(filtered) < 5:
        warnings.append("Only a small sample was collected; it may not represent the job market.")
    result = JobCollectionResult(target_role=role, location=effective_location,
        retrieved_at=clock().astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        data_mode="live", postings=filtered, warnings=warnings)
    cache.set(cache_key, result)
    return result
