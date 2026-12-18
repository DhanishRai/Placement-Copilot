"""Pure evidence validation and deterministic aggregation; no Gemini or network access."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.schemas.job_posting import JobCollectionResult, JobPosting
from app.schemas.market_research import (
    JobRequirementEvidence, JobSkillEvidence, MarketResearchResult,
    PostingAnalysis, PostingAnalysisBatch,
)
from .errors import InvalidMarketAnalysisInputError, UnsupportedMarketEvidenceError

_REQUIRED = re.compile(r"\b(required|requires?|requirement|mandatory|must have|minimum|at least|must possess)\b", re.I)
_PREFERRED = re.compile(r"\b(preferred|desirable|nice[- ]to[- ]have|a plus|bonus)\b", re.I)
_NEGATED = re.compile(r"\b(no|not|without|isn't|is not|doesn't require|do not require)\b", re.I)


def _unsupported(reason_code: str, posting_id: str | None = None) -> UnsupportedMarketEvidenceError:
    """Create a structured, safe validation failure without source text."""
    return UnsupportedMarketEvidenceError(
        "Model analysis did not satisfy evidence validation.",
        reason_code=reason_code, posting_id=posting_id,
    )


def normalize_evidence(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split())


def _skill_match(name: str, text: str) -> bool:
    label = normalize_evidence(name)
    source = normalize_evidence(text)
    escaped = re.escape(label)
    left = r"(?<![\w])" if label[0].isalnum() or label[0] == "_" else ""
    # Punctuation is part of technical labels; a bare C must not match C++ or C#.
    if label.casefold() == "c":
        right = r"(?![\w+#])"
    elif label[-1].isalnum() or label[-1] == "_":
        right = r"(?![\w])"
    else:
        right = r"(?![\w])"
    return re.search(left + escaped + right, source, flags=re.IGNORECASE) is not None


def _evidence_present(evidence: str, description: str) -> bool:
    return normalize_evidence(evidence) in normalize_evidence(description)


def _skill_context(name: str, evidence: str) -> str:
    text = normalize_evidence(evidence)
    match = re.search(re.escape(normalize_evidence(name)), text, flags=re.IGNORECASE)
    if match is None:
        return text
    return text[max(0, match.start()-100):min(len(text), match.end()+100)]


def _validate_classification(item: JobSkillEvidence | JobRequirementEvidence,
                             evidence_text: str, posting_id: str) -> None:
    context = _skill_context(item.name, evidence_text)
    # Negation close to the named skill invalidates positive requirement evidence.
    nearby = context.casefold()
    if _NEGATED.search(nearby) and re.search(r"\b(not required|no .* required|without .* required|doesn't require)\b", nearby):
        raise _unsupported("negated_requirement", posting_id)
    required = bool(_REQUIRED.search(context))
    preferred = bool(_PREFERRED.search(context))
    classification = item.requirement if isinstance(item, JobSkillEvidence) else item.classification
    if classification == "required" and (not required or preferred):
        raise _unsupported("classification_lacks_required_evidence", posting_id)
    if classification == "preferred" and (not preferred or required):
        raise _unsupported("classification_lacks_preferred_evidence", posting_id)
    if classification == "unspecified" and (required or preferred):
        raise _unsupported("classification_conflicts_with_explicit_wording", posting_id)


def _resolve_skill_classification(item: JobSkillEvidence) -> tuple[JobSkillEvidence, bool]:
    """Downgrade uncertain status only after its identity and evidence were verified."""
    context = _skill_context(item.name, item.evidence)
    nearby = context.casefold()
    if _NEGATED.search(nearby) and re.search(r"\b(not required|no .* required|without .* required|doesn't require)\b", nearby):
        raise _unsupported("negated_requirement", item.posting_id)
    required = bool(_REQUIRED.search(context))
    preferred = bool(_PREFERRED.search(context))
    supported = (
        item.requirement == "required" and required and not preferred
    ) or (
        item.requirement == "preferred" and preferred and not required
    ) or item.requirement == "unspecified" and not (required or preferred)
    if supported:
        return item, False
    if item.requirement == "unspecified":
        raise _unsupported("classification_conflicts_with_explicit_wording", item.posting_id)
    return item.model_copy(update={"requirement": "unspecified"}), True


@dataclass(frozen=True)
class AnalysisValidation:
    analyses: dict[str, PostingAnalysis]
    downgraded_classifications: int = 0


def validate_analysis_batch(collection: JobCollectionResult,
                            batch: PostingAnalysisBatch) -> AnalysisValidation:
    by_id: dict[str, JobPosting] = {}
    for posting in collection.postings:
        if posting.source_id in by_id:
            raise InvalidMarketAnalysisInputError("Collection contains ambiguous posting source IDs.")
        by_id[posting.source_id] = posting
    analyses: dict[str, PostingAnalysis] = {}
    downgraded_classifications = 0
    for analysis in batch.analyses:
        if analysis.posting_id not in by_id:
            raise _unsupported("unknown_posting_id", analysis.posting_id)
        if analysis.posting_id in analyses:
            raise _unsupported("duplicate_posting_analysis", analysis.posting_id)
        posting = by_id[analysis.posting_id]
        revised_skills = []
        for item in [*analysis.technical_skills, *analysis.soft_skills]:
            if item.posting_id != analysis.posting_id:
                raise _unsupported("cross_posting_evidence", analysis.posting_id)
            if not _evidence_present(item.evidence, posting.description):
                raise _unsupported("evidence_excerpt_not_in_description", analysis.posting_id)
            if not _skill_match(item.name, item.evidence):
                raise _unsupported("skill_label_not_in_evidence", analysis.posting_id)
            resolved, downgraded = _resolve_skill_classification(item)
            revised_skills.append(resolved)
            downgraded_classifications += int(downgraded)
        for item in [*analysis.qualifications, *analysis.experience_requirements]:
            if not _evidence_present(item.evidence, posting.description):
                raise _unsupported("requirement_excerpt_not_in_description", analysis.posting_id)
            if not _skill_match(item.name, item.evidence):
                raise _unsupported("requirement_label_not_in_evidence", analysis.posting_id)
            _validate_classification(item, item.evidence, analysis.posting_id)
        technical_count = len(analysis.technical_skills)
        analyses[analysis.posting_id] = analysis.model_copy(update={
            "technical_skills": revised_skills[:technical_count],
            "soft_skills": revised_skills[technical_count:],
        })
    if set(analyses) != set(by_id):
        missing_id = next(item for item in by_id if item not in analyses)
        raise _unsupported("missing_posting_analysis", missing_id)
    return AnalysisValidation(analyses=analyses,
                              downgraded_classifications=downgraded_classifications)


def aggregate_market_research(collection: JobCollectionResult,
                              batch: PostingAnalysisBatch, *, min_sample_size: int = 10,
                              _validated_analyses: dict[str, PostingAnalysis] | None = None,
                              _downgraded_classifications: int = 0,
                              canonicalize_aliases: bool = False) -> MarketResearchResult:
    """Count each normalized raw skill at most once per analyzed posting."""
    validation = None if _validated_analyses is not None else validate_analysis_batch(collection, batch)
    analyses = _validated_analyses if _validated_analyses is not None else validation.analyses
    skill_postings: dict[str, set[str]] = {}
    labels: dict[str, set[str]] = {}
    categories: dict[str, set[str]] = {}
    for posting_id, analysis in analyses.items():
        per_posting: dict[str, set[str]] = {}
        for category, items in (("technical", analysis.technical_skills), ("soft", analysis.soft_skills)):
            for item in items:
                if canonicalize_aliases:
                    from app.intelligence.skill_matcher import normalize_skill
                    label = normalize_skill(item.name)
                else:
                    label = item.name.strip()
                key = unicodedata.normalize("NFC", label).strip().casefold()
                per_posting.setdefault(key, set()).add(category)
                labels.setdefault(key, set()).add(label)
        for key, observed in per_posting.items():
            categories.setdefault(key, set()).update(observed)
            skill_postings.setdefault(key, set()).add(posting_id)

    sample_size = len(collection.postings)
    skills = []
    for key, posting_ids in skill_postings.items():
        display = sorted(labels[key], key=lambda item: (item.casefold(), item))[0]
        ordered_ids = sorted(posting_ids)
        skills.append({
            "name": display,
            "category": ("mixed" if len(categories[key]) > 1 else next(iter(categories[key]))),
            "posting_count": len(posting_ids),
            "demand_frequency": len(posting_ids) / sample_size,
            "evidence_posting_ids": ordered_ids,
        })
    skills.sort(key=lambda item: (-item["posting_count"], item["name"].casefold(), item["name"]))

    warnings = list(collection.warnings)
    downgraded_count = (_downgraded_classifications if _validated_analyses is not None
                        else validation.downgraded_classifications)
    if downgraded_count:
        warnings.append(
            "One or more verified skill classifications were downgraded to unspecified because the evidence did not establish required or preferred status."
        )
    if sample_size < min_sample_size:
        warnings.append(f"Small sample: only {sample_size} postings were analyzed (configured minimum {min_sample_size}); market frequencies may not be representative.")
    if not canonicalize_aliases:
        warnings.append("Raw skill labels are not canonicalized; aliases may split frequencies until Member 3 normalization is integrated.")
    seniority = re.compile(r"\b(fresher|fresh graduate|entry[- ]level|junior|trainee|graduate engineer|intern(ship)?)\b", re.I)
    if any(not seniority.search(f"{job.title} {job.description}") for job in collection.postings):
        warnings.append("Seniority is unknown for one or more postings; entry-level query wording does not verify job level.")
    if sample_size == 0:
        warnings.append("No usable postings were available for market analysis.")
    if collection.data_mode == "synthetic":
        if not any("synthetic" in item.casefold() for item in warnings):
            warnings.append("Synthetic fixture data; not live market postings.")

    return MarketResearchResult(
        schema_version="0.2", target_role=collection.target_role,
        location=collection.location, retrieved_at=collection.retrieved_at,
        data_mode=collection.data_mode, postings=collection.postings,
        sample_size=sample_size, skills=skills, warnings=warnings,
    )
