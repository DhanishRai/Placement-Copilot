# Member 2 Handoff Package

This folder packages Member 2's resume processing, Gemini Profiler Agent, JSearch collection, and Gemini Market Research Agent for review and integration. It preserves the internal `app/` Python package structure. Schemas are provisional v0.1 pending team approval.

## Installation

Use a compatible Python environment; the prior resume module guide records Python 3.14, but the complete environment still needs developer verification. From PowerShell:

```powershell
Set-Location E:\Projects\Placement-Copilot\member2
py -m venv .venv
Copy-Item .env.member2.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements-member2.txt
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip show google-genai pydantic python-dotenv httpx
```

The manifest keeps existing PDF/DOCX and testing dependencies. Exact installed versions of `google-genai`, Pydantic, `python-dotenv`, and `httpx` were not supplied; do not infer or claim pinned provider versions. The manifest does not yet pin all four direct dependencies, so `pip install -r requirements-member2.txt` alone may not install everything until the developer supplies and records the approved versions. Configure the private `.env` locally. The included example has blank API key placeholders and keeps `MARKET_ANALYSIS_ALLOW_LIVE_LLM=false`.

## Tests

Run from `member2/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use synthetic fixtures and injected providers; no Gemini or JSearch request is required for the suite.

## Demonstrations

```powershell
# Offline synthetic Profiler fixture
.\.venv\Scripts\python.exe -m scripts.demo_profiler

# Gemini request using only the bundled synthetic resume; consumes Gemini quota
.\.venv\Scripts\python.exe -m scripts.demo_profiler --live

# Offline synthetic JSearch-shaped records
.\.venv\Scripts\python.exe -m scripts.demo_job_market

# One-page live JSearch request; consumes provider quota
.\.venv\Scripts\python.exe -m scripts.demo_job_market --live --role "Data Analyst" --location "Bengaluru" --max-pages 1

# Offline synthetic Market Research Agent
.\.venv\Scripts\python.exe -m scripts.demo_market_research

# Gemini request on synthetic descriptions; consumes Gemini quota
.\.venv\Scripts\python.exe -m scripts.demo_market_research --gemini-synthetic
```

Full live market research is conditional and requires reviewed data-processing rights plus `MARKET_ANALYSIS_ALLOW_LIVE_LLM=true`; it sends provider descriptions to Gemini and consumes both JSearch and Gemini quota. Do not enable it by default.

## Integration into the original backend

The package exports the existing `app.*` imports, so it can be integrated by copying selected `member2/app/` modules into the original `backend/app/` package or by adding `member2/` to the application import path during team integration. Do not run a second server. Member 1 owns authentication, API routes, authorization, and user-specific persistence. Member 3 owns canonical skill normalization, semantic matching, gap analysis, readiness scoring, roadmap generation, and LangGraph orchestration.

Public entry points are synchronous `extract_resume(file_bytes, filename) -> str`; asynchronous `profile_resume(resume_text) -> StudentProfile`; asynchronous `collect_jobs(target_role, location=None, *, provider=None, cache=None, clock=...) -> JobCollectionResult`; and asynchronous `research_market(target_role, location) -> MarketResearchResult`. Live/cached job-description transfer to Gemini is blocked by default.

Read [MEMBER2_HANDOFF.md](MEMBER2_HANDOFF.md) for schemas, safe error handling, integration examples, scoring contract conflicts, fixture details, and outstanding verification. The combined market demand frequency is not required-only demand; team agreement is needed before readiness scoring.
