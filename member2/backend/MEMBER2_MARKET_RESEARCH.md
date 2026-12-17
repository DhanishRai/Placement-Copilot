# Member 2: Market Research Agent (Phase 6)

This module turns validated Phase 5 job collections into evidence-backed raw skill frequencies. It is provisional schema version `0.1`; the five shared architecture documents, including `DATA_CONTRACTS.md`, were not present in this checkout, so the prompt's proposed contract was followed. Final team approval and integration are pending.

## Interfaces and architecture

The public interface is:

```python
async def research_market(target_role: str, location: str | None) -> MarketResearchResult
```

It uses existing `app.market.job_provider.collect_jobs()` and the existing Gemini SDK adapter. `MarketResearchAgent` accepts an injected collector, structured-output provider, validated resource configuration, and injectable monotonic clock for tests. `MarketResearchAgent.analyze_collection(collection)` and module helper `analyze_collection(collection, ...)` analyze an existing `JobCollectionResult` without collecting again. Collection, LLM extraction, evidence validation, and deterministic aggregation are separate steps. There is no route, server, database, LangGraph, or dashboard integration here.

## Contracts

`app.schemas.market_research.MarketSkill` carries exactly `name`, `posting_count`, `demand_frequency`, and `evidence_posting_ids`. `MarketResearchResult` carries exactly `schema_version`, `target_role`, `location`, `retrieved_at`, `data_mode`, `postings`, `sample_size`, `skills`, and `warnings`; it reuses Phase 5's `JobPosting` model. Both forbid unexpected fields and use strict Pydantic validation. `sample_size` must equal the unique-ID posting list length. Evidence IDs must be unique and refer to those postings; counts, fractions, and sample size are cross-validated. Frequencies use a `1e-9` comparison tolerance. UTC retrieval time is normalized to `Z`. Zero postings require no skills and an explicit no-results warning.

Internal Gemini contracts live in the same schema module and are not additions to the shared report: `JobSkillEvidence`, `JobRequirementEvidence`, `PostingAnalysis`, and `PostingAnalysisBatch`. Every requested posting has exactly one analysis; IDs may not be missing, duplicated, or unknown. Qualification and experience entries carry excerpts and required/preferred/unspecified classification.

## Gemini extraction and evidence checks

`GeminiProvider.generate_structured_json()` is a generic structured-output extension. Existing `generate_json()` remains available with its original arguments and prompt behavior for the Profiler Agent. Both use the same configured `GEMINI_API_KEY`, `GEMINI_MODEL`, async SDK lifecycle, 30-second request timeout, three bounded SDK calls, 90-second adapter deadline, and JSON schema response mode. No grounding, search, tools, or code execution are enabled. No client is created at import time.

Market system instructions are separate from serialized job input. They identify descriptions as untrusted external data and reject embedded instructions. Only posting IDs, titles, and descriptions are sent; no resume, profile, personal details, API credentials, or provider response envelope is included. Prompt-injection defenses reduce risk but do not guarantee correct model behavior.

Each returned excerpt is checked against the description for the same posting after NFC Unicode and whitespace normalization only; the comparison remains case-sensitive. Skill labels must also appear in the excerpt using punctuation-aware matching, including guards against matching `C` inside `C++` or `C#`, and distinctions such as Java/JavaScript and SQL/NoSQL. Requirement excerpts receive the same checks. The Gemini prompt asks for a sufficiently complete contiguous excerpt containing both the skill label and any wording that establishes its classification. If a verified skill excerpt supports the skill but not the claimed required/preferred status, the internal classification is copied as `unspecified` and a report warning is added. This is limited to classification uncertainty: missing or fabricated excerpts, unsupported labels, cross-post evidence, unknown/duplicate/missing posting analyses, negated requirements, and invalid qualification/experience evidence remain fatal. Input model objects are not mutated. This correction is appropriate because the shared `MarketSkill` contract reports combined observed skill demand, not required-only demand; classification is internal and does not affect frequency. Deterministic wording rules cannot resolve every context, scope, or negation, so classifications remain provisional.

Required indicators include “required,” “mandatory,” “must have,” and explicit minimum qualifications. Preferred indicators include “preferred,” “desirable,” “nice to have,” and “a plus.” Unclear wording remains unspecified; an unsupported required/preferred label on an otherwise verified skill is downgraded with a warning instead of discarded. A clear direct negation such as “No Java experience required” remains rejected, not downgraded into positive demand. For conflicting status mentions in separate excerpts, both evidence records may remain internal, but the skill is counted only once for that posting. Phase 6 trims labels, normalizes NFC, and merges case-only duplicates; it does not implement aliases or semantic equivalence. `ML` and `Machine Learning`, `JS` and `JavaScript`, `PostgreSQL` and `SQL`, and `React` and `React Native` remain separate until Member 3 coordinates canonicalization.

