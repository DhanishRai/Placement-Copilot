# Architecture and module ownership
Version 0.1 draft | 2026-12-16

## Original contributions and ownership
| Member | Owns | Does not independently change |
|---|---|---|
| 1 | Frontend, FastAPI foundation, authentication, database, API routes, dashboard, integration | Other members' agent logic |
| 2 | PDF/DOCX extraction and preprocessing, Profiler Agent, job provider and Market Research Agent | Auth, database, skill matching/scoring, graph |
| 3 | Canonical skill normalization, semantic matching, Gap Analysis Agent, readiness score, Mentor Agent, LangGraph | Resume parsing, job provider, auth, database |

Member 2 extracts raw skill labels and evidence. Member 3 authored the normalization, matching, scoring, mentoring and graph modules. As of Phase 6I-C1-R, Member 3 is no longer actively developing the project. Member 1 maintains these modules and coordinates their integration. Agree shared schema changes together; Member 1 coordinates shared dependencies and API integration.

## Logical flow
React frontend -> FastAPI (authenticate, authorize, validate upload/target role) -> resume extraction -> Profiler Agent + Market Research Agent -> Gap Analysis Agent -> Mentor Agent -> validated career report -> FastAPI persistence/response -> dashboard.
Market collection may run independently of profiling if target role/location are already known. In Member 3's LangGraph implementation, successful extraction starts profiling and market research concurrently. Gap Analysis waits for both outputs. Missing/failed upstream data must not become a fabricated successful result. Member 1 owns user-specific storage and access control. Agents do not need separate HTTP servers.

## Verified repository structure (2026-12-19)

The canonical runtime and test trees are:

```text
backend/
  app/{agents,api,auth,database,intelligence,learning,market,resume,schemas,workflow}/
  migrations/                 # retained historical PostgreSQL/Alembic artifacts
  scripts/                    # diagnostics and offline contributor demos
  tests/{member2,member3}/     # canonical integrated test suites and synthetic fixtures
frontend/
  public/                     # current fonts, illustrations, mascots and doodles
  scripts/                    # asset generation/preparation tools
  src/{animations,auth,components,pages,services,styles}/
docs/                         # shared references and contribution/archive documents
```

The root frontend and backend are authoritative. Contributor snapshots were compared module by module; their handoff documents, offline demos, and divergent assets are preserved under `docs/contributions/`. Older copies of already-integrated runtime modules and tests have been removed from the active source tree while Git history retains their original commits. Local virtual environments and `node_modules` are ignored and preserved.

## Canonical backend after Phase 6I-C2

The root frontend and FastAPI application serve the product. Agent code runs as importable Python modules. Contributor handoff documentation and preserved historical assets remain under `docs/contributions/`; executable modules run from the canonical root packages.

| Canonical path under backend | Responsibility |
|---|---|
| app/main.py, app/api/, app/auth/, app/database/ | Member 1 API, authentication schemas, JWT and MongoDB |
| app/resume/ | Member 2 extraction, validation and preprocessing |
| app/agents/{profiler_agent,gemini_provider,market_agent,errors}.py | Member 2 async agents, Gemini and typed errors |
| app/market/ | JSearch, collection, filtering, process-local cache, evidence validation and aggregation |
| app/schemas/ | Member 2 provisional Pydantic models for student profiles, postings and market results |
| app/intelligence/ | Member 3 skill aliases, matching and readiness scoring |
| app/agents/{gap_agent,mentor_agent}.py | Member 3 gap report and roadmap dataclasses and algorithms |
| app/workflow/ | Member 3 graph, state, report and exceptions. Member 1 maintains the repaired parallel join. |
| tests/, tests/member2/, tests/member3/ | Canonical foundation and integrated contributor suites with synthetic fixtures |

## Phase 6I-C3 integration boundary

backend/app/workflow/adapters.py validates Member 2 profile and market outputs, maps safe typed errors and preserves the original models for report assembly. The async entry point extracts/preprocesses once in a worker thread, gathers profiling and market research concurrently on the active event loop, adapts the validated results to the graph's injected synchronous dependency interfaces, then calls the shared graph off-loop. The graph invokes each injected result adapter once and performs its existing synchronized join. It does not repeat extraction or provider calls. The graph's existing branch join remains the synchronization point for Gap Analysis. Resume extraction is offloaded once; its parser already performs preprocessing. The adapter supplies technical skills and category-tagged evidence only.

MarketSkill category is technical, soft, mixed or unknown. New aggregation is schema 0.2; 0.1 is accepted and missing category means unknown. Only technical skills are scored. Ten analyzed postings is the minimum integration scoring policy.

## Phase 6I-C4 offline end-to-end verification

`run_career_workflow_async` is exercised with in-memory synthetic PDF and DOCX files. Its existing extraction path calls the canonical `extract_resume` and preprocessing once in a worker thread. It then awaits wrappers around the actual `ProfilerAgent` and `MarketResearchAgent` concurrently before invoking the shared LangGraph with their validated outputs. The profiler runs its normal JSON schema and evidence validation. Market Research runs the normal `collect_jobs` path, `JSearchProvider` response parsing, deduplication, relevance filtering, `MarketResearchAgent` structured-response parsing/evidence validation and category-preserving aggregation. Member 3's real gap, scoring and deterministic mentor implementations execute in the graph; optional semantic embeddings and Mentor LLM personalization are disabled in this offline verification.

