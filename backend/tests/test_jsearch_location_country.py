"""Offline regressions for preserving JSearch country evidence in locations."""

import asyncio

import httpx
import pytest

from app.market.job_cache import JobCache
from app.market.job_filter import deduplicate_postings, filter_postings
from app.market.job_provider import collect_jobs
from app.market.jsearch_provider import JSearchProvider


def job(job_id, *, title="Data Analyst", location=None, country=None,
        city=None, state=None, description="Analyze datasets.", company=None,
        apply_url=None):
    return {
        "job_id": job_id,
        "job_title": title,
        "employer_name": company or f"Example {job_id}",
        "job_apply_link": apply_url,
        "job_location": location,
        "job_country": country,
        "job_city": city,
        "job_state": state,
        "job_description": description,
    }


def collect_payload(jobs):
    async def scenario():
        async def handler(request):
            assert request.url.host == "api.openwebninja.com"
            assert request.url.path == "/jsearch/search-v2"
            return httpx.Response(200, json={"status": "OK", "data": {"jobs": jobs, "cursor": None}})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider = JSearchProvider(api_key="synthetic-test-key", client=client, max_pages=1)
        try:
            return await collect_jobs(
                "Data Analyst", "India", provider=provider, cache=JobCache(ttl_seconds=0)
            )
        finally:
            await client.aclose()

    return asyncio.run(scenario())


def parse_records(jobs):
    async def scenario():
        async def handler(request):
            return httpx.Response(200, json={"status": "OK", "data": {"jobs": jobs, "cursor": None}})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            return await JSearchProvider(
                api_key="synthetic-test-key", client=client, max_pages=1
            ).search("Data Analyst", "India")
        finally:
            await client.aclose()

    return asyncio.run(scenario())


@pytest.mark.parametrize("location", [
    "Bengaluru, Karnataka",
    "Hyderabad, Telangana",
    "Mumbai, Maharashtra",
])
def test_indian_city_state_with_country_is_retained(location):
    result = collect_payload([job("india-1", location=location, country="India")])
    assert result.collected_count == 1
    assert result.postings[0].location == f"{location}, India"


def test_country_already_present_is_not_duplicated():
    result = collect_payload([job(
        "india-existing", location="Mumbai, Maharashtra, India", country="India"
    )])
    assert result.postings[0].location == "Mumbai, Maharashtra, India"
    assert result.collected_count == 1


def test_country_only_and_missing_city_state_are_preserved():
    country_only = collect_payload([job("country-only", country="India")])
    city_only = collect_payload([job("city-only", city="Hyderabad", country="India")])
    missing_city = collect_payload([job("state-only", state="Karnataka", country="India")])
    assert country_only.postings[0].location == "India"
    assert country_only.collected_count == 1
    assert city_only.postings[0].location == "Hyderabad, India"
    assert city_only.collected_count == 1
    assert missing_city.postings[0].location == "Karnataka, India"
    assert missing_city.collected_count == 1


def test_missing_country_is_not_inferred_from_search_request():
    result = collect_payload([job("no-country", location="Bengaluru, Karnataka")])
    assert result.postings == []
    assert any("Filtered 1 posting" in warning for warning in result.warnings)


def test_confirmed_india_country_code_is_normalized_and_accepted():
    result = collect_payload([job("country-code", location="Bengaluru, Karnataka", country="IN")])
    assert result.collected_count == 1
    assert result.postings[0].location == "Bengaluru, Karnataka, India"
    parsed, _ = parse_records([job("country-code", location="Bengaluru, Karnataka", country="IN")])
    assert parsed[0].location == "Bengaluru, Karnataka, India"


@pytest.mark.parametrize("country", ["IN", "in", "iN", "India", "india", "INDIA"])
def test_india_code_and_name_case_variations_normalize_consistently(country):
    result = collect_payload([job("case-variant", location="Bengaluru, Karnataka", country=country)])
    assert result.collected_count == 1
    assert result.postings[0].location == "Bengaluru, Karnataka, India"


def test_explicit_foreign_country_is_not_eligible():
    foreign = collect_payload([job(
        "foreign", location="Toronto, Ontario", country="Canada"
    )])
    foreign_code = collect_payload([job(
        "foreign-code", location="Toronto, Ontario", country="CA"
    )])
    assert foreign.postings == []
    assert foreign_code.postings == []


def test_conflicting_location_and_country_evidence_is_preserved_without_guessing():
    india_location_foreign_country = collect_payload([job(
        "conflict-a", location="Toronto, Ontario, India", country="Canada"
    )])
    foreign_location_india_country = collect_payload([job(
        "conflict-b", location="Toronto, Ontario, Canada", country="IN"
    )])
    assert india_location_foreign_country.postings == []
    assert foreign_location_india_country.postings == []
    parsed, _ = parse_records([job(
        "conflict-b", location="Toronto, Ontario, Canada", country="IN"
    )])
    assert parsed[0].location == "Toronto, Ontario, Canada, India"


def test_unknown_country_is_not_overridden_by_an_india_location_component():
    result = collect_payload([job(
        "unknown-conflict", location="Mysuru, Karnataka, India", country="ZZ"
    )])
    assert result.postings == []


