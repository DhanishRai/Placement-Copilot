# Shared data contracts
Version 0.1 | PROPOSED FOR TEAM APPROVAL, not yet implemented.

Use shared Pydantic models under the agreed schemas directory. Freeze field names and types before implementation. JSON examples/fixtures must be explicitly synthetic. Use snake_case, ISO 8601 UTC timestamps, and null for unknown optional values; empty arrays mean no items extracted, not proof of absence. Validate at every agent boundary. Reject unexpected fields in canonical schemas; version breaking changes. All scores are 0–100 unless specified.

## Common types (proposed)
Notation: `?` = nullable, `[]` = array. Fields are required unless a default is explicitly stated. Do not add personal contact information unless genuinely required.

```text
SkillEvidence { name: str, evidence: str?, origin: "explicit" | "inferred" }
Education { degree: str?, institution: str?, graduation_year: int?, cgpa: float?, cgpa_scale: float? }
StudentProfile {
  schema_version: str, education: Education[], technical_skills: SkillEvidence[],
  soft_skills: SkillEvidence[], projects: str[], certifications: str[],
  internships: str[], work_experience: str[], warnings: str[]
}
JobPosting {
  source_id: str, source: str, source_url: str?, title: str,
  company: str?, location: str?, posted_at: str?, description: str
}
MarketSkill {
  name: str, category: "technical" | "soft" | "mixed" | "unknown",
  posting_count: int, demand_frequency: float,
  evidence_posting_ids: str[]
}
MarketResearchResult {
  schema_version: str, target_role: str, location: str?, retrieved_at: str,
  data_mode: "live" | "cached" | "synthetic", postings: JobPosting[],
  sample_size: int, skills: MarketSkill[], warnings: str[]
}
SkillMatch {
  market_skill: str, student_skill: str?, status: "matched" | "partial" | "missing",
  method: "exact" | "semantic" | "none", similarity: float?,
  priority: "high" | "medium" | "low", rationale: str, evidence_posting_ids: str[]
}
SkillGapReport {
  schema_version: str, target_role: str, matches: SkillMatch[],
  readiness_score: float?, scoring_method: str, warnings: str[]
}
RoadmapWeek {
  week: int, objectives: str[], skills: str[], exercises: str[],
  milestones: str[], estimated_hours: float?
}
LearningRoadmap {
  schema_version: str, target_role: str, weeks: RoadmapWeek[], warnings: str[]
}
CareerReport {
  schema_version: str, profile: StudentProfile, market: MarketResearchResult,
  gap_report: SkillGapReport, roadmap: LearningRoadmap, generated_at: str
}
```

## Implemented integration contract (Phase 6I-C3)

MarketResearchResult schema versions 0.1 and 0.2 are accepted. Legacy MarketSkill entries without category deserialize as unknown. New aggregation emits 0.2 and derives technical/soft/mixed from validated PostingAnalysis categories without changing posting identity or denominator.

The initial integrated readiness score is "Resume-based technical skill coverage against eligible job-market requirements." Technical profile skills alone enter matching, with their evidence and explicit/inferred origins. Soft skills remain in the validated source profile. Technical market skills alone enter gap analysis. Soft, mixed and unknown skills remain in full market evidence and are excluded from technical scoring. Minimum sample size is 10 analyzed postings at the integration boundary. This is a project policy, not a statistical guarantee. Below the threshold, readiness_score is null. Sample size counts analyzed postings, not skill records. Empty results and provider failures remain distinct.

The canonical run_career_workflow_async boundary runs resume extraction in a worker thread, awaits profiler and market providers concurrently on the caller's event loop, then invokes the shared repaired LangGraph with validated dependency results in a worker thread. This is an integration adapter, not a production API response contract.

### Phase 6I-C4 offline pipeline verification

