"""Member 3 Gap Analysis Agent with transparent skill gap prioritization.

Compares a StudentProfile against a MarketResearchResult by reusing the
skill normalization, exact matching, and optional semantic matching pipeline
in ``app.intelligence.skill_matcher``.

Design rules:
- Exact matching always runs first; semantic matching runs only when exact fails.
- Classifies every market skill as ``matched``, ``partial``, or ``missing``.
- Prioritizes gaps deterministically using actual ``demand_frequency``,
  match status (``missing`` vs ``partial`` vs ``matched``), target-role
  evidence (when postings/target_role are available), and documented
  learning prerequisites.
- Never fabricates required-vs-preferred labels, salaries, hiring
  probabilities, or unsupported industry trends.
- Preserves original labels, evidence posting IDs, source metadata, and warnings.
- Never claims that a resume/profile mention proves actual proficiency.
- Leaves ``readiness_score`` as ``None`` with a truthful ``scoring_method``
  until the dedicated readiness scoring module is implemented.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.intelligence.readiness_score import (
    ReadinessScoringConfig,
    calculate_readiness_score,
)
from app.intelligence.skill_matcher import (
    SemanticModelUnavailableError,
    SemanticSkillMatcher,
    SemanticSkillMatchResult,
    _to_dict,
    canonical_skill_key,
    deduplicate_skills,
    match_skills_semantic,
)

SCORING_METHOD_PENDING = (
    "not_implemented: readiness scoring deferred to readiness_score module"
)

# Locally documented, defensible learning prerequisites (canonical skill -> prerequisites).
DOCUMENTED_PREREQUISITES: dict[str, tuple[str, ...]] = {
    "Pandas": ("Python",),
    "NumPy": ("Python",),
    "FastAPI": ("Python",),
    "Django": ("Python",),
    "Flask": ("Python",),
    "scikit-learn": ("Python", "Basic Statistics"),
    "Machine Learning": ("Python", "Basic Statistics"),
    "Deep Learning": ("Python", "Machine Learning"),
    "PyTorch": ("Python", "Machine Learning"),
    "TensorFlow": ("Python", "Machine Learning"),
    "React": ("HTML", "CSS", "JavaScript"),
    "Angular": ("HTML", "CSS", "TypeScript"),
    "Vue": ("HTML", "CSS", "JavaScript"),
    "Next.js": ("React",),
    "React Native": ("React",),
    "Node.js": ("JavaScript",),
    "Express.js": ("Node.js",),
}

_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
_STATUS_RANK = {"missing": 0, "partial": 1, "matched": 2}


@dataclass(frozen=True)
class PrioritizationConfig:
    """Configurable, deterministic rules for skill gap prioritization."""

    high_demand_threshold: float = 0.70
    medium_demand_threshold: float = 0.40
    partial_match_weight: float = 0.85
    role_match_boost: float = 0.10
    prerequisites: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: dict(DOCUMENTED_PREREQUISITES)
    )

    def __post_init__(self) -> None:
        if not (0.0 <= self.medium_demand_threshold <= self.high_demand_threshold <= 1.0):
            raise ValueError(
                "Thresholds must satisfy 0.0 <= medium_demand_threshold <= high_demand_threshold <= 1.0"
            )
        if not (0.0 <= self.partial_match_weight <= 1.0):
            raise ValueError("partial_match_weight must be in [0.0, 1.0]")
        if self.role_match_boost < 0.0:
            raise ValueError("role_match_boost must be >= 0.0")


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
    priority_score: float = 0.0
    demand_frequency: float = 0.0
    posting_count: int = 0
    evidence_posting_ids: list[str] = field(default_factory=list)
    student_original_names: list[str] = field(default_factory=list)
    student_evidence_origins: list[str] = field(default_factory=list)
    has_student_evidence: bool = False
    prerequisites: list[str] = field(default_factory=list)
    unmet_prerequisites: list[str] = field(default_factory=list)
    role_supported_by_postings: bool | None = None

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
    prioritization_baseline: str = "market_demand_with_prerequisites_and_role_evidence"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_origins(evidence: list[dict[str, Any]]) -> list[str]:
    origins: list[str] = []
    for ev in evidence:
        origin = ev.get("origin")
        if isinstance(origin, str) and origin and origin not in origins:
            origins.append(origin)
    return origins


def _compute_role_supported_skills(
    postings: list[dict[str, Any]],
    target_role: str,
) -> tuple[set[str] | None, bool]:
    """Return canonical skill keys appearing in postings whose title matches target_role.

    Returns ``(None, False)`` when postings or target_role are unavailable so the
    caller can fall back to the market-demand baseline and record the limitation.
    """
    role_tokens = {tok for tok in target_role.casefold().split() if len(tok) > 2}
    if not postings or not role_tokens:
        return None, False

    supported: set[str] = set()
    any_role_posting = False
    for posting in postings:
        title = str(posting.get("title", "")).casefold()
        if any(tok in title for tok in role_tokens):
            any_role_posting = True
            for raw_skill in posting.get("skills", []) or []:
                if isinstance(raw_skill, str):
                    key = canonical_skill_key(raw_skill)
                    if key:
                        supported.add(key)
    return (supported, True) if any_role_posting else (None, False)


def _compute_priority(
    status: str,
    demand_frequency: float,
    role_supported: bool | None,
    config: PrioritizationConfig,
) -> tuple[str, float]:
    """Compute deterministic priority ('high' | 'medium' | 'low') and numeric score."""
    if status == "matched":
        return "low", 0.0

    weight = config.partial_match_weight if status == "partial" else 1.0
    score = demand_frequency * weight
    if role_supported:
        score = min(1.0, score + config.role_match_boost)

    if score >= config.high_demand_threshold:
        return "high", round(score, 4)
    if score >= config.medium_demand_threshold:
        return "medium", round(score, 4)
    return "low", round(score, 4)


def _build_rationale(
    result: SemanticSkillMatchResult,
    status: str,
    origins: list[str],
    has_evidence: bool,
    sample_size: int,
    data_mode: str,
    unmet_prereqs: list[str],
    role_supported: bool | None,
) -> str:
    mode_prefix = "synthetic " if data_mode == "synthetic" else ""
    if sample_size > 0 and result.posting_count == sample_size:
        if sample_size == 2:
            demand_phrase = f"{result.canonical_name} appears in both {mode_prefix}market postings"
        else:
            demand_phrase = (
                f"{result.canonical_name} appears in all {sample_size} {mode_prefix}market postings"
            )
    elif sample_size > 0:
        demand_phrase = (
            f"{result.canonical_name} appears in {result.posting_count} of {sample_size} "
            f"{mode_prefix}market posting(s) (demand frequency {result.demand_frequency:.0%})"
        )
    else:
        demand_phrase = f"{result.canonical_name} has no supporting market postings"

    origin_note = (
        f"evidence origin: {', '.join(origins)}"
        if has_evidence and origins
        else "no supporting skill evidence attached"
    )
    proficiency_caveat = "Resume/profile mention indicates exposure, not verified proficiency."

    if status == "matched":
        if result.match_type == "exact":
            stu_label = (
                ", ".join(result.student_original_names)
                if result.student_original_names
                else (result.matched_student_skill or result.canonical_name)
            )
            base = (
                f"{demand_phrase} and matches profile label '{stu_label}' "
                f"(exact match; {origin_note}). {proficiency_caveat}"
            )
        else:
            base = (
                f"{demand_phrase} and matches profile skill '{result.matched_student_skill}' "
                f"(semantic similarity {result.similarity_score:.2f}; {origin_note}). {proficiency_caveat}"
            )
    elif status == "partial":
        base = (
            f"{demand_phrase}; profile includes related skill '{result.matched_student_skill}' "
            f"(cosine similarity {result.similarity_score:.2f}; {origin_note}), "
            f"which is related but not equivalent."
        )
    else:
        base = f"{demand_phrase} and is not present in the student profile."

    extras: list[str] = []
    if role_supported:
        extras.append("Supported by target-role posting title evidence.")
    if unmet_prereqs:
        extras.append(f"Documented prerequisites needed first: {', '.join(unmet_prereqs)}.")
    return f"{base} {' '.join(extras)}".strip()


def _validate_inputs(profile_dict: dict[str, Any], market_dict: dict[str, Any]) -> None:
    if not isinstance(profile_dict.get("skills", []), list):
        raise ValueError("Invalid StudentProfile: 'skills' must be a list.")
    if not isinstance(profile_dict.get("skill_evidence", []), list):
        raise ValueError("Invalid StudentProfile: 'skill_evidence' must be a list.")
    if not isinstance(market_dict.get("market_skills", []), list):
        raise ValueError("Invalid MarketResearchResult: 'market_skills' must be a list.")
    if not isinstance(market_dict.get("postings", []), list):
        raise ValueError("Invalid MarketResearchResult: 'postings' must be a list.")
    sample_size = market_dict.get("sample_size", 0)
    if not isinstance(sample_size, int) or isinstance(sample_size, bool) or sample_size < 0:
        raise ValueError("Invalid MarketResearchResult: 'sample_size' must be a non-negative int.")


def analyze_gaps(
    student_profile: Any,
    market_research: Any,
    *,
    semantic_matcher: SemanticSkillMatcher | None = None,
    enable_semantic: bool = True,
    prioritization_config: PrioritizationConfig | None = None,
    readiness_config: ReadinessScoringConfig | None = None,
) -> SkillGapReport:
    """Analyze and prioritize skill gaps between StudentProfile and MarketResearchResult.

    - Reuses canonical normalization, exact matching, and optional semantic matching.
    - Uses actual ``demand_frequency`` and ``evidence_posting_ids`` without fabricating
      required-vs-preferred labels or unsupported industry claims.
    - Applies deterministic prioritization and consistent ordering.
    - Sets ``readiness_score=None`` until readiness scoring is implemented.
    """
    if student_profile is None or market_research is None:
        raise ValueError("student_profile and market_research must not be None.")

    config = prioritization_config or PrioritizationConfig()
    profile_dict = _to_dict(student_profile)
    market_dict = _to_dict(market_research)
    _validate_inputs(profile_dict, market_dict)

    student_skills = profile_dict.get("skills", [])
    student_evidence = profile_dict.get("skill_evidence", [])
    market_skills = market_dict.get("market_skills", [])
    postings = market_dict.get("postings", [])
    target_role = str(market_dict.get("target_role") or profile_dict.get("target_role") or "")
    sample_size = int(market_dict.get("sample_size", 0))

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

    if sample_size == 0 or not market_skills:
        warnings.append("Market research contains no postings or market skills.")

    role_supported_keys, role_evidence_available = _compute_role_supported_skills(
        postings, target_role
    )
    if market_skills and not role_evidence_available:
        warnings.append(
            "Target-role relevance evidence unavailable from postings; using market-demand baseline."
        )

    if enable_semantic:
        summary = match_skills_semantic(
            student_skills=student_skills,
            market_skills=market_skills,
            student_evidence=student_evidence,
            matcher=semantic_matcher,
            fallback_to_exact=True,
        )
    else:
        summary = match_skills_semantic(
            student_skills=student_skills,
            market_skills=market_skills,
            student_evidence=student_evidence,
            matcher=SemanticSkillMatcher(
                model_loader=lambda _: (_ for _ in ()).throw(
                    SemanticModelUnavailableError("Semantic matching disabled")
                )
            ),
            fallback_to_exact=True,
        )

    if not summary.semantic_available and summary.semantic_unavailable_reason:
        warnings.append(
            f"Semantic matching unavailable; retained exact baseline ({summary.semantic_unavailable_reason})."
        )

    confirmed_student_keys = {m.canonical_key for m in summary.confirmed_skills} | {
        s.canonical_key for s in deduplicate_skills(student_skills, student_evidence)
    }
    prereq_lookup = {
        canonical_skill_key(k): list(v) for k, v in config.prerequisites.items()
    }

    all_raw_results: list[tuple[SemanticSkillMatchResult, str]] = (
        [(item, "matched") for item in summary.confirmed_skills]
        + [(item, "partial") for item in summary.related_skills]
        + [(item, "missing") for item in summary.missing_skills]
    )

    skill_matches: list[SkillMatch] = []
    missing_evidence_skills: list[str] = []
    skills_without_prereq_info: list[str] = []

    for res, status in all_raw_results:
        has_ev = len(res.student_evidence) > 0
        origins = _extract_origins(res.student_evidence)
        if status in {"matched", "partial"} and not has_ev:
            missing_evidence_skills.append(res.canonical_name)

        prereqs = prereq_lookup.get(res.canonical_key, [])
        if status in {"missing", "partial"} and not prereqs:
            skills_without_prereq_info.append(res.canonical_name)

        unmet_prereqs = [
            p for p in prereqs if canonical_skill_key(p) not in confirmed_student_keys
        ]
        role_supported = (
            (res.canonical_key in role_supported_keys)
            if role_supported_keys is not None
            else None
        )

        if res.match_type == "exact":
            match_method = "exact"
            sim_score: float | None = None
        elif res.match_type in {"semantic_confirmed", "related"}:
            match_method = "semantic"
            sim_score = res.similarity_score
        else:
            match_method = (
                "semantic"
                if (enable_semantic and summary.semantic_available and res.similarity_score > 0.0)
                else "none"
            )
            sim_score = res.similarity_score if match_method == "semantic" else None

        market_label = (
            res.market_original_names[0] if res.market_original_names else res.canonical_name
        )
        priority, priority_score = _compute_priority(
            status, res.demand_frequency, role_supported, config
        )
        rationale = _build_rationale(
            res,
            status,
            origins,
            has_ev,
            sample_size,
            data_mode,
            unmet_prereqs,
            role_supported,
        )

        skill_matches.append(
            SkillMatch(
                market_skill=market_label,
                normalized_market_skill=res.canonical_name,
                student_skill=res.matched_student_skill,
                status=status,
                match_method=match_method,
                similarity_score=sim_score,
                rationale=rationale,
                priority=priority,
                priority_score=priority_score,
                demand_frequency=res.demand_frequency,
                posting_count=res.posting_count,
                evidence_posting_ids=list(res.evidence_posting_ids),
                student_original_names=list(res.student_original_names),
                student_evidence_origins=origins,
                has_student_evidence=has_ev,
                prerequisites=prereqs,
                unmet_prerequisites=unmet_prereqs,
                role_supported_by_postings=role_supported,
            )
        )

    # Deterministic ordering:
    # 1. Status (missing -> partial -> matched)
    # 2. Priority tier (high -> medium -> low)
    # 3. Fewer unmet prerequisites first (learnable prerequisites before dependents)
    # 4. Higher priority_score, demand_frequency, posting_count descending
    # 5. Canonical skill name ascending for deterministic tie-breaking
    skill_matches.sort(
        key=lambda m: (
            _STATUS_RANK[m.status],
            _PRIORITY_RANK[m.priority],
            len(m.unmet_prerequisites),
            -m.priority_score,
            -m.demand_frequency,
            -m.posting_count,
            m.normalized_market_skill.casefold(),
        )
    )

    matched_list = [m for m in skill_matches if m.status == "matched"]
    partial_list = [m for m in skill_matches if m.status == "partial"]
    missing_list = [m for m in skill_matches if m.status == "missing"]

    if missing_evidence_skills:
        warnings.append(
            f"Missing skill_evidence for profile skills: {', '.join(missing_evidence_skills)}."
        )
    if skills_without_prereq_info:
        warnings.append(
            "Prerequisite information unavailable for: "
            f"{', '.join(sorted(skills_without_prereq_info))}; using market-demand baseline."
        )

    score_result = calculate_readiness_score(
        skill_matches,
        sample_size=sample_size,
        config=readiness_config,
    )
    for note in [*score_result.warnings, *score_result.limitations]:
        if note not in warnings:
            warnings.append(note)

    return SkillGapReport(
        student_id=str(profile_dict.get("student_id", "")),
        target_role=target_role,
        readiness_score=score_result.score,
        scoring_method=score_result.scoring_method,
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
