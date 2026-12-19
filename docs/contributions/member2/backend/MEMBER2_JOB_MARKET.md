# Member 2: Job market collection (Phase 5)

This is a provisional v0.1 internal collection module. It does not implement Phase 6 `research_market()`, shared `MarketResearchResult`, demand frequencies, Gemini extraction, skill matching, or readiness analysis. The `JobPosting` contract is provisional until the team approves it.

## Provider choice and references

The implementation uses OpenWeb Ninja's direct JSearch API rather than RapidAPI because the requested integration uses the provider's direct developer endpoint and `x-api-key` authentication. It does not scrape job sites or follow application links. Official references: [JSearch product page](https://www.openwebninja.com/api/jsearch), [JSearch API docs](https://www.openwebninja.com/api/jsearch/docs), and [OpenWeb Ninja terms](https://www.openwebninja.com/terms). The product page documents `search-v2`, query/country/language, cursor pagination, direct API key header, and a 200 request/month free tier. Current account quotas, India coverage, and rights for the project's exact use need developer verification. The API docs page is JavaScript-rendered and did not expose parameter details in this source review; `date_posted` is therefore not sent. The effective cache window is documented as all dates until that parameter is verified.

## Setup

Add `JSEARCH_API_KEY` to the private `backend/.env` or process environment. The example `.env.member2.example` contains only an empty placeholder. Configuration loading resolves `backend/.env` relative to this module and uses `override=False`; importing modules does not make requests or require credentials. The key is sent only as `x-api-key` to the fixed HTTPS endpoint and is not part of cache keys or error messages.

Settings: `JOB_MARKET_PROVIDER=jsearch`, `JOB_MARKET_COUNTRY=in`, `JOB_MARKET_LANGUAGE=en`, `JOB_MARKET_MAX_PAGES=3`, and `JOB_MARKET_CACHE_TTL_SECONDS=21600`. The API key is required only when constructing the default live provider. Current cache capacity is 64 entries. `httpx` is a direct dependency. The exact installed `httpx`, `google-genai`, Pydantic, and `python-dotenv` versions were not supplied, so the manifest leaves exact versions to be recorded by the developer.

## Query and pagination

The provisional internal entry point is `async collect_jobs(target_role: str, location: str | None = None) -> JobCollectionResult` in `app.market.job_provider`. Provider, cache, and clock can be injected for tests. This interface is independent from FastAPI, database services, and LangGraph and is not a replacement for Phase 6's proposed `research_market()`.

Inputs are whitespace-normalized, require nonblank strings, and are limited to 120 characters. Search text is `entry level {role} jobs in {effective location}`. Missing location means India; country/language default to `in`/`en`. Query wording encourages entry-level results but cannot guarantee classification. The implementation requests one page at a time and passes the returned cursor. It stops at the configured page limit (default 3, hard maximum 5), absent/empty results, repeated cursor, attempt cap (2/page and 6 total), or 90-second total budget. Per-request timeout is 20 seconds. 5xx and network timeouts receive bounded retries; credentials and rate-limit errors are not retried. `Retry-After` is respected up to five seconds. Redirects are disabled. Each page or retry may consume quota, including failed requests, so start with a small page limit.

The provider contract is mapped from `data.jobs`: `job_id` → `source_id`; constant `JSearch` → `source`; `job_apply_link` → `source_url`; `job_title` → `title`; `employer_name` → `company`; `job_location`, otherwise available city/state/country → `location`; `job_posted_at_datetime_utc` → `posted_at`; and `job_description` → `description`. The URL is an aggregated provider's application URL, not asserted to be an employer-owned original. Missing metadata stays null. Invalid records are skipped with counts in safe warnings; a malformed envelope fails with a typed error. No description is generated or sent to Gemini.

## Filtering and duplicates

Filtering is deterministic and conservative: target-role tokens must overlap the title; explicit senior/lead/principal/manager titles are excluded; explicit mandatory experience of three or more years is excluded unless the text indicates preferred/desirable; and location mismatches are rejected. Remote roles under a location constraint require that location to appear in description evidence. Unknown experience is retained but not asserted to be entry-level. Indicators such as fresher, graduate, junior, trainee, and internship are useful signals, not a guarantee. Regex heuristics can miss phrasing or reject unusual roles; warnings report rejected totals. No location is widened silently.

Duplicates are removed in stable provider order, first by normalized `(source, source_id)`, then by SHA-256 of normalized title/company/location/entire description. Exact fingerprint matches are treated as the same advertisement; near-duplicates and distinct vacancies with the same role remain. This conservative method can miss paraphrases and can occasionally conflate identical copied text.

## Results, cache, and errors

`JobCollectionResult` carries target role, effective location, retrieval time, `data_mode` (`live`, `cached`, `synthetic`), postings, warnings, and derived `collected_count`. Empty results are valid and carry an explanatory warning. Small samples are flagged and should not be treated as representative of India's job market. Provider failures raise typed `MarketError` subclasses and never fall back to fabricated jobs. Partial page failures currently raise rather than imply complete collection.

The in-memory TTL cache defaults to six hours and 64 entries, is process-local, and disappears on restart. Keys include provider/configuration, normalized role and location, country/language, all-dates search window, filter version, and page limit, but never credentials. Only successfully validated collection results are stored. Cache hits retain the original retrieval timestamp, return `data_mode=cached`, and are deep copies. No persistent cache is included. Before persistent storage, redistribution, or sending provider content to another AI service, verify applicable provider, original-source, privacy, and third-party rights. OpenWeb Ninja's terms describe API data use but leave responsibility for applicable laws and third-party rights with the user.

JSearch aggregates sources. Listings may be stale, duplicated, incomplete, geographically misclassified, or no longer active. Do not claim every item is an independently verified active vacancy. Do not claim India coverage until authenticated results are supplied and reviewed.

## Fixture and manual verification

`tests/fixtures/synthetic_jsearch_response.json` contains only fictional records, including duplicates, nonmatching/senior roles, nullable metadata, and invalid description data. The offline demo maps and filters the fixture and labels output synthetic:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.demo_job_market
```

Live mode is explicit and defaults to a single page:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_job_market --live --role "Data Analyst" --location "Bengaluru" --max-pages 1
```

Automated tests use fixtures, fakes, or `httpx.MockTransport`; they must not issue real requests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_job_posting.py tests/test_job_provider.py tests/test_jsearch_provider.py tests/test_job_filter.py tests/test_job_cache.py -vv
```

These commands are instructions only and were not executed in this source-only task. Runtime behavior, provider account access, actual response variations, quotas, and legal use remain for developer verification.
