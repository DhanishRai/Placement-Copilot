"""Unit tests for the Member 3 Mentor Agent (mentor_agent.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.gap_agent import analyze_gaps  # noqa: E402
from app.agents.mentor_agent import build_roadmap  # noqa: E402

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_build_roadmap_structure_and_budget_from_synthetic_fixtures() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    gap_report = analyze_gaps(profile, market, enable_semantic=False)

    roadmap = build_roadmap(gap_report, available_hours_per_week=10)

    assert roadmap.student_id == "syn-student-001"
    assert roadmap.target_role == "Junior Data Analyst"
    assert roadmap.total_weeks == 8
    assert roadmap.available_hours_per_week == 10.0
    assert [w.week_number for w in roadmap.weeks] == list(range(1, 9))

    for week in roadmap.weeks:
        assert week.learning_objectives
        assert week.skills_to_learn
        assert week.practical_exercises
        assert week.measurable_milestones
        assert 0.0 <= week.estimated_hours <= 10.0
        # No fabricated URLs
        joined = " ".join(
            week.learning_objectives + week.practical_exercises + week.measurable_milestones
        ).lower()
        assert "http://" not in joined and "https://" not in joined

    # High-priority gap (Excel, freq 1.0) scheduled before medium-priority gap (Power BI, freq 0.5)
    assert roadmap.weeks[0].skills_to_learn == ["Excel"]
    assert roadmap.weeks[1].skills_to_learn == ["Power BI"]


def test_build_roadmap_schedules_prerequisites_before_advanced_topics() -> None:
    profile = {"student_id": "stu-p", "target_role": "ML Engineer", "skills": ["Basic Statistics"]}
    market = {
        "data_mode": "synthetic",
        "target_role": "ML Engineer",
        "sample_size": 4,
        "postings": [{"posting_id": "p1", "title": "ML Engineer", "skills": ["Python", "Machine Learning"]}],
        "market_skills": [
            {"skill_name": "Machine Learning", "posting_count": 4, "demand_frequency": 1.0, "evidence_posting_ids": ["p1"]},
            {"skill_name": "Python", "posting_count": 3, "demand_frequency": 0.75, "evidence_posting_ids": ["p1"]},
        ],
    }
    gap_report = analyze_gaps(profile, market, enable_semantic=False)
    roadmap = build_roadmap(gap_report, available_hours_per_week=8)

    week_by_skill = {}
    for w in roadmap.weeks[:6]:
        for s in w.skills_to_learn:
            week_by_skill.setdefault(s, w.week_number)

    assert week_by_skill["Python"] < week_by_skill["Machine Learning"]


def test_build_roadmap_no_gaps_and_insufficient_market_evidence() -> None:
    profile = {
        "student_id": "stu-ok",
        "target_role": "Data Analyst",
        "skills": ["Python", "SQL", "Excel", "Power BI"],
    }
    market = _load_fixture("synthetic_market_research.json")
    gap_report_no_gaps = analyze_gaps(profile, market, enable_semantic=False)
    roadmap_no_gaps = build_roadmap(gap_report_no_gaps, available_hours_per_week=6)

    assert len(roadmap_no_gaps.weeks) == 8
    assert any("no missing or partial skill gaps" in w.lower() for w in roadmap_no_gaps.warnings)

    empty_market = _load_fixture("synthetic_empty_market.json")
    gap_report_insufficient = analyze_gaps(profile, empty_market, enable_semantic=False)
    roadmap_insufficient = build_roadmap(gap_report_insufficient, available_hours_per_week=6)
    assert len(roadmap_insufficient.weeks) == 8
    assert any("insufficient" in w.lower() for w in roadmap_insufficient.warnings)


def test_build_roadmap_unavailable_and_very_limited_study_time() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    gap_report = analyze_gaps(profile, market, enable_semantic=False)

    # Study time unavailable -> must NOT silently invent hours
    roadmap_none = build_roadmap(gap_report, available_hours_per_week=None)
    assert roadmap_none.available_hours_per_week is None
    assert all(w.estimated_hours == 0.0 for w in roadmap_none.weeks)
    assert any("not provided" in w.lower() for w in roadmap_none.warnings)

    # Very limited study time (2.0 hrs/week) -> respects cap and warns
    roadmap_limited = build_roadmap(gap_report, available_hours_per_week=2.0)
    assert all(w.estimated_hours <= 2.0 for w in roadmap_limited.weeks)
    assert any("very limited study time" in w.lower() for w in roadmap_limited.warnings)

    with pytest.raises(ValueError):
        build_roadmap(gap_report, available_hours_per_week=-5)

