"""Career readiness scoring module (Member 3).

Implements transparent, deterministic demand-weighted resume skill coverage
between 0.0 and 100.0.

Baseline policy (pending formal sign-off in DATA_CONTRACTS.md):
- Eligible market skills: all deduplicated market skills with valid
  ``demand_frequency > 0`` (MarketSkill does not distinguish required vs.
  preferred skills).
- Minimum adequate market data: ``sample_size >= min_sample_size`` (default 1
  for development/synthetic fixtures; configurable).
- Partial-match credit: ``0.0`` in baseline (configurable).
- Inferred-only skill credit: ``0.0`` in baseline (configurable).
- Returns ``score = None`` when available market evidence is inadequate
  (empty market, ``sample_size < min_sample_size``, or zero total weight).

NOTE: This score measures resume/profile skill coverage against observed
market demand. It is NOT a placement probability, hiring prediction, or
verified proficiency measurement.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

from app.intelligence.skill_matcher import _to_dict, canonical_skill_key


@dataclass(frozen=True)
class ReadinessScoringConfig:
    """Configurable, documented policy for demand-weighted skill coverage."""

    min_sample_size: int = 1
    partial_match_credit: float = 0.0
    inferred_skill_credit: float = 0.0
    unverified_skill_credit: float = 1.0

    def __post_init__(self) -> None:
        if self.min_sample_size < 1:
            raise ValueError("min_sample_size must be >= 1")
        for name, val in (
            ("partial_match_credit", self.partial_match_credit),
            ("inferred_skill_credit", self.inferred_skill_credit),
            ("unverified_skill_credit", self.unverified_skill_credit),
        ):
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{name} must be in [0.0, 1.0]")


@dataclass(frozen=True)
class ReadinessScoreResult:
    """Structured readiness score output with reproducibility metadata."""

    score: float | None
    scoring_method: str
    eligible_skill_count: int
    matched_weight: float
    total_weight: float
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _validate_weight(weight: Any, skill_name: str) -> float:
    if isinstance(weight, bool) or not isinstance(weight, (int, float)):
        raise ValueError(f"Invalid demand_frequency for '{skill_name}': must be numeric.")
    val = float(weight)
    if math.isnan(val) or math.isinf(val) or val < 0.0 or val > 1.0:
        raise ValueError(
            f"Invalid demand_frequency {val!r} for '{skill_name}': must be in [0.0, 1.0]."
        )
    return val


def calculate_readiness_score(
    skill_matches: Sequence[Any],
    *,
    sample_size: int,
    config: ReadinessScoringConfig | None = None,
) -> ReadinessScoreResult:
    """Calculate deterministic demand-weighted resume skill coverage in [0, 100].

    Returns ``score=None`` when market evidence is inadequate (empty market,
    ``sample_size < config.min_sample_size``, or zero total demand weight).
    """
    cfg = config or ReadinessScoringConfig()
    if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size < 0:
        raise ValueError("sample_size must be a non-negative integer.")

    scoring_method = (
        f"demand_weighted_resume_skill_coverage_v1 ("
        f"partial_credit={cfg.partial_match_credit}, "
        f"inferred_credit={cfg.inferred_skill_credit}, "
        f"min_sample_size={cfg.min_sample_size}; "
        f"measures resume skill coverage, not placement probability or verified proficiency)"
    )

    warnings: list[str] = []
    limitations: list[str] = [
        "MarketSkill contract does not distinguish required vs. preferred skills; "
        "coverage is computed across all eligible evaluated market skills."
    ]

    if sample_size == 0 or not skill_matches:
        warnings.append("Inadequate market data: cannot compute readiness score without market skills.")
        return ReadinessScoreResult(
            score=None,
            scoring_method=scoring_method,
            eligible_skill_count=0,
            matched_weight=0.0,
            total_weight=0.0,
            warnings=warnings,
            limitations=limitations,
        )

    if sample_size < cfg.min_sample_size:
        warnings.append(
            f"Inadequate market sample size ({sample_size} < {cfg.min_sample_size}); "
            "returning null readiness score."
        )
        return ReadinessScoreResult(
            score=None,
            scoring_method=scoring_method,
            eligible_skill_count=0,
            matched_weight=0.0,
            total_weight=0.0,
            warnings=warnings,
            limitations=limitations,
        )

    # Deduplicate market skill matches by canonical key so duplicate requirements
    # cannot inflate or skew the denominator.
    deduped: dict[str, dict[str, Any]] = {}
    duplicate_names: list[str] = []
    for item in skill_matches:
        item_dict = _to_dict(item)
        raw_name = str(
            item_dict.get("normalized_market_skill")
            or item_dict.get("market_skill")
            or ""
        )
        key = canonical_skill_key(raw_name)
        if not key:
            continue
        weight = _validate_weight(item_dict.get("demand_frequency", 0.0), raw_name)
        if key in deduped:
            duplicate_names.append(raw_name)
            # Keep the higher weight / stronger match if duplicated
            if weight > deduped[key]["weight"]:
                deduped[key]["weight"] = weight
            continue
        deduped[key] = {
            "name": raw_name,
            "weight": weight,
            "status": str(item_dict.get("status", "missing")),
            "origins": list(item_dict.get("student_evidence_origins", []) or []),
            "has_evidence": bool(item_dict.get("has_student_evidence", False)),
        }

    if duplicate_names:
        warnings.append(
            f"Deduplicated duplicate market skill requirements during scoring: {', '.join(duplicate_names)}."
        )

    eligible = [entry for entry in deduped.values() if entry["weight"] > 0.0]
    total_weight = sum(entry["weight"] for entry in eligible)

    if total_weight <= 0.0 or not eligible:
        warnings.append(
            "Zero total demand weight across evaluated market skills; returning null readiness score."
        )
        return ReadinessScoreResult(
            score=None,
            scoring_method=scoring_method,
            eligible_skill_count=0,
            matched_weight=0.0,
            total_weight=0.0,
            warnings=warnings,
            limitations=limitations,
        )

    matched_weight = 0.0
    for entry in eligible:
        status = entry["status"]
        origins = entry["origins"]
        if status == "matched":
            if "explicit" in origins:
                credit = 1.0
            elif origins == ["inferred"] or (origins and "explicit" not in origins):
                credit = cfg.inferred_skill_credit
            else:
                credit = cfg.unverified_skill_credit
        elif status == "partial":
            credit = cfg.partial_match_credit
        else:
            credit = 0.0

        matched_weight += entry["weight"] * credit

    raw_score = (matched_weight / total_weight) * 100.0
    bounded_score = round(max(0.0, min(100.0, raw_score)), 2)

    return ReadinessScoreResult(
        score=bounded_score,
        scoring_method=scoring_method,
        eligible_skill_count=len(eligible),
        matched_weight=round(matched_weight, 4),
        total_weight=round(total_weight, 4),
        warnings=warnings,
        limitations=limitations,
    )

