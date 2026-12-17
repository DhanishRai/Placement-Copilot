"""Unit tests for career readiness scoring (readiness_score.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.gap_agent import analyze_gaps  # noqa: E402
from app.intelligence.readiness_score import (  # noqa: E402
    ReadinessScoringConfig,
    calculate_readiness_score,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_all_skills_matched_scores_100() -> None:
    matches = [
        {"market_skill": "Python", "demand_frequency": 1.0, "status": "matched", "student_evidence_origins": ["explicit"]},
        {"market_skill": "SQL", "demand_frequency": 0.5, "status": "matched", "student_evidence_origins": ["explicit"]},
    ]
    res = calculate_readiness_score(matches, sample_size=2)
    assert res.score == 100.0
    assert res.eligible_skill_count == 2
    assert res.matched_weight == pytest.approx(1.5)
    assert res.total_weight == pytest.approx(1.5)


def test_no_skills_matched_scores_0() -> None:
    matches = [
        {"market_skill": "Python", "demand_frequency": 1.0, "status": "missing"},
        {"market_skill": "SQL", "demand_frequency": 0.5, "status": "missing"},
    ]
    res = calculate_readiness_score(matches, sample_size=2)
    assert res.score == 0.0
    assert res.matched_weight == 0.0
    assert res.total_weight == pytest.approx(1.5)


def test_partial_and_inferred_baseline_and_configurable_credit() -> None:
    matches = [
        {"market_skill": "Python", "demand_frequency": 1.0, "status": "matched", "student_evidence_origins": ["explicit"]},
        {"market_skill": "Pandas", "demand_frequency": 0.5, "status": "matched", "student_evidence_origins": ["inferred"]},
        {"market_skill": "TensorFlow", "demand_frequency": 0.5, "status": "partial", "student_evidence_origins": ["explicit"]},
    ]

    # Baseline gives 0 credit to partial matches and inferred-only skills: 1.0 / 2.0 = 50.0
    baseline = calculate_readiness_score(matches, sample_size=4)
    assert baseline.score == 50.0

    # With configurable partial & inferred credits: (1.0 + 0.5*0.5 + 0.5*0.4) / 2.0 = 72.5
    custom = calculate_readiness_score(
        matches,
        sample_size=4,
        config=ReadinessScoringConfig(partial_match_credit=0.4, inferred_skill_credit=0.5),
    )
    assert custom.score == 72.5


def test_zero_denominator_empty_market_and_inadequate_sample_size_return_null() -> None:
    empty_res = calculate_readiness_score([], sample_size=0)
    assert empty_res.score is None

    zero_denom = calculate_readiness_score(
        [{"market_skill": "Python", "demand_frequency": 0.0, "status": "matched"}],
        sample_size=2,
    )
    assert zero_denom.score is None
    assert any("zero total demand weight" in w.lower() for w in zero_denom.warnings)

    inadequate = calculate_readiness_score(
        [{"market_skill": "Python", "demand_frequency": 1.0, "status": "matched"}],
        sample_size=2,
        config=ReadinessScoringConfig(min_sample_size=5),
    )
    assert inadequate.score is None
    assert any("inadequate market sample size" in w.lower() for w in inadequate.warnings)


def test_duplicate_requirements_and_invalid_weights() -> None:
    dups = [
        {"market_skill": "Py", "demand_frequency": 0.5, "status": "matched", "student_evidence_origins": ["explicit"]},
        {"market_skill": "Python", "demand_frequency": 0.5, "status": "matched", "student_evidence_origins": ["explicit"]},
        {"market_skill": "SQL", "demand_frequency": 0.5, "status": "missing"},
    ]
    res = calculate_readiness_score(dups, sample_size=2)
    assert res.eligible_skill_count == 2
    assert res.score == 50.0
    assert any("deduplicated" in w.lower() for w in res.warnings)

    with pytest.raises(ValueError, match="demand_frequency"):
        calculate_readiness_score(
            [{"market_skill": "Python", "demand_frequency": 1.5, "status": "matched"}],
            sample_size=2,
        )

    with pytest.raises(ValueError, match="demand_frequency"):
        calculate_readiness_score(
            [{"market_skill": "Python", "demand_frequency": -0.1, "status": "matched"}],
            sample_size=2,
        )


def test_gap_agent_integration_synthetic_and_repeatability() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    empty_profile = _load_fixture("synthetic_empty_profile.json")
    empty_market = _load_fixture("synthetic_empty_market.json")

    r1 = analyze_gaps(profile, market, enable_semantic=False)
    r2 = analyze_gaps(profile, market, enable_semantic=False)
    assert r1.readiness_score == r2.readiness_score == 50.0
    assert "not placement probability" in r1.scoring_method.lower()

    # Incomplete student profile (0 skills) against valid market -> 0.0 score + warning
    r_empty_stu = analyze_gaps(empty_profile, market, enable_semantic=False)
    assert r_empty_stu.readiness_score == 0.0

    # Empty market -> None score
    r_empty_mkt = analyze_gaps(profile, empty_market, enable_semantic=False)
    assert r_empty_mkt.readiness_score is None

