"""Member 3 Gap Analysis Agent.

Compares a StudentProfile against a MarketResearchResult by reusing the
skill normalization, exact matching, and optional semantic matching pipeline
in ``app.intelligence.skill_matcher``.

Design rules:
- Exact matching always runs first; semantic matching runs only when exact fails.
- Classifies every market skill as ``matched``, ``partial``, or ``missing``.
- Preserves original labels, evidence posting IDs, source metadata, and warnings.
- Never claims that a resume/profile mention proves actual proficiency.
- Leaves ``readiness_score`` as ``None`` with a truthful ``scoring_method``
  until the dedicated readiness scoring module is implemented.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.intelligence.skill_matcher import (
    SemanticSkillMatcher,
    SemanticSkillMatchResult,
    _to_dict,
    match_skills_semantic,
)

SCORING_METHOD_PENDING = (
    "not_implemented: readiness scoring deferred to readiness_score module"
)


@dataclass(frozen=True)
class SkillMatch:
    """Gap analysis outcome for a single market skill."""

    market_skill: str
    normalized_market_skill: str
    student_skill: str | None
    status: str  # "matched" | "partial" | "missing"
    match_method: str  # "exact" | "semantic" | "none"
    similarity_score: float | None
    rationale: str
    priority: str  # "high" | "medium" | "low"
    demand_frequency: float = 0.0
    posting_count: int = 0
    evidence_posting_ids: list[str] = field(default_factory=list)
    student_original_names: list[str] = field(default_factory=list)
    student_evidence_origins: list[str] = field(default_factory=list)
    has_student_evidence: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SkillGapReport:
    """Structured gap analysis report for a student against market demand."""

    student_id: str
    target_role: str
    readiness_score: float | None
    scoring_method: str
    skill_matches: list[SkillMatch] = field(default_factory=list)
    matched_skills: list[SkillMatch] = field(default_factory=list)
    partial_skills: list[SkillMatch] = field(default_factory=list)
    missing_skills: list[SkillMatch] = field(default_factory=list)
    sample_size: int = 0
    data_mode: str = "unknown"
    source_metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    semantic_available: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_priority(status: str, demand_frequency: float) -> str:
    if status == "matched":
        return "low"
    if demand_frequency >= 0.7:
        return "high"
    if demand_frequency >= 0.4:
        return "medium"
    return "low"


def _extract_origins(evidence: list[dict[str, Any]]) -> list[str]:
    origins: list[str] = []
    for ev in evidence:
        origin = ev.get("origin")
        if isinstance(origin, str) and origin and origin not in origins:
            origins.append(origin)
    return origins


def _build_rationale(
    result: SemanticSkillMatchResult,
    status: str,
    origins: list[str],
    has_evidence: bool,
) -> str:
    origin_note = (
        f"evidence origin: {', '.join(origins)}"
        if has_evidence and origins
        else "no supporting skill evidence attached"
    )
    proficiency_caveat = "Resume/profile mention indicates exposure, not verified proficiency."

    if status == "matched" and result.match_type == "exact":
        stu_label = (
            ", ".join(result.student_original_names)
            if result.student_original_names
            else (result.matched_student_skill or result.canonical_name)
        )
        return (
            f"Exact canonical match for '{result.canonical_name}' via profile label "
            f"'{stu_label}' ({origin_note}). {proficiency_caveat}"
        )

    if status == "matched" and result.match_type == "semantic_confirmed":
        return (
            f"Semantic match for '{result.canonical_name}' via '{result.matched_student_skill}' "
            f"(cosine similarity {result.similarity_score:.2f}; {origin_note}). {proficiency_caveat}"
        )

    if status == "partial":
        return (
            f"Partial/related match for '{result.canonical_name}': profile includes "
            f"'{result.matched_student_skill}' (cosine similarity {result.similarity_score:.2f}; "
            f"{origin_note}), which is related but not equivalent."
        )

    if result.matched_student_skill and result.similarity_score > 0.0:
        return (
            f"Missing '{result.canonical_name}' in profile (closest profile skill "
            f"'{result.matched_student_skill}' scored {result.similarity_score:.2f}, below threshold)."
        )

    return f"Missing '{result.canonical_name}' in student profile."


def _validate_inputs(profile_dict: dict[str, Any], market_dict: dict[str, Any]) -> None:
    if not isinstance(profile_dict.get("skills", []), list):
        raise ValueError("Invalid StudentProfile: 'skills' must be a list.")
    if not isinstance(profile_dict.get("skill_evidence", []), list):
        raise ValueError("Invalid StudentProfile: 'skill_evidence' must be a list.")
    if not isinstance(market_dict.get("market_skills", []), list):
        raise ValueError("Invalid MarketResearchResult: 'market_skills' must be a list.")
    sample_size = market_dict.get("sample_size", 0)
    if not isinstance(sample_size, int) or isinstance(sample_size, bool) or sample_size < 0:
        raise ValueError("Invalid MarketResearchResult: 'sample_size' must be a non-negative int.")


def analyze_gaps(
    student_profile: Any,
    market_research: Any,
    *,
    semantic_matcher: SemanticSkillMatcher | None = None,
    enable_semantic: bool = True,
) -> SkillGapReport:
    """Analyze skill gaps between a StudentProfile and MarketResearchResult.

    - Reuses canonical normalization, exact matching, and optional semantic matching.
    - Never fabricates market demand or skill requirements.
    - Preserves upstream warnings, source metadata, and evidence posting IDs.
    - Sets ``readiness_score=None`` until readiness scoring is implemented.
    """
    if student_profile is None or market_research is None:
        raise ValueError("student_profile and market_research must not be None.")

    profile_dict = _to_dict(student_profile)
    market_dict = _to_dict(market_research)
    _validate_inputs(profile_dict, market_dict)

    student_skills = profile_dict.get("skills", [])
    student_evidence = profile_dict.get("skill_evidence", [])
    market_skills = market_dict.get("market_skills", [])

    warnings: list[str] = []
    for w in market_dict.get("warnings", []) or []:
        if isinstance(w, str) and w and w not in warnings:
            warnings.append(w)

    data_mode = str(market_dict.get("data_mode") or profile_dict.get("data_mode") or "unknown")
    if data_mode == "synthetic":
        warnings.append(
            "Market research data_mode is 'synthetic'; results are for testing/development only."
        )

    if not student_skills and not student_evidence:
        warnings.append("Student profile contains no skills or skill evidence.")

    sample_size = int(market_dict.get("sample_size", 0))
    if sample_size == 0 or not market_skills:
        warnings.append("Market research contains no postings or market skills.")

    if enable_semantic:
        summary = match_skills_semantic(
            student_skills=student_skills,
            market_skills=market_skills,
            student_evidence=student_evidence,
            matcher=semantic_matcher,
            fallback_to_exact=True,
        )
    else:
        # Exact-only mode without loading semantic model
        summary = match_skills_semantic(
            student_skills=student_skills,
            market_skills=market_skills,
            student_evidence=student_evidence,
            matcher=SemanticSkillMatcher(
                model_loader=lambda _: (_ for _ in ()).throw(
                    RuntimeError("Semantic matching disabled")
                )
            ),
            fallback_to_exact=True,
        )

    if not summary.semantic_available and summary.semantic_unavailable_reason:
        warnings.append(
            f"Semantic matching unavailable; retained exact baseline ({summary.semantic_unavailable_reason})."
        )

    # Map semantic summary items into approved SkillMatch status ("matched" | "partial" | "missing")
    all_raw_results: list[tuple[SemanticSkillMatchResult, str]] = (
        [(item, "matched") for item in summary.confirmed_skills]
        + [(item, "partial") for item in summary.related_skills]
        + [(item, "missing") for item in summary.missing_skills]
    )

    skill_matches: list[SkillMatch] = []
    matched_list: list[SkillMatch] = []
    partial_list: list[SkillMatch] = []
    missing_list: list[SkillMatch] = []
    missing_evidence_skills: list[str] = []

    for res, status in all_raw_results:
        has_ev = len(res.student_evidence) > 0
        origins = _extract_origins(res.student_evidence)
        if status in {"matched", "partial"} and not has_ev:
            missing_evidence_skills.append(res.canonical_name)

        if res.match_type == "exact":
            match_method = "exact"
            sim_score: float | None = None
        elif res.match_type in {"semantic_confirmed", "related"}:
            match_method = "semantic"
            sim_score = res.similarity_score
        else:
            match_method = "semantic" if (enable_semantic and summary.semantic_available and res.similarity_score > 0.0) else "none"
            sim_score = res.similarity_score if match_method == "semantic" else None

        market_label = (
            res.market_original_names[0] if res.market_original_names else res.canonical_name
        )
        priority = _compute_priority(status, res.demand_frequency)
        rationale = _build_rationale(res, status, origins, has_ev)

        item = SkillMatch(
            market_skill=market_label,
            normalized_market_skill=res.canonical_name,
            student_skill=res.matched_student_skill,
            status=status,
            match_method=match_method,
            similarity_score=sim_score,
            rationale=rationale,
            priority=priority,
            demand_frequency=res.demand_frequency,
            posting_count=res.posting_count,
            evidence_posting_ids=list(res.evidence_posting_ids),
            student_original_names=list(res.student_original_names),
            student_evidence_origins=origins,
            has_student_evidence=has_ev,
        )
        skill_matches.append(item)
        if status == "matched":
            matched_list.append(item)
        elif status == "partial":
            partial_list.append(item)
        else:
            missing_list.append(item)

    if missing_evidence_skills:
        warnings.append(
            f"Missing skill_evidence for profile skills: {', '.join(missing_evidence_skills)}."
        )

    return SkillGapReport(
        student_id=str(profile_dict.get("student_id", "")),
        target_role=str(market_dict.get("target_role") or profile_dict.get("target_role") or ""),
        readiness_score=None,
        scoring_method=SCORING_METHOD_PENDING,
        skill_matches=skill_matches,
        matched_skills=matched_list,
        partial_skills=partial_list,
        missing_skills=missing_list,
        sample_size=sample_size,
        data_mode=data_mode,
        source_metadata=dict(market_dict.get("source_metadata", {}) or {}),
        warnings=warnings,
        semantic_available=summary.semantic_available,
    )

