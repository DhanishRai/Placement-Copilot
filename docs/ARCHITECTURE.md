# Architecture and module ownership
Version 0.1 draft | 2026-12-16

## Ownership (agreed)
| Member | Owns | Does not independently change |
|---|---|---|
| 1 | Frontend, FastAPI foundation, authentication, database, API routes, dashboard, integration | Other members' agent logic |
| 2 | PDF/DOCX extraction and preprocessing, Profiler Agent, job provider and Market Research Agent | Auth, database, skill matching/scoring, graph |
| 3 | Canonical skill normalization, semantic matching, Gap Analysis Agent, readiness score, Mentor Agent, LangGraph | Resume parsing, job provider, auth, database |

Member 2 extracts raw skill labels and evidence; Member 3 owns the canonical normalization/matching implementation. Agree shared schema changes together; Member 1 coordinates shared dependencies and API integration.

## Logical flow
React frontend -> FastAPI (authenticate, authorize, validate upload/target role) -> resume extraction -> Profiler Agent + Market Research Agent -> Gap Analysis Agent -> Mentor Agent -> validated career report -> FastAPI persistence/response -> dashboard.
Market collection may run independently of profiling if target role/location are already known. Member 3 owns graph state and execution ordering. Missing/failed upstream data must not become a fabricated successful result. Member 1 owns user-specific storage and access control. Agents do not need separate HTTP servers.

## Proposed folder structure (not a verified repository tree)
```text
Career-CoPilot/
  frontend/                         # M1; retain actual existing layout
    src/
  backend/
    app/
      main.py                       # M1
      auth/                         # M1
      database/                     # M1
      api/                          # M1
      resume/                       # M2
        extractor.py
        preprocessor.py
      market/                       # M2
        job_provider.py
        market_analyzer.py
      agents/
        profiler_agent.py           # M2
        market_agent.py             # M2
        gap_agent.py                # M3
        mentor_agent.py             # M3
      intelligence/                 # M3
        skill_matcher.py
        readiness_score.py
      workflow/                     # M3
        graph.py
        state.py
      schemas/                      # shared; M1 coordinates
    tests/
      fixtures/                     # synthetic, shared
    .env.example                    # placeholders only
    requirements.txt                # or existing dependency manager
  docs/
    PROJECT_CONTEXT.md
    ARCHITECTURE.md
    DATA_CONTRACTS.md
    DEVELOPMENT_STATUS.md
    GIT_GUIDELINES.md
  README.md
```
Do not move files merely to match this proposal. Audit the repository, record actual paths, and agree changes before implementation.

## Integration boundaries
M2 returns StudentProfile and MarketResearchResult; M3 consumes these and returns SkillGapReport, LearningRoadmap and CareerReport. M1 integrates through a Python workflow entry point, not duplicated agents. API routes must follow existing conventions; proposed endpoints are in DATA_CONTRACTS.md. Frontend consumes only validated API responses.

## Security and reliability
Validate actual uploads and enforce agreed size limits; never execute document content. Treat resumes and job descriptions as untrusted input, not instructions to the LLM. Use server-side authorization for each report, password hashing and secure sessions; never log passwords/tokens/resume text. Apply provider timeouts, bounded retries and caching. Record market source, retrieval date and sample size. Agree retention and deletion policy before storing real resumes. Never expose API keys to frontend.
