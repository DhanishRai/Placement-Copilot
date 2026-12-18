"""OpenWeb Ninja direct JSearch adapter with bounded cursor pagination."""

from __future__ import annotations
import asyncio
import json
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable

import httpx
from dotenv import load_dotenv

from app.schemas.job_posting import JobPosting
from .country_normalization import normalize_provider_country
from .errors import (MarketAuthenticationError, MarketConfigurationError,
    MarketProviderError, MarketRateLimitError, MarketTimeoutError,
    InvalidMarketResponseError)

ENDPOINT = "https://api.openwebninja.com/jsearch/search-v2"
HARD_MAX_PAGES = 5
MAX_ATTEMPTS_PER_PAGE = 2
MAX_HTTP_ATTEMPTS = 6
REQUEST_TIMEOUT_SECONDS = 20
COLLECTION_BUDGET_SECONDS = 90


class JSearchProvider:
    identity = "openwebninja-jsearch"

    def __init__(self, *, api_key: str | None = None, country: str | None = None,
                 language: str | None = None, max_pages: int | None = None,
                 client: httpx.AsyncClient | None = None,
                 sleep: Callable[[float], object] = asyncio.sleep,
                 monotonic: Callable[[], float] = time.monotonic):
        load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
        self._api_key = api_key if api_key is not None else os.getenv("JSEARCH_API_KEY")
        self.country = (country or os.getenv("JOB_MARKET_COUNTRY") or "in").strip().lower()
        self.language = (language or os.getenv("JOB_MARKET_LANGUAGE") or "en").strip().lower()
        configured_pages = max_pages if max_pages is not None else int(os.getenv("JOB_MARKET_MAX_PAGES", "3"))
        self.max_pages = max(1, min(int(configured_pages), HARD_MAX_PAGES))
        self._client = client
        self._owns_client = client is None
        self._sleep, self._monotonic = sleep, monotonic

    @staticmethod
    def build_query(role: str, location: str) -> str:
        return f"entry level {role} jobs in {location}"

    @staticmethod
    def _posting_location(raw: dict) -> str | None:
        """Preserve provider location components without inferring a country.

        The confirmed ISO alpha-2 value ``IN`` is normalized to ``India``.
        Other unsupported codes are preserved verbatim and are not inferred from
        the request parameters.
        """
        location = raw.get("job_location")
        if not location:
            components = [raw.get(key) for key in ("job_city", "job_state") if raw.get(key)]
            location = ", ".join(components) or None

        country = raw.get("job_country")
        if country is None or country == "":
            return location
        if not isinstance(country, str):
            raise ValueError("job_country must be text when present")
        country = normalize_provider_country(country)
        if not country:
            return location
        if location is None or location == "":
            return country
        if not isinstance(location, str):
            # Leave malformed location data for strict JobPosting validation.
            return location

        for component in location.split(","):
            if normalize_provider_country(component).casefold() == country.casefold():
                return location
        return f"{location}, {country}"

    async def search(self, target_role: str, location: str) -> tuple[list[JobPosting], list[str]]:
        if not self._api_key:
            raise MarketConfigurationError("JSEARCH_API_KEY is not configured.")
        client = self._client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False)
        deadline = self._monotonic() + COLLECTION_BUDGET_SECONDS
        attempts = 0
        cursor: str | None = None
        seen_cursors: set[str] = set()
        postings: list[JobPosting] = []
        warnings: list[str] = []
        try:
            for page in range(self.max_pages):
                params = {"query": self.build_query(target_role, location), "country": self.country,
                          "language": self.language}
                if cursor:
                    params["cursor"] = cursor
                payload = None
                for attempt in range(MAX_ATTEMPTS_PER_PAGE):
                    if attempts >= MAX_HTTP_ATTEMPTS or self._monotonic() >= deadline:
                        warnings.append("Collection stopped at the configured HTTP/time budget.")
                        break
                    attempts += 1
                    try:
                        response = await client.get(ENDPOINT, params=params, headers={"x-api-key": self._api_key},
                                                    timeout=min(REQUEST_TIMEOUT_SECONDS, max(0.1, deadline-self._monotonic())) )
                    except asyncio.CancelledError:
                        raise
                    except httpx.TimeoutException as exc:
                        if attempt + 1 == MAX_ATTEMPTS_PER_PAGE:
                            raise MarketTimeoutError("JSearch request timed out.") from exc
                        await self._sleep(min(0.5 * (attempt + 1), max(0, deadline-self._monotonic())))
                        continue
                    except httpx.RequestError as exc:
                        if attempt + 1 == MAX_ATTEMPTS_PER_PAGE:
                            raise MarketProviderError("JSearch network request failed.") from exc
                        await self._sleep(min(0.5 * (attempt + 1), max(0, deadline-self._monotonic())))
                        continue
                    status = response.status_code
                    if status in (401, 403):
                        raise MarketAuthenticationError("JSearch rejected credentials or permissions.")
                    if status == 429:
                        raise MarketRateLimitError("JSearch rate limit was reached.")
                    if status >= 500:
                        if attempt + 1 < MAX_ATTEMPTS_PER_PAGE:
                            retry_after = response.headers.get("Retry-After")
                            delay = 0.5 * (attempt + 1)
                            if retry_after:
                                try: delay = min(float(retry_after), 5.0)
                                except ValueError:
                                    try: delay = min(max(0, (parsedate_to_datetime(retry_after)-datetime.now(timezone.utc)).total_seconds()), 5.0)
                                    except (TypeError, ValueError): pass
                            await self._sleep(min(delay, max(0, deadline-self._monotonic())))
                            continue
                        raise MarketProviderError("JSearch service returned a server error.")
                    if status >= 400:
                        raise MarketProviderError(f"JSearch returned HTTP {status}.")
                    try:
                        payload = response.json()
                    except (ValueError, json.JSONDecodeError) as exc:
                        raise InvalidMarketResponseError("JSearch returned invalid JSON.") from exc
                    break
                if payload is None:
                    break
                status_value = payload.get("status") if isinstance(payload, dict) else None
                if not isinstance(status_value, str) or status_value.casefold() not in {"ok", "success"}:
                    raise InvalidMarketResponseError("JSearch response status is missing or unsuccessful.")
                data = payload.get("data") if isinstance(payload, dict) else None
                jobs = data.get("jobs") if isinstance(data, dict) else None
                if not isinstance(data, dict) or not isinstance(jobs, list):
                    raise InvalidMarketResponseError("JSearch response envelope is malformed.")
                before = len(postings)
                invalid = 0
                for raw in jobs:
                    try:
                        if not isinstance(raw, dict): raise ValueError("not an object")
                        location_text = self._posting_location(raw)
                        posting = JobPosting(source_id=raw.get("job_id"), source="JSearch",
                            source_url=raw.get("job_apply_link"), title=raw.get("job_title"),
                            company=raw.get("employer_name"), location=location_text,
                            posted_at=raw.get("job_posted_at_datetime_utc"), description=raw.get("job_description"))
                        postings.append(posting)
                    except Exception:
                        invalid += 1
                if invalid:
                    warnings.append(f"Rejected {invalid} invalid posting record(s) on page {page+1}.")
                next_cursor = data.get("cursor")
                if not jobs:
                    warnings.append("Provider returned no postings.")
                    break
                if not next_cursor:
                    break
                if not isinstance(next_cursor, str):
                    raise InvalidMarketResponseError("JSearch cursor has an invalid type.")
                if next_cursor in seen_cursors or next_cursor == cursor:
                    warnings.append("Pagination stopped because the provider repeated a cursor.")
                    break
                seen_cursors.add(next_cursor)
                cursor = next_cursor
                if len(postings) == before:
                    # Continue paging only within explicit page/attempt limits.
                    continue
            return postings, warnings
        except (MarketConfigurationError, MarketAuthenticationError, MarketRateLimitError,
                MarketTimeoutError, InvalidMarketResponseError, MarketProviderError):
            raise
        finally:
            if self._owns_client:
                await client.aclose()
