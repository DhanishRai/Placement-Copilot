# AI Placement & Career Co-Pilot
Version: 0.1 draft | 2026-12-16 | Review with all three members before adopting.

## Objective
A multi-agent system for personalized career readiness for engineering students and fresh graduates. Analyze PDF/DOCX resumes, collect evidence from relevant job postings, identify skill gaps and generate a personalized learning roadmap. A readiness score measures resume-based skill coverage, not verified proficiency or hiring probability.

## Current status (reported by Member 1)
- Clario-inspired landing page and login/signup UI completed (redesign phases 1–4).
- The FastAPI foundation is available. Backend signup, login and current-user APIs use the approved Phase 6C bearer contract. The existing React integration has passed browser authentication checks against local MongoDB. Atlas deployment verification is pending.
- The protected dashboard shell, authenticated analysis API, MongoDB report persistence, and structured learning journey are implemented. Agent module ownership remains as described in ARCHITECTURE.md.
- Phase 6I-C2 consolidated the independently tested Member 2 and Member 3 Python modules into the root backend. Phase 6I-C3 added validated adapters and the technical-only scoring boundary (local commit `92155b8`). Phase 6I-C4 completed offline PDF/DOCX-to-CareerReport verification using the actual canonical agents and deterministic provider substitutes. Live Gemini/JSearch connectivity and a production analysis API remain unverified/not implemented.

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