The canonical async entry point has an offline integration test from synthetic PDF and DOCX bytes through CareerReport serialization. Tests inject deterministic implementations at the existing Gemini provider protocols and JSearch HTTP transport while executing the actual resume extraction/preprocessing, ProfilerAgent validation, job response parsing/collection/filtering/deduplication, MarketResearchAgent parsing/evidence validation/aggregation, validated C3 adapters, graph join, gap analysis, readiness scoring and deterministic Mentor roadmap. All generated postings use synthetic identifiers and the reports retain `data_mode: synthetic`; no fixture represents live or cached postings.

The synthetic scoring cases calculate expected demand weights independently and verify full, partial, zero and alias-based coverage, explicit versus inferred credit, category exclusions, insufficient samples and zero eligible technical demand. These test outputs are not student assessments. This phase introduces no production API response schema, endpoint, persistence or live provider guarantee.

## Semantic constraints
- Market sample_size equals count of deduplicated, relevant analyzed postings. For each skill, demand_frequency = posting_count / sample_size (0–1); count each skill once per posting. Do not divide by zero; return empty skills and warning for zero samples. Evidence IDs must refer to actual postings in the result. Required vs preferred distinction may be added after agreement if supported by evidence.
- Similarity is the cosine similarity of embeddings (−1 to 1); null when not calculated. Do not treat similarity alone as verified skill equivalence. Member 3 owns alias map and thresholds; record and test them.
- Proposed scoring baseline: sum of demand weights of matched required skills divided by sum of demand weights of evaluated required skills, times 100. If denominator is zero or data is inadequate, score is null. Define partial-match contribution and eligibility of inferred skills explicitly before implementation; default proposal: no credit for either. Scoring method and warnings accompany the result. No placement probability claims.
- Roadmap initially targets eight weeks; use learning priorities, prerequisites and available study time. No fabricated resource URLs. Week numbers unique and sequential; milestones measurable.
- Never display synthetic data as a real student report. Failed agent execution should produce a typed error, not an apparently successful empty report.

## Example synthetic fixture (illustrative subset, not a complete CareerReport)
```json
{
  "schema_version": "0.1",
  "target_role": "Data Analyst",
  "location": "India",
  "retrieved_at": "2026-12-16T00:00:00Z",
  "data_mode": "synthetic",
  "postings": [{"source_id":"fixture-1","source":"synthetic fixture","source_url":null,"title":"Example Analyst","company":null,"location":"India","posted_at":null,"description":"Example skill: SQL"}],
  "sample_size": 1,
  "skills": [{"name":"SQL","posting_count":1,"demand_frequency":1.0,"evidence_posting_ids":["fixture-1"]}],
  "warnings": ["Synthetic test data; not a live posting"]
}
```

## Proposed Python integration signatures
```python
# M2 (agree async/sync conventions before implementation)
extract_resume(file_bytes: bytes, filename: str) -> str
profile_resume(resume_text: str) -> StudentProfile
research_market(target_role: str, location: str | None) -> MarketResearchResult
# M3
analyze_gaps(profile: StudentProfile, market: MarketResearchResult) -> SkillGapReport
build_roadmap(gaps: SkillGapReport, hours_per_week: float | None) -> LearningRoadmap
run_career_workflow(file_bytes: bytes, filename: str, target_role: str, location: str | None, hours_per_week: float | None) -> CareerReport
```
These are interface proposals, not executable code or existing functions. Decide error types, async behavior, and provider dependency injection together.

## Proposed API conventions (Member 1 owns)
Audit current routes before adopting. Preserve existing route paths; add only approved missing endpoints.
| Method | Candidate path | Purpose |
|---|---|---|
| POST | /api/auth/signup | Register user |
| POST | /api/auth/login | Authenticate |
| GET | /api/auth/me | Restore authenticated user |
| POST | /api/auth/logout | End session |
| POST | /api/analysis | Submit authorized multipart resume + role/location/time |
| GET | /api/analysis/{id} | Retrieve owned report or status |

