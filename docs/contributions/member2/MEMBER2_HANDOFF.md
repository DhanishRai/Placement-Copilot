# Member 2 Integration Handoff

Status: implementation handoff for team review. Member 2 schemas remain provisional version 0.1 until the team approves the shared contracts. This document records the local implementation and supplied verification evidence; it does not claim production readiness.

## A. Project overview and responsibilities

Member 2 owns resume extraction and preprocessing, the Gemini Profiler Agent, JSearch job collection, and the Gemini Market Research Agent. The modules are library interfaces under `app`; FastAPI routes, authentication, persistence, readiness scoring, orchestration, and LangGraph integration belong to the other members. No separate HTTP server is required for Member 2 modules.

Resume extraction is synchronous. Profiler, JSearch collection, and market research calls use asynchronous interfaces. API credentials are read only when their configured providers are instantiated or used; imports do not make provider requests.

## B. Actual Member 2 paths

```text
member2/
  app/agents/errors.py
  app/agents/gemini_provider.py
  app/agents/market_agent.py
  app/agents/profiler_agent.py
  app/market/errors.py
  app/market/job_cache.py
  app/market/job_filter.py
  app/market/job_provider.py
  app/market/jsearch_provider.py
  app/market/market_analyzer.py
  app/resume/extractor.py
  app/resume/preprocessor.py
  app/resume/validator.py
  app/schemas/job_posting.py
  app/schemas/market_research.py
  app/schemas/student_profile.py
  scripts/demo_job_market.py
  scripts/demo_market_research.py
  scripts/demo_profiler.py
  tests/fixtures/synthetic_jsearch_response.json
  tests/fixtures/synthetic_market_extractions.json
  tests/fixtures/synthetic_market_research.json
  tests/fixtures/synthetic_resume.txt
  tests/fixtures/synthetic_student_profile.json
  tests/test_member2_integration.py
  requirements-member2.txt
```

No shared files named `PROJECT_CONTEXT.md`, `ARCHITECTURE.md`, `DATA_CONTRACTS.md`, `DEVELOPMENT_STATUS.md`, or `GIT_GUIDELINES.md` were present at the repository root during this audit. Their absence is not a decision to replace them; team owners should provide the approved documents.

## C. Installation and local setup

The existing resume module guide records Python 3.14 for that module, but no current full-environment verification was supplied for this handoff. Installed versions of `google-genai`, `pydantic`, `python-dotenv`, and `httpx` were not supplied. The dependency manifest therefore records the existing extraction/test pins and unpinned `httpx`; add exact provider versions only after the developer supplies them. No packages were installed for this handoff.

From PowerShell:

```powershell
$Member2Path = 'E:\Projects\Placement-Copilot\member2' # update if this checkout is elsewhere
Set-Location $Member2Path
py -m venv .venv
Copy-Item .env.member2.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements-member2.txt
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip show google-genai pydantic python-dotenv httpx
```

Keep `.env` private; `.gitignore` excludes it and other `.env.*` files while allowing `*.example`. Configure the private copy locally. `requirements-member2.txt` remains separate from Member 1's shared backend dependency configuration. Python/package compatibility must be confirmed against the team's selected Python version and the actual installed package versions.

## D. API configuration

`member2/.env.member2.example` contains blank API-key placeholders. Its development model is `gemini-3.1-flash-lite`; the provider requires a nonempty `GEMINI_MODEL` and `GEMINI_API_KEY` when a Gemini provider is created. No credential belongs in frontend code or a client bundle.

JSearch uses the OpenWeb Ninja direct API. Set `JOB_MARKET_PROVIDER=jsearch`, `JSEARCH_API_KEY`, country `in`, language `en`, and a bounded page limit. Each successful search page may consume provider quota; the demo defaults to one page. Verify account quota, India coverage, and usage rights with the provider before live use.

Current development analysis limits in the example are batch size 1, maximum postings 4, and minimum sample size 10. The validator accepts batch sizes 1–10 and at most `min(30, batch_size * 6)` postings, so this configuration is valid and intentionally small. These values are local development recommendations, not approved production limits. `MARKET_ANALYSIS_ALLOW_LIVE_LLM=false` keeps live/cached job-description transfer to Gemini disabled. Do not enable it until provider and original-source processing rights are approved.

## E. Member 1 integration

Actual public entry points:

```python
def extract_resume(file_bytes: bytes, filename: str) -> str: ...
async def profile_resume(resume_text: str) -> StudentProfile: ...
async def collect_jobs(
    target_role: str,
    location: str | None = None,
    *, provider: JobProvider | None = None,
    cache: JobCache | None = None,
    clock: Callable[[], datetime] = ...,
) -> JobCollectionResult: ...
async def research_market(target_role: str, location: str | None) -> MarketResearchResult: ...
```

