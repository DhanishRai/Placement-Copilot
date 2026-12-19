# AI Placement & Career Co-Pilot
Version: 0.1 draft | 2026-12-16 | Review with all three members before adopting.

## Objective
A multi-agent system for personalized career readiness for engineering students and fresh graduates. Analyze PDF/DOCX resumes, collect evidence from relevant job postings, identify skill gaps and generate a personalized learning roadmap. A readiness score measures resume-based skill coverage, not verified proficiency or hiring probability.

## Current implementation status (verified 2026-12-19)
- The canonical application lives in `frontend/`, `backend/`, and `docs/`. The current branch contains the integrated project; contributor handoff material is preserved under `docs/contributions/` after consolidation.
- The React/Vite frontend includes the Clario-inspired landing page, signup/login, protected dashboard, resume upload and sample-analysis entry points, analysis results, market insights, skill gaps, learning roadmap, saved assessment history, and progress/quiz interfaces.
- FastAPI serves health, signup/login/current-user, authenticated analysis/demo, analysis history, saved learning-plan/progress, and weekly assessment endpoints. MongoDB is the persistence layer for accounts, saved analyses, learning progress, and assessment attempts.
- Resume extraction, profiling, job-market collection/research, skill matching, gap analysis, readiness coverage scoring, roadmap generation, and LangGraph orchestration are integrated in the canonical backend. The readiness score describes resume-based technical skill coverage against eligible analyzed job-market requirements; it is not a placement probability.
- Deterministic offline integration and the canonical automated suite pass. Live provider configuration remains operator-gated; live analysis reliability and a complete real-resume end-to-end result are not claimed as consistently verified. MongoDB-backed tests require a dedicated `TEST_MONGODB_URI` and were skipped in the current environment.
- Authentication uses Argon2id and short-lived HS256 bearer tokens held in frontend memory. A browser refresh requires login again. No chatbot API or UI was found in the current canonical source during this repository audit.

## Technology decisions
| Layer | Planned technology | Status |
|---|---|---|
| Frontend | React, existing routing and CSS setup | Reported; inspect package.json |
| Visual identity | Clario-inspired ivory/black, restrained electric blue/yellow; Epilogue and supplied pixel font | Agreed direction |
| API | Python FastAPI | Agreed ownership/direction; inspect repository |
| Database | MongoDB Atlas, synchronous PyMongo, Pydantic | Approved by Member 1 in Phase 6M; local MongoDB integration verified |
| Authentication | Argon2id with pwdlib, HS256 JWT bearer with PyJWT | Approved for Phase 6C; 15-minute default access tokens |
| Validation | Pydantic | Proposed shared contract implementation |
| Resume | pdfplumber, python-docx | Canonical extraction and validation tested |
| LLM | Gemini API | Proposed; confirm provider/model and credentials setup |
| Market | JSearch | Implemented collection module; live access, coverage and rights require verification |
| Matching | Exact matching baseline, Sentence Transformers and cosine similarity | Proposed |
| Orchestration | LangGraph | Repaired graph verified with injected offline providers on 0.6.11 |
| Testing | Pytest, existing frontend checks | Proposed; inspect tools |

Keep existing dependencies and routes until audited. Do not replace working technology without approval. No new feature such as interview simulation or placement prediction is implied by this plan.

## Development method
Each member works only within their ownership (ARCHITECTURE.md). Agree DATA_CONTRACTS.md before dependent implementation. Give coding assistants one phase at a time, tests, and a commit message. Use fixtures labelled as synthetic to develop independently. Update DEVELOPMENT_STATUS.md after each phase. Never automatically push or switch branches. Keep secrets and personal resumes out of Git and shared chat sources.

## Design reference
https://dribbble.com/shots/26686838-Clario-Creative-AI-CoPilot-Productivity-Landing-Page-Website
Palette: #FDFBEE, #101010, #0101FF, #E7EB1B. Keep application workspace simple and accessible. Preserve existing frontend behavior.