Agree synchronous vs queued execution and response schemas before frontend integration. Suggested error shape: `{ "code": "VALIDATION_ERROR", "message": "Human-readable safe message", "request_id": "..." }`; align with FastAPI validation conventions. Use appropriate HTTP codes (401 unauthenticated, 403 unauthorized, 413 size, 415 type, 422 invalid input, 429 rate limit, 503 provider unavailable). Never include secrets or raw sensitive input in errors. No fake JWTs or dashboard bypass in production.

## Approval checklist
Members 1–3 confirm actual module paths, schema names/types, score formula, missing-data semantics, provider, auth/session strategy and API response shapes. Add version and tests after approval.
## Approved Phase 6C authentication contract (Member 1)

The approved backend uses JSON, Argon2id password hashes and HS256 bearer access tokens. Each public user contains exactly `id` (UUID string), `full_name` (string), `email` (normalized string) and `is_active` (boolean).

| Request | Success |
|---|---|
| POST /api/auth/signup with full_name, email, password | 201, public user. The client proceeds to login. |
| POST /api/auth/login with email, password | 200, access_token (string), token_type ("bearer"), expires_in (integer seconds). |
| GET /api/auth/me with Authorization: Bearer <token> | 200, public user after checking the current database account. |

Signup accepts a trimmed, nonblank name up to 200 characters, a valid email normalized using the user model convention and an 8–128 character password. Passwords retain whitespace and are never truncated. Confirmation stays in the React form. Submit only the documented fields. HTTP errors have a safe `detail` string: 422 invalid request, 409 duplicate signup, 401 invalid credentials, 429 login limit, 503 unavailable database or auth configuration, 500 unexpected failure.

JWTs include the user UUID as sub, iat and exp. The backend requires a private base64url-encoded random key of at least 32 decoded bytes; token validity defaults to 15 minutes (configurable from 1 to 60). Phase 6D should send the token in the Authorization header, retain it in memory and clear it on logout or 401. Refreshing the page or reaching expiry requires another login. Client logout does not revoke another copy of an issued token; /me checks account existence and active status on every request. Persistent remember-me and refresh tokens are outside this contract. The earlier logout API entry remains a proposal only.

Login accepts ten submissions per network peer per fixed minute per process, including successful attempts. The limiter tracks up to 4096 peers and rejects excess attempts with Retry-After. Restarting a worker clears its counters; multiple workers have independent limits. Configure trusted proxy handling for the deployment before relying on client IPs.
## Phase 7A HTTP response

`POST /api/analysis` accepts multipart fields `resume` (PDF/DOCX, maximum 10 MiB), `target_role`, optional `location`, optional `study_hours_per_week`, and required `consent_external_processing=true`. Bearer authentication is required. `POST /api/analysis/demo` accepts no upload, requires Bearer authentication, and is available only when `CAREER_DEMO_ENABLED=true`.

Successful responses have `{ "execution_mode": "live" | "synthetic_demo", "data_mode": "live" | "cached" | "synthetic", "report": <serialized CareerReport> }`. The report preserves the canonical profile, market sample and evidence, technical matching, nullable readiness score, roadmap, warnings and timestamps. Demo responses have synthetic provenance, fictional profile warnings and a null score because the sample has two postings. Errors contain safe FastAPI `detail` values or `{code,message}`.

## Persistent analyses and roadmap progress (implemented)

Before implementation, the following additive model and API shape was documented against the existing `users` MongoDB UUID identity and serialized CareerReport. Each live successful analysis creates an immutable `career_analyses` document: `_id` UUID, `user_id` UUID from the verified bearer principal, `report` validated serialized CareerReport, `target_role`, nullable `target_location`, `resume_filename` only, `created_at` UTC, `market_data_mode`, nullable market `retrieved_at`, and `report_schema_version`. Raw files, extracted resume text, credentials and tokens are not persisted. Synthetic demonstration reports are never written to this collection.