`profile_resume` configures the default Gemini provider; tests and internal callers can inject a provider through `ProfilerAgent(provider).profile(text)`. `collect_jobs` supports provider/cache/clock injection. `research_market` reads bounded analysis configuration and uses the live-data permission gate. `MarketResearchAgent` and `analyze_collection` provide internal injected-provider/collection interfaces.

Illustrative integration flow only:

```python
import asyncio
from app.resume.extractor import extract_resume
from app.agents.profiler_agent import profile_resume
from app.agents.market_agent import research_market

resume_text = await asyncio.to_thread(extract_resume, file_bytes, filename)
profile = await profile_resume(resume_text)
# Live market analysis remains blocked unless approved data-processing rights
# have been reviewed and the explicit live-analysis setting is enabled.
market = await research_market(target_role, location)
```

Member 1 must authenticate and authorize each request, own user-specific persistence, and translate typed exceptions to safe API responses. Do not send provider exception text or secrets to frontend users. Resume extraction can be offloaded from an async event loop as shown. Do not persist real resumes or live descriptions without approved retention rules. Existing synthetic fixtures support integration without external API calls. No FastAPI routes are implemented here.

## F. Member 3 integration

Actual model imports and fixture loading:

```python
import json
from pathlib import Path
from app.schemas.student_profile import StudentProfile
from app.schemas.market_research import MarketResearchResult

fixtures = Path("tests/fixtures")
profile = StudentProfile.model_validate_json(
    (fixtures / "synthetic_student_profile.json").read_text(encoding="utf-8"), strict=True
)
market = MarketResearchResult.model_validate_json(
    (fixtures / "synthetic_market_research.json").read_text(encoding="utf-8"), strict=True
)
```

`StudentProfile` carries raw skill names and `origin` values `explicit` or `inferred`; inferred skills require resume evidence. The profile and resume fixtures use fictional Example Student data. `MarketResearchResult` contains raw `MarketSkill` names, integer posting counts, frequencies from 0 to 1, evidence posting IDs, postings, warnings, and `live`/`cached`/`synthetic` provenance. Its four postings and the JSearch-shaped fixture records are synthetic fictional examples, not live advertisements. A small sample warning is not a population estimate. Zero postings produce an empty skill list and a no-results warning.

**Scoring integration decision:** `MarketSkill` does not expose required/preferred status. The current analyzer reports combined observed frequency across verified relevant skill mentions, including required, preferred, and unspecified skills. Member 3 must not interpret this as required-only demand. The team must approve either a scoring method using combined observed demand or a coordinated shared schema extension for required-only statistics. Do not independently change the shared schema or implement scoring in Member 2.

Required/preferred/unspecified classifications remain internal. Uncertain classifications for otherwise verified skills may be downgraded to unspecified with a warning; this does not remove the skill from combined frequency. Raw aliases and semantic equivalents remain separate. If Member 3 merges aliases, union their evidence posting IDs first, then recalculate counts/frequencies so a posting is not counted twice. Member 3 owns canonicalization, semantic matching, gap analysis, readiness scoring, roadmap generation, and LangGraph orchestration.

These Pydantic implementations are provisional v0.1. `SkillEvidence`, `Education`, `StudentProfile`, `JobPosting`, `MarketSkill`, and `MarketResearchResult` preserve the currently implemented field names and reject unexpected fields; team approval is still required.

## G. Error handling

Actual exception families:

- Resume: `UnsupportedFileTypeError`, `EmptyResumeError`, `InvalidResumeError`, `NoExtractableTextError`, `ResumeTooLargeError`, `FileTypeMismatchError`, and `UnsafeDocumentError` (`app.resume.extractor` / `app.resume.validator`).
- Profiler: `ProfilerConfigurationError`, `ProfilerProviderError`, `ProfilerRateLimitError`, `ProfilerTimeoutError`, and `InvalidProfileResponseError` (`app.agents.errors`). Provider errors carry safe diagnostic metadata; raw provider bodies are not intended for API responses.
- Market collection: `MarketConfigurationError`, `MarketAuthenticationError`, `MarketRateLimitError`, `MarketTimeoutError`, `MarketProviderError`, `InvalidMarketResponseError`, and `InvalidMarketQueryError` (`app.market.errors`).
- Market analysis: `InvalidMarketAnalysisInputError`, `LiveMarketAnalysisNotAllowedError`, `MarketAnalysisConfigurationError`, `MarketAnalysisTimeoutError`, `InvalidMarketAnalysisResponseError`, `UnsupportedMarketEvidenceError`, and `MarketAnalysisBatchError` (`app.market.errors`). Evidence failures abort the batch; the agent does not return partial market reports.

