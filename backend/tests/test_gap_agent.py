"""Unit tests for the Member 3 Gap Analysis Agent (gap_agent.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.gap_agent import SCORING_METHOD_PENDING, analyze_gaps  # noqa: E402
from app.intelligence.skill_matcher import SemanticSkillMatcher  # noqa: E402
from tests.test_skill_matcher_semantic import _build_eval_fake_model  # noqa: E402

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_analyze_gaps_with_synthetic_fixtures() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")

    fake_matcher = SemanticSkillMatcher(model_loader=lambda _: _build_eval_fake_model())
    report = analyze_gaps(profile, market, semantic_matcher=fake_matcher)

    assert report.student_id == "syn-student-001"
    assert report.target_role == "Junior Data Analyst"
    assert report.readiness_score is None
    assert report.scoring_method == SCORING_METHOD_PENDING
    assert report.data_mode == "synthetic"
    assert report.sample_size == 2
    assert any("synthetic" in w.lower() for w in report.warnings)

    matched_names = {m.normalized_market_skill for m in report.matched_skills}
    missing_names = {m.normalized_market_skill for m in report.missing_skills}
    assert matched_names == {"SQL", "Python"}
    assert missing_names == {"Excel", "Power BI"}
    assert report.partial_skills == []

    by_skill = {m.normalized_market_skill: m for m in report.skill_matches}
    assert by_skill["SQL"].match_method == "exact"
    assert by_skill["SQL"].priority == "low"
    assert by_skill["SQL"].evidence_posting_ids == ["syn-post-001", "syn-post-002"]
    assert by_skill["SQL"].student_evidence_origins == ["explicit"]
    assert "not verified proficiency" in by_skill["SQL"].rationale

    assert by_skill["Excel"].priority == "high"  # demand_frequency == 1.0
    assert by_skill["Power BI"].priority == "medium"  # demand_frequency == 0.5


def test_analyze_gaps_matched_partial_and_missing_with_semantic() -> None:
    profile = {
        "student_id": "stu-1",
        "target_role": "ML Engineer",
        "data_mode": "synthetic",
        "skills": ["SQL", "Data Visualization", "PyTorch", "PyTorch"],
        "skill_evidence": [
            {"skill_name": "Data Visualization", "origin": "inferred", "source_section": "projects", "confidence": 0.8},
        ],
    }
    market = {
        "data_mode": "synthetic",
        "target_role": "ML Engineer",
        "sample_size": 4,
        "warnings": ["Upstream market warning preserved"],
        "source_metadata": {"source": "synthetic_fixture"},
        "market_skills": [
            {"skill_name": "SQL", "posting_count": 4, "demand_frequency": 1.0, "evidence_posting_ids": ["p1", "p2", "p3", "p4"]},
            {"skill_name": "Data Visualisation", "posting_count": 2, "demand_frequency": 0.5, "evidence_posting_ids": ["p1", "p2"]},
            {"skill_name": "TensorFlow", "posting_count": 3, "demand_frequency": 0.75, "evidence_posting_ids": ["p1", "p2", "p3"]},
            {"skill_name": "Kubernetes", "posting_count": 1, "demand_frequency": 0.25, "evidence_posting_ids": ["p4"]},
        ],
    }

    fake_matcher = SemanticSkillMatcher(
        confirmed_threshold=0.85,
        related_threshold=0.60,
        model_loader=lambda _: _build_eval_fake_model(),
    )
    report = analyze_gaps(profile, market, semantic_matcher=fake_matcher)

    assert "Upstream market warning preserved" in report.warnings
    assert any("Missing skill_evidence" in w and "SQL" in w for w in report.warnings)

    matched = {m.normalized_market_skill: m for m in report.matched_skills}
    partial = {m.normalized_market_skill: m for m in report.partial_skills}
    missing = {m.normalized_market_skill: m for m in report.missing_skills}

    assert set(matched.keys()) == {"SQL", "Data Visualisation"}
    assert matched["SQL"].match_method == "exact"
    assert matched["SQL"].has_student_evidence is False
    assert matched["Data Visualisation"].match_method == "semantic"
    assert matched["Data Visualisation"].similarity_score >= 0.85
    assert matched["Data Visualisation"].student_evidence_origins == ["inferred"]

    assert set(partial.keys()) == {"TensorFlow"}
    assert partial["TensorFlow"].match_method == "semantic"
    assert partial["TensorFlow"].student_skill == "PyTorch"
    assert partial["TensorFlow"].priority == "high"

    assert set(missing.keys()) == {"Kubernetes"}
    assert missing["Kubernetes"].priority == "low"


def test_analyze_gaps_empty_profile_and_empty_market() -> None:
    empty_profile = _load_fixture("synthetic_empty_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    empty_market = _load_fixture("synthetic_empty_market.json")

    report_empty_stu = analyze_gaps(empty_profile, market, enable_semantic=False)
    assert report_empty_stu.matched_skills == []
    assert report_empty_stu.partial_skills == []
    assert len(report_empty_stu.missing_skills) == 4
    assert any("no skills" in w.lower() for w in report_empty_stu.warnings)

    report_empty_mkt = analyze_gaps(empty_profile, empty_market, enable_semantic=False)
    assert report_empty_mkt.skill_matches == []
    assert report_empty_mkt.sample_size == 0
    assert any("no postings" in w.lower() for w in report_empty_mkt.warnings)


def test_analyze_gaps_invalid_upstream_data() -> None:
    valid_market = _load_fixture("synthetic_market_research.json")
    valid_profile = _load_fixture("synthetic_student_profile.json")

    with pytest.raises(ValueError):
        analyze_gaps(None, valid_market)

    with pytest.raises(ValueError):
        analyze_gaps(valid_profile, None)

    with pytest.raises(ValueError, match="skills"):
        analyze_gaps({"skills": "Python"}, valid_market)

    with pytest.raises(ValueError, match="sample_size"):
        analyze_gaps(valid_profile, {"market_skills": [], "sample_size": -1})

