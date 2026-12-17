# Member 3 Technical Report — AI Placement & Career Co-Pilot

## 1. Architecture Overview

Member 3 implements the intelligence, gap analysis, readiness scoring, 8-week roadmap generation, and multi-agent orchestration layers under `backend/app/`:

- `backend/app/intelligence/skill_matcher.py`: Deterministic skill normalization, alias resolution, deduplication, canonical exact matching, and optional Sentence Transformer semantic similarity with cosine similarity and distinct-technology guardrails.
- `backend/app/intelligence/readiness_score.py`: Deterministic demand-weighted resume skill coverage calculation (`0.0–100.0`, or `None` when market evidence is inadequate).
- `backend/app/agents/gap_agent.py`: `analyze_gaps` agent classifying market skills into `matched`, `partial`, and `missing` with configurable priority rules, documented prerequisites, and evidence-preserving rationales.
- `backend/app/agents/mentor_agent.py`: `build_roadmap` agent generating a structured 8-week learning roadmap (deterministic baseline + optional Gemini personalization with strict validation and automatic fallback).
- `backend/app/workflow/`: `state.py`, `exceptions.py`, and `graph.py` implementing `CareerWorkflowState`, `CareerReport`, typed workflow exceptions, and `run_career_workflow`.

---

## 2. Agent & Module Responsibilities

| Module | Primary Entry Point | Responsibility |
| --- | --- | --- |
| `skill_matcher.py` | `normalize_skill`, `match_skills`, `match_skills_semantic` | Text normalization, alias mapping (`SKILL_ALIASES`), deduplication, exact matching, optional cached cosine similarity. |
| `readiness_score.py` | `calculate_readiness_score` | Demand-weighted resume skill coverage (`[0, 100]` or `None`). |
| `gap_agent.py` | `analyze_gaps` | Classifies gaps (`matched`/`partial`/`missing`), computes priority (`high`/`medium`/`low`), preserves evidence and warnings. |
| `mentor_agent.py` | `build_roadmap` | Generates 8-week sequential roadmap respecting prerequisites and weekly study hours; optional Gemini personalization. |
| `workflow/graph.py` | `run_career_workflow`, `run_career_workflow_state` | Orchestrates parallel profiling & market research, conditional routing, boundary validation, and `CareerReport` assembly. |

---

## 3. Skill Matching & Semantic Threshold Evaluation

1. **Normalization & Exact Baseline:** Collapses whitespace, normalizes casing, preserves meaningful punctuation (`C++`, `C#`, `.NET`, `ASP.NET`), and resolves documented aliases (`JS` → `JavaScript`, `Py` → `Python`, `Postgres` → `PostgreSQL`, `React.js` → `React`, `NodeJS` → `Node.js`, `Scikit Learn` → `scikit-learn`) while keeping distinct technologies separate (`Java` vs `JavaScript`, `C` vs `C++` vs `C#`, `SQL` vs `MySQL`, `React` vs `React Native`).
2. **Semantic Matching (only when exact fails):** Uses lazy-loaded `all-MiniLM-L6-v2` on CPU (when `sentence-transformers` is installed), batch encoding, and per-key caching.
   - `confirmed_threshold = 0.85`, `related_threshold = 0.60`.
   - `DISTINCT_TECHNOLOGY_PAIRS` blocks pairs such as `PyTorch` vs `TensorFlow`, `React` vs `Angular`, `SQL` vs `PostgreSQL`, and `Python` vs `Java` from being classified as `confirmed` even at high cosine similarity.

### Observed 8-Pair Evaluation Results (Mocked Embeddings)
Evaluated on 8 manually labelled pairs (`Natural Language Processing`↔`NLP`, `Machine Learning`↔`ML`, `Data Visualization`↔`Data Visualisation`, `Database Management`↔`Database Administration`, `Python`↔`Java`, `PyTorch`↔`TensorFlow`, `React`↔`Angular`, `SQL`↔`PostgreSQL`):

| Mode | TP | TN | FP | FN | Precision | Recall | F1-score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Exact Baseline | 2 | 4 | 0 | 2 | 1.000 | 0.500 | 0.667 |
| Semantic + Guardrail (Mocked) | 4 | 4 | 0 | 0 | 1.000 | 1.000 | 1.000 |

*Note: Real-model evaluation (`test_optional_real_model_evaluation`) was skipped because `sentence-transformers` is not installed in the current environment.*

---

## 4. Readiness Scoring Formula

$$\text{score} = \text{round}\left(100.0 \times \frac{\sum_{i \in \text{eligible}} w_i \cdot c_i}{\sum_{i \in \text{eligible}} w_i},\ 2\right)$$

