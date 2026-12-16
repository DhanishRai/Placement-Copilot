# AI Placement & Career Co-Pilot
Version: 0.1 draft | 2026-12-16 | Review with all three members before adopting.

## Objective
A multi-agent system for personalized career readiness for engineering students and fresh graduates. Analyze PDF/DOCX resumes, collect evidence from relevant job postings, identify skill gaps and generate a personalized learning roadmap. A readiness score measures resume-based skill coverage, not verified proficiency or hiring probability.

## Current status (reported by Member 1)
- Clario-inspired landing page and login/signup UI completed (redesign phases 1–4).
- Authentication is not working; cause and backend availability must be audited.
- Dashboard has not been built. Do not assume protected routes or functional APIs exist.
- Member 2 and Member 3 implementation status is not yet verified.

## Technology decisions
| Layer | Planned technology | Status |
|---|---|---|
| Frontend | React, existing routing and CSS setup | Reported; inspect package.json |
| Visual identity | Clario-inspired ivory/black, restrained electric blue/yellow; Epilogue and supplied pixel font | Agreed direction |
| API | Python FastAPI | Agreed ownership/direction; inspect repository |
| Database | PostgreSQL, SQLAlchemy | Proposed, approval required |
| Authentication | Secure password hashing, JWT or server-side session | Proposed; agree session strategy before coding |
| Validation | Pydantic | Proposed shared contract implementation |
| Resume | pdfplumber, python-docx | Proposed |
| LLM | Gemini API | Proposed; confirm provider/model and credentials setup |
| Market | Adzuna or another legitimate accessible provider | Proposed; verify coverage, terms, quota |
| Matching | Exact matching baseline, Sentence Transformers and cosine similarity | Proposed |
| Orchestration | LangGraph | Agreed responsibility; implementation not verified |
| Testing | Pytest, existing frontend checks | Proposed; inspect tools |

Keep existing dependencies and routes until audited. Do not replace working technology without approval. No new feature such as interview simulation or placement prediction is implied by this plan.

## Development method
Each member works only within their ownership (ARCHITECTURE.md). Agree DATA_CONTRACTS.md before dependent implementation. Give coding assistants one phase at a time, tests, and a commit message. Use fixtures labelled as synthetic to develop independently. Update DEVELOPMENT_STATUS.md after each phase. Never automatically push or switch branches. Keep secrets and personal resumes out of Git and shared chat sources.

## Design reference
https://dribbble.com/shots/26686838-Clario-Creative-AI-CoPilot-Productivity-Landing-Page-Website
Palette: #FDFBEE, #101010, #0101FF, #E7EB1B. Keep application workspace simple and accessible. Preserve existing frontend behavior.
