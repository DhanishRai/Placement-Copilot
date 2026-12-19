# Member 2 Profiler Agent (Phase 4)

This provisional module extracts evidence-grounded structured information from resume text using the existing Gemini model service. It uses an existing pretrained LLM for inference; it does not train or fine-tune Gemini. The schema and async integration interface remain drafts pending team approval.

## Modules and public interfaces

- `app.schemas.student_profile`: provisional strict Pydantic v2 `SkillEvidence`, `Education`, and `StudentProfile` v0.1.
- `app.agents.profiler_agent`: `async def profile_resume(resume_text: str) -> StudentProfile`, `ProfilerAgent(provider).profile(text)`, and `validate_profile_response(response_text, resume_text)`.
- `app.agents.gemini_provider`: Gemini SDK adapter and environment loading.
- `app.agents.errors`: local typed provider and response errors.

The agent consumes text returned by the resume extraction pipeline. It does not extract files, use FastAPI, access a database, or orchestrate with LangGraph. Skills retain raw labels; canonical matching belongs to Member 3.

## Environment and dependencies

From `backend` PowerShell, configure the existing virtual environment after the developer has installed compatible package versions:

```powershell
Copy-Item .env.member2.example .env
notepad .env
```

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in the private `.env` or process environment. The example file intentionally has an empty key. The provider loads `backend/.env` relative to its source and does not override environment variables. It does not instantiate a client or require credentials at module import time.

Required additional direct dependencies are `google-genai`, Pydantic v2, and `python-dotenv`. Exact versions are pending developer-supplied installed package details; `requirements-member2.txt` is not changed with guessed versions. The developer can install approved versions after recording them.

## Schema and evidence

All schema fields are required; nullable unknowns use JSON `null`; empty lists mean no items were extracted. Extra fields are forbidden. The schema validates origin values, nonblank skill names/evidence, CGPA finite/non-negative values and known scale consistency, and version `0.1`. Expected future graduation years are allowed; no completion is inferred.

An explicitly named skill must appear in the resume using punctuation-aware matching (so `C++`/`C#` do not match `C`). Inferred skills require non-empty evidence excerpted from the resume. Evidence must be found after NFC and whitespace normalization. Duplicate identical labels are removed per skill list, preferring explicit entries. This is evidence checking, not semantic matching or canonicalization. The model instruction forbids invented facts, contact details, readiness scores and recommendations, and treats resume text as untrusted data separate from system instructions.

Example distinction: `Python` named in “Developed a dashboard using Python” is explicit; “Led a team of four developers” may support inferred `Leadership` with that exact excerpt.

## Failures and limits

Local errors include `ProfilerError`, `ProfilerConfigurationError`, `ProfilerProviderError`, `ProfilerTimeoutError`, `ProfilerRateLimitError`, and `InvalidProfileResponseError`. Failures raise typed errors; no empty or fabricated success profile is returned. Input is limited to 50,000 characters by default (`PROFILER_MAX_INPUT_CHARACTERS`), without truncation. This local character bound does not guarantee model context capacity.

Provider settings use a 30-second per-request timeout and at most three application attempts with bounded backoff for transient failures. No real API request has been performed. SDK retry behavior and total request-budget enforcement require manual verification; provider/SDK-specific error mapping may need adjustment against the installed SDK version. Prompt-injection mitigation is not a complete security guarantee. Pydantic and excerpt checks cannot fully verify semantic truth for all projects, education, or employment descriptions.

Resume text is sent to the configured external Gemini service when live profiling is invoked. Review privacy, consent, retention, and organizational data handling before production use. Never put real resume text or credentials in fixtures or logs.

## Synthetic fixtures and manual commands

`tests/fixtures/synthetic_resume.txt` and `synthetic_student_profile.json` contain fictional data. The JSON fixture is hand-authored and is not Gemini output.

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_student_profile.py tests/test_profiler_agent.py tests/test_gemini_provider.py -vv
.\.venv\Scripts\python.exe -m scripts.demo_profiler
.\.venv\Scripts\python.exe -m scripts.demo_profiler --live
```

The default demo validates and prints the offline fixture without credentials or network. `--live` explicitly sends only the bundled synthetic resume to Gemini. Tests and live calls have not been executed as part of this source-only phase.

## Integration

Member 1 must coordinate environment management, API error translation, privacy controls and the service boundary. Member 3 should consume the provisional `StudentProfile` only after the team approves the schema. The agent does not normalize skill aliases, perform semantic matching, or calculate readiness.