- $w_i = \text{demand\_frequency}_i \in (0.0, 1.0]$ across deduplicated eligible market skills.
- $c_i$: `1.0` for explicit matched skills, `0.0` for missing skills, `partial_match_credit` (`0.0` baseline) for partial matches, and `inferred_skill_credit` (`0.0` baseline) for inferred-only skills.
- Returns `None` when `sample_size == 0`, `sample_size < min_sample_size`, or total weight is `0.0`.
- **Important caveat:** Measures resume skill coverage against observed market demand; it is not a placement probability, hiring prediction, or verified proficiency score.

---

## 5. Roadmap Generation Methodology

- Generates 8 sequential weeks (`week_number` 1–8) from `SkillGapReport` and `available_hours_per_week`.
- Orders unmet prerequisites (`DOCUMENTED_PREREQUISITES`) before dependent skills and schedules `high` → `medium` → `low` priority gaps across Weeks 1–6, reserving Weeks 7–8 for integrated practical capstone projects.
- Never exceeds `available_hours_per_week`; when `available_hours_per_week is None`, sets `estimated_hours = 0.0` and discloses the missing budget in `warnings`.
- Optional Gemini personalization (`use_llm=True`) uses `app.agents.llm.GeminiClient` (or `EnvGeminiClient` via `GEMINI_API_KEY` / `GEMINI_MODEL="gemini-2.5-flash"`), sanitizes `UNTRUSTED_UPSTREAM_DATA`, rejects URLs, unsupported claims, invalid week numbers, and over-budget hours, and falls back to the deterministic baseline with a warning disclosure.

---

## 6. LangGraph Workflow & Execution Sequence

```text
START
 ├──> resume_extraction ──(ok)──> profiler ──┐
 │                                           ├──> gap_analysis ──(ok)──> mentor ──(ok)──> assemble_report ──> END
 └──> market_research ───────────────────────┘
       (any failure routes conditionally to END with status='failed' and career_report=None)
```

---

## 7. Multi-Role Synthetic Evaluation Results

Executed via `backend/tests/test_academic_evaluation.py` against `backend/tests/fixtures/synthetic_evaluation_dataset.json` (with mocked Member 2 dependencies and mocked semantic embeddings):

| Scenario | Target Role | Hours/Wk | Readiness Score | 8-Week Valid | Key Verification |
| --- | --- | --- | --- | --- | --- |
| `eval-data-analyst` | Data Analyst | 10 | `50.0` | Yes | `Data Visualization` inferred-only receives `0.0` baseline credit |
| `eval-ml-engineer` | Machine Learning Engineer | 12 | `0.0` | Yes | `Python` scheduled before `Machine Learning`; `TensorFlow` classified `partial` |
| `eval-frontend-dev` | Frontend Developer | 8 | `44.44` | Yes | `HTML5`/`CSS3`/`JS` normalized; `React` & `TypeScript` prioritized |
| `eval-backend-dev` | Backend Developer | 6 | `58.33` | Yes | `Postgres` normalized to `PostgreSQL`; `FastAPI` & `Docker` scheduled |

Full pytest suite (`python3 -m pytest -v backend/tests`): **`93 passed, 1 skipped in 0.29s`**.

---

## 8. Limitations & Remaining Blockers

1. **`DATA_CONTRACTS.md` & `backend/app/schemas/` missing:** Shared Pydantic contracts are not yet present; Member 3 uses compatible dataclasses.
2. **Member 2 modules absent on disk:** `app/resume/extractor.py`, `app/agents/profiler.py`, and `app/market/` are not present in the working tree; workflow integration was tested with injected mock dependencies.
3. **Optional dependencies not installed:** `langgraph` and `sentence-transformers` are not installed in system Python (local workflow fallback and mocked semantic tests exercised; real-model test skipped).

---

## 9. Member 1 Final Integration Handoff

- **Entry point:** `app.workflow.run_career_workflow(file_bytes, filename, target_role, location=None, hours_per_week=None, *, use_llm=False, allow_synthetic_data=False, require_sufficient_market_data=False, require_semantic=False, dependencies=None) -> CareerReport`
- **Sync/Async:** Synchronous; wrap with `fastapi.concurrency.run_in_threadpool` in async FastAPI endpoints.
- **Typed Exceptions (`app.workflow.exceptions`):** `ResumeExtractionFailureError`, `InvalidStudentProfileError`, `MarketProviderFailureError`, `InsufficientMarketDataError`, `SemanticModelUnavailabilityError`, `MentorGenerationFailureError`, `InvalidAgentOutputError`, `WorkflowExecutionFailureError`.
- **Dependencies to approve in `backend/requirements.txt`:** `numpy>=2.0.0,<3.0.0`, `langgraph>=0.2.0,<1.0.0`, `sentence-transformers>=3.3.0,<4.0.0`.
- **Test command:** `python3 -m pytest -v backend/tests`