def test_remote_policy_is_unchanged_and_missing_location_stays_allowed():
    remote_in_country = collect_payload([job(
        "remote-in", location="Remote", country="India",
        description="Remote position available to candidates in India.",
    )])
    remote_without_country_evidence = collect_payload([job(
        "remote-global", location="Remote", country="India",
        description="Remote position available worldwide.",
    )])
    conflicting_remote = collect_payload([job(
        "remote-conflict", location="Remote, Canada, India", country="India",
        description="Remote position available to candidates in India.",
    )])
    missing_location = collect_payload([job("missing-location")])
    assert remote_in_country.collected_count == 1
    assert remote_without_country_evidence.postings == []
    assert conflicting_remote.postings == []
    assert missing_location.collected_count == 1


def test_role_seniority_and_deduplication_rules_are_unchanged():
    result = collect_payload([
        job("junior", title="Junior Data Analyst", location="Pune, India"),
        job("senior", title="Senior Data Analyst", location="Pune, India"),
        job("wrong-role", title="Business Analyst", location="Pune, India"),
        job("junior", title="Junior Data Analyst", location="Pune, India"),
    ])
    assert [item.source_id for item in result.postings] == ["junior"]
    assert any("duplicate" in warning.casefold() for warning in result.warnings)
    assert any("Filtered 2 posting" in warning for warning in result.warnings)


def test_previous_nine_record_fixture_counts_before_and_after_country_fix():
    records = [
        job("a1", location="Bengaluru, Karnataka", country="India", company="A", description="Analyze datasets."),
        job("a2", location="Pune, Maharashtra", country="India", company="B", description="Build reports."),
        job("a3", location="Pune, Maharashtra, India", country="India", company="C", description="Build dashboards."),
        job("a4", title="Senior Data Analyst", location="Delhi, India", country="India", company="D"),
        job("a5", location="Remote", country="India", company="E", description="Remote role available in India."),
        job("a6", location="Remote", country="India", company="F", description="Remote role available globally."),
        job("a7", title="Business Analyst", location="Delhi, India", country="India", company="G"),
        job("a8", location="Bengaluru, Karnataka", country="India", company="A", description="Analyze datasets."),
        # Invalid record: provider omitted the required identifier.
        {key: value for key, value in job("ignored", location="Delhi, India", country="India").items()
         if key != "job_id"},
    ]

    # Previous parser behavior ignored job_country whenever job_location existed.
    old_parsed = collect_payload([
        {**record, "job_country": None} if record.get("job_location") else record
        for record in records
    ])
    corrected = collect_payload(records)

    assert old_parsed.collected_count == 2
    assert corrected.collected_count == 4
    assert len(corrected.postings) == 4
    assert {item.source_id for item in corrected.postings} == {"a1", "a2", "a3", "a5"}


def test_sanitized_ten_record_observation_recovers_exactly_seven():
    records = [
        job("recovered-1", location="Bengaluru, Karnataka", country="IN"),
        job("recovered-2", location="Hyderabad, Telangana", country="IN"),
        job("recovered-3", location="Mumbai, Maharashtra", country="IN"),
        job("recovered-4", location="Pune, Maharashtra", country="IN"),
        job("recovered-5", location="Chennai, Tamil Nadu", country="IN"),
        job("recovered-6", location="Delhi, Delhi", country="IN"),
        job("already-india", location="Pune, India", country="India"),
        job("unknown-country", location="Mysuru, Karnataka", country="ZZ"),
        job("wrong-role", title="Business Analyst", location="Mumbai, Maharashtra", country="IN"),
        job("senior-role", title="Senior Data Analyst", location="Delhi, Delhi", country="IN"),
    ]
    result = collect_payload(records)

    assert result.collected_count == 7
    assert {item.source_id for item in result.postings} == {
        "recovered-1", "recovered-2", "recovered-3", "recovered-4",
        "recovered-5", "recovered-6", "already-india",
    }

    # Reproduce the previously deployed literal-country parser on the same
    # sanitized response, without a second provider call.
    from app.schemas.job_posting import JobPosting
    old_parsed = []
    for raw in records:
        old_location = raw.get("job_location")
        if not old_location:
            parts = [raw.get(key) for key in ("job_city", "job_state", "job_country") if raw.get(key)]
            old_location = ", ".join(parts) or None
        elif raw.get("job_country") and raw["job_country"].casefold() not in old_location.casefold():
            old_location = f"{old_location}, {raw['job_country']}"
        old_parsed.append(JobPosting(
            source_id=raw["job_id"], source="JSearch", source_url=raw["job_apply_link"],
            title=raw["job_title"], company=raw["employer_name"], location=old_location,
            posted_at=None, description=raw["job_description"],
        ))
    old_unique, _ = deduplicate_postings(old_parsed)
    old_role_and_seniority, _ = filter_postings(old_unique, "Data Analyst", None)
    old_relevant = [
        posting for posting in old_role_and_seniority
        if not posting.location or "india" in posting.location.casefold()
    ]
    assert len(old_relevant) == 1