## Deterministic aggregation

The model never supplies counts or percentages. `market_analyzer.py` validates all evidence, creates a unique set of posting IDs for each normalized raw label, then computes `posting_count = len(ids)` and `demand_frequency = posting_count / sample_size` in Python. Repeated mentions and required/preferred mentions count once per posting. Display labels are selected deterministically by case-folded then original label ordering. Skills sort by descending count and then normalized label; evidence posting IDs sort lexically. A successfully analyzed posting with no skills remains in the denominator. If one batch fails, the full call fails and no partial report is returned.

Frequency is observed in this collected sample; it is not placement probability or a verified proficiency score. Small samples (default minimum 10) carry a warning and must not be generalized to the entire Indian market. Query keywords do not establish seniority; unknown seniority is surfaced in warnings.

## Batching and limits

Defaults are `MARKET_ANALYSIS_BATCH_SIZE=5`, `MARKET_ANALYSIS_MAX_POSTINGS=30`, and `MARKET_ANALYSIS_MIN_SAMPLE_SIZE=10`. Each description is capped at 12,000 characters and each batch at 40,000 combined description characters. No descriptions are silently truncated. Oversized descriptions are excluded with a warning. When a collection exceeds the posting limit, the first postings in stable collector order are selected and the excluded count is reported. Selected postings form the denominator only after every batch succeeds. Batches run sequentially, at most six batches and at most 18 provider attempts (six calls times the existing three-attempt Gemini policy), with a 300-second overall deadline and a 95-second wrapper ceiling per batch. Output is capped at 8,192 tokens. Numeric configuration is checked and bounded.

## Provenance and data-processing safeguard

`target_role`, effective location, `retrieved_at`, and `data_mode` are copied from the Phase 5 collection. Analysis time never replaces retrieval time. Cached stays cached; synthetic stays synthetic even when Gemini analyzes fictional descriptions. Collection warnings are retained, with analysis warnings appended.

`MARKET_ANALYSIS_ALLOW_LIVE_LLM=false` is the default. The default `research_market()` path checks this before calling `collect_jobs()`, avoiding a JSearch request when description transfer is disabled. Direct analysis also blocks live and cached data unless configuration enables it. The setting is an operational safeguard, not proof of rights. Before enabling it, the developer must confirm provider and original-source rights for sending descriptions to Gemini. Synthetic Gemini mode is separate and requires explicit opt-in plus synthetic warning and `synthetic-` fixture IDs; changing a live collection's provenance label alone does not meet that check. No raw LLM response or live dataset is saved.

## Fixtures, tests, and demos

`tests/fixtures/synthetic_market_extractions.json` contains fictional descriptions and corresponding internal evidence, including required Python/SQL, preferred Excel, unspecified tools, punctuation, credentials/experience excerpts, repeated mentions, a negated SQL requirement, and a no-skill posting. `synthetic_market_research.json` is a complete, mathematically consistent synthetic report for future Member 3 integration.

Run from `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_market_research.py tests/test_market_analyzer.py tests/test_market_agent.py -vv
```

Offline deterministic analysis is the default and makes no network calls:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_market_research
```

To send only synthetic descriptions to Gemini:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_market_research --gemini-synthetic
```

For full live analysis, configure `MARKET_ANALYSIS_ALLOW_LIVE_LLM=true` only after rights review, then explicitly run:

```powershell
.\.venv\Scripts\python.exe -m scripts.demo_market_research --live --role "Data Analyst" --location "Bengaluru" --max-pages 1
```

Automated tests use local fixtures and injected fake providers/collectors. No test is designed to call JSearch or Gemini. Mocked tests do not establish actual SDK/provider compatibility or semantic extraction accuracy. None of the test or demo commands were run during this source-only implementation.

## Integration and limitations

Member 3 can consume `MarketResearchResult` only after the team approves the provisional fields. Alias normalization and semantic matching remain Member 3 work. The shared contracts were not found in the checkout; there are no replacement architecture documents in this change. The dependency manifest contains `httpx` plus resume dependencies but still omits explicit `google-genai`, Pydantic, and `python-dotenv` entries/versions. The developer must verify installed versions and the team's dependency strategy before updating it; no package was installed or version guessed.

Aggregated job listings may be stale, duplicated, incomplete, or no longer active. Evidence checks and schema validation constrain structure and source support but do not guarantee semantic accuracy. Verify source-data retention, third-party processing rights, and account permissions before any live use.