Suggested status mapping for Member 1 review, not a new API contract:

| Failure | Possible HTTP status |
| --- | ---: |
| Invalid/unsupported/oversized upload | 400 or 413 |
| Missing server-side provider configuration | 500 |
| Provider authentication/permission failure | 502 or 503 |
| Provider rate limit | 429 or 503 |
| Provider timeout | 504 |
| Invalid structured model response or unsupported evidence | 502 |
| Live-data processing disabled | 403 or 409 |

Do not expose stack traces, credentials, authorization headers, raw response bodies, or complete resume/job text to clients.

## H. Tests and demonstrations

Run from `member2` after runtime setup:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.demo_profiler
.\.venv\Scripts\python.exe -m scripts.demo_profiler --live
.\.venv\Scripts\python.exe -m scripts.demo_job_market
.\.venv\Scripts\python.exe -m scripts.demo_job_market --live --role "Data Analyst" --location "Bengaluru" --max-pages 1
.\.venv\Scripts\python.exe -m scripts.demo_market_research
.\.venv\Scripts\python.exe -m scripts.demo_market_research --gemini-synthetic
```

The test suite is designed to use fixtures and injected providers, without Gemini/JSearch network calls. Profiler `--live` uses a bundled synthetic resume and consumes Gemini quota. Job-market `--live` makes a JSearch call and consumes provider quota (page count is bounded). Market research default is offline synthetic processing. `--gemini-synthetic` sends fictional descriptions to Gemini and consumes Gemini quota. Full live market analysis is conditional and is separate:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_market_research --live --role "Data Analyst" --location "Bengaluru" --max-pages 1
```

That path requires JSearch quota and explicit authorization for sending live descriptions to Gemini. It must stay disabled until applicable data-processing rights are confirmed.

## I. Known limitations

- Aggregated postings may be stale, duplicated, incomplete, or unrepresentative of the whole job market; posting freshness is not independently verified.
- Entry-level relevance and location filtering use imperfect deterministic heuristics.
- Gemini extraction and classification can fail or misinterpret context. Uncertain skill classifications may be downgraded with a warning.
- The installed Google Gen AI SDK's market structured-output behavior needs final manual verification; no successful Gemini-synthetic market result has been supplied after the latest evidence-classification correction.
- Required/preferred classification is not available in shared `MarketSkill`; combined frequency is not required-only demand.
- Raw skill aliases remain unmerged pending Member 3's coordinated normalization.
- Scanned image-only PDFs have no OCR support.
- Resume parser safeguards reduce common archive risks but are not comprehensive malware protection or parser isolation.
- Job cache is process-local and nonpersistent.
- Provider account rights, source-data retention, redistribution, and third-party processing rights require confirmation.
- Shared contracts and scoring compatibility remain pending team approval.
- Nonempty key settings were found in historical versions of the original tracked `backend/.env.member2.example`; the package includes only the sanitized current example with blank placeholders. Treat historical keys as exposed and revoke/replace them with each provider. Rotation has not been confirmed. Coordinate with Member 1 on an approved history-cleanup procedure and affected clones/remotes before sharing; no history was rewritten here.
- Python version and exact installed versions of `google-genai`, `pydantic`, `python-dotenv`, and `httpx` were not supplied; confirm compatibility and pin actual versions before team setup.

## J. Development status

Local Member 2 implementation commits reported for this handoff:

- `b661c74` — resume PDF/DOCX text extraction
- `a2d5ad8` — document validation and text preprocessing
- `c65f85d` — Gemini resume profiling
- `7f791bb` — JSearch collection, filtering, and caching
- `69063f5` — evidence-based Gemini market research

Runtime evidence supplied by the developer: Profiler generated a validated profile from a synthetic resume; JSearch returned three usable Bengaluru Data Analyst postings; offline market analysis calculated frequencies over four synthetic postings. The last supplied complete regression result was 202 passed, 1 failed, with one expected duplicate ZIP entry warning. The remaining failure was isolated to fixture reuse in the qualification/experience test and corrected by restoring a fresh fixture before the second negative case. The corrected suite result has not been supplied. The Gemini-synthetic market demonstration has not been confirmed successful. The new handoff integration tests have not been executed. Do not represent these outstanding checks as passed.