Only the external provider boundaries are substituted: Gemini-compatible interfaces return deterministic structured JSON, and JSearch uses `httpx.MockTransport` with synthetic response records. The test disables local dotenv loading and uses no credentials, live services, model downloads or external network. Fixture provenance is marked `synthetic` throughout. This verifies the integration composition and does not establish live provider connectivity or add a FastAPI analysis endpoint or report persistence.

## Authentication persistence (Phase 6M)

React calls FastAPI on port 8001. Only the backend reads `MONGODB_URI` and `MONGODB_DB_NAME`. In `backend/app/database/session.py` the FastAPI lifespan opens one pooled synchronous PyMongo client per process, pings the server and creates the unique email index before making the repository available. Startup and shutdown database work runs in a thread pool. Authentication endpoints are synchronous FastAPI handlers. The public health endpoint reports process liveness.

`backend/app/database/models.py` validates user documents. `users.py` in the same directory owns inserts, lookups and updates. The `users` collection stores a standard BSON UUID in `_id`, full_name, lowercase normalized email, an Argon2id password_hash, is_active, and UTC created_at and updated_at dates. The native unique _id index and unique ascending `uq_users_email` index enforce identity. API consumers receive UUID strings, and the bearer subject remains the user's UUID. Existing agent contracts and data ownership continue to apply.

## Integration boundaries
M2 returns strict Pydantic StudentProfile and MarketResearchResult objects. M3 currently consumes different dictionary shapes through injected dependencies and produces dataclass reports. Explicit field, error and sync/async adapters require separate approval. M1 integrates through a Python workflow entry point, not duplicated agents. API routes must follow existing conventions; proposed endpoints are in DATA_CONTRACTS.md. Frontend consumes only validated API responses.

## Security and reliability
Validate actual uploads and enforce agreed size limits; never execute document content. Treat resumes and job descriptions as untrusted input, not instructions to the LLM. Use server-side authorization for each report, password hashing and secure sessions; never log passwords/tokens/resume text. Apply provider timeouts, bounded retries and caching. Record market source, retrieval date and sample size. Agree retention and deletion policy before storing real resumes. Never expose API keys to frontend.
## Phase 7A analysis API

The existing FastAPI application mounts authenticated `POST /api/analysis` and `POST /api/analysis/demo`. The live route validates multipart PDF/DOCX input and external-processing consent before calling `run_career_workflow_async`, then uses the validated report serializer. Live market analysis stays operator-gated. Demo is disabled by default (`CAREER_DEMO_ENABLED=true`) and injects fictional inputs into the canonical workflow without provider calls. Reports are not persisted.

## Persistent analysis and learning progress

The existing FastAPI lifespan will expose repositories backed by the same pooled PyMongo database used by authentication. `career_analyses` stores immutable successful live reports per authenticated user; `learning_progress` stores task completion keyed by owner, analysis UUID, roadmap version and server-derived task key. The raw resume is discarded after workflow processing; only its filename may be stored. Synthetic demo reports remain session-only. Authenticated history/latest/detail/progress operations always scope MongoDB filters to `current_user.id`; frontend-supplied owner identifiers are not trusted. Live API response shape remains the existing envelope, and persistence must succeed before returning success.

## Structured learning journey

`backend/app/learning/plan.py` creates a validated additive plan from the saved Mentor roadmap and serialized gap/profile data. It makes no provider call. The plan lives beside the report in `career_analyses.learning_plan`; legacy rows are backfilled once with a conditional update. Mentor week and prerequisite ordering are preserved. Each module has concept guidance, an exercise, weekly-budget allocation, and a clearly labelled YouTube search link; the system does not invent specific video metadata. Assessments are generated and persisted with the plan. Read routes strip answer keys and explanations; FastAPI validates complete submissions, calculates results and records immutable attempts.

`learning_progress` stores explicit concept/exercise/module/week completion states under `(user_id, analysis_id, plan_version, task_key)`. Module and week states are derived and persisted from child tasks. `learning_journeys` stores last accessed module and atomic per-week attempt sequence. `learning_assessment_attempts` stores submitted answers and review results. Every query is scoped to the authenticated user and analysis. React retrieves report, plan and progress after sign-in. The approved in-memory token means refresh requires login; saved learning state loads after login.

## Current application surface

The frontend routes are `/`, `/foundation`, `/login`, `/signup`, `/dashboard` and authenticated dashboard subroutes defined by `frontend/src/components/dashboard/workspacePages.js`. The backend exposes health, authentication, analysis, history, learning-plan/progress and weekly assessment endpoints. MongoDB is initialized once in the FastAPI lifespan; the database test suite requires a dedicated isolated test URI. See `docs/DATA_CONTRACTS.md` for request and persistence contracts.