The per-analysis `learning_progress` collection uses unique `(user_id, analysis_id, roadmap_version, task_key)` records. Task keys are derived server-side from a roadmap week index and task type/index; every roadmap task is stored with an explicit boolean `completed` value and `updated_at`, including unchecked tasks. The analysis record supplies the authoritative roadmap version and owner. Progress is never copied between analysis records.

Additive authenticated operations: `GET /api/analysis/history` returns the caller's summaries newest first; `GET /api/analysis/history/{analysis_id}` returns one owned report with its progress; `GET /api/analysis/latest` returns latest owned analysis or an explicit empty response; `PUT /api/analysis/{analysis_id}/progress` accepts a validated roadmap version and task-completion list, replacing only the caller's progress for that analysis. A live `POST /api/analysis` keeps its existing response envelope and adds persistence before returning success; database write failure returns a safe 503 and does not claim saved success. IDs in routes are lookup selectors only; every database query also requires the current authenticated UUID. This is additive and does not alter the CareerReport schema or synthetic demo response.
## Approved partial market evidence policy

After a PostingAnalysisBatch passes strict Pydantic parsing and has exactly one analysis for each requested posting ID, each analysis is checked independently against its original job description. Entries with unsupported evidence are excluded from aggregation. The result's `postings`, `sample_size`, skill posting counts, demand frequencies and evidence IDs refer only to validated entries; warnings identify incomplete analysis and never imply that a rejected posting lacks a skill. Structural ID mismatches, malformed batches and an entirely invalid set still produce typed failure. Technical readiness remains null below ten validated postings. No rejected evidence contributes to scoring or roadmap gaps.

## Structured learning plan and assessment extension

Each saved live analysis has an additive `learning_plan` beside (not inside) the canonical CareerReport. It is generated once, deterministically, from the Mentor Agent's existing prerequisite-ordered roadmap, technical skill gaps, resume-listed technical skills, and weekly study allocation. It uses `learning-plan-v1`, with two modules per available Mentor week (within the allowed 2–4 range), concept guidance, exercises, estimated hours split from that week's allocation, and YouTube search URLs. These are topic searches, not claimed or verified video recommendations. Curated deterministic knowledge checks are used for supported common topics; other questions use the persisted objective, exercise and milestone. Each available week has ten four-option, single-answer questions stored with the plan. The answer key and explanation are never returned by plan or quiz reads.

Authenticated endpoints: `GET /api/analysis/history/{analysis_id}/learning-plan`, `PUT /api/analysis/history/{analysis_id}/learning-progress`, `GET /api/analysis/history/{analysis_id}/assessments/{week_number}`, `POST` on that assessment path, and `GET .../assessments/{week_number}/attempts/{attempt_id}` for submitted-result review. Progress is keyed by user, analysis and plan version; concept, exercise, derived module/week completion and last accessed module are persisted. Assessment attempts are append-only and separately scoped to user, analysis, plan version and week. The backend validates complete answers and calculates score, percentage, review topics and recommended modules. The recommended passing threshold is 70%; later weeks are never locked. Legacy reports receive the plan lazily once without provider calls. New resume assessments keep earlier plans, progress and attempts. Synthetic demo reports remain unpersisted.


## Current implemented API surface (verified 2026-12-19)

This inventory documents existing routes; repository consolidation does not change request or response contracts. `GET /api/health` is liveness only. Authentication uses `POST /api/auth/signup`, `POST /api/auth/login`, and `GET /api/auth/me`. Analysis uses authenticated `POST /api/analysis` and `POST /api/analysis/demo`. Saved work uses `GET /api/analysis/history`, `GET /api/analysis/latest`, `GET /api/analysis/history/{analysis_id}`, and the existing progress update route. Learning uses the history-scoped plan, progress, weekly assessment, and submitted-attempt review routes implemented in `backend/app/api/analysis.py`. All persisted reads and writes are scoped to the authenticated user.

No career-chat endpoint is implemented in the current API. Do not advertise a working chatbot until its route and service exist.
