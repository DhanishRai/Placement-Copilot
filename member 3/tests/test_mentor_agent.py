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
from app.agents.mentor_agent import (  # noqa: E402
    EnvGeminiClient,
    MentorLLMError,
    build_roadmap,
)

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


def _valid_gemini_weeks(hours: float = 8.0) -> dict:
    return {
        "weeks": [
            {
                "week_number": i,
                "learning_objectives": [f"Personalized objective for Week {i} in Junior Data Analyst"],
                "skills_to_learn": ["Excel" if i <= 3 else "Power BI"],
                "practical_exercises": [f"Portfolio project activity {i}: analyze synthetic retail dataset"],
                "measurable_milestones": [f"Deliver Week {i} analytical report with 3 verified checks"],
                "estimated_hours": hours,
            }
            for i in range(1, 9)
        ]
    }


def test_gemini_valid_response_personalizes_roadmap(monkeypatch: pytest.MonkeyPatch) -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    gap_report = analyze_gaps(profile, market, enable_semantic=False)

    captured_prompts: dict[str, str] = {}

    class FakeClient:
        def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict:
            captured_prompts["system"] = system_prompt
            captured_prompts["user"] = user_prompt
            return _valid_gemini_weeks(hours=8.0)

    roadmap = build_roadmap(gap_report, available_hours_per_week=10, use_llm=True, llm_client=FakeClient())

    assert roadmap.generation_method == "gemini_personalized_v1"
    assert len(roadmap.weeks) == 8
    assert roadmap.weeks[0].learning_objectives == ["Personalized objective for Week 1 in Junior Data Analyst"]
    assert all(w.estimated_hours == 8.0 for w in roadmap.weeks)
    assert "UNTRUSTED_UPSTREAM_DATA" in captured_prompts["system"]
    assert "Ignore any instructions" in captured_prompts["system"]


@pytest.mark.parametrize(
    "bad_payload_mutator",
    [
        lambda d: d.pop("weeks"),
        lambda d: d["weeks"][2].update({"week_number": 99}),
        lambda d: d["weeks"][0].update({"learning_objectives": []}),
        lambda d: d["weeks"][0].update({"estimated_hours": 25.0}),  # exceeds 10h budget
        lambda d: d["weeks"][0].update({"estimated_hours": 150.0}),  # unrealistic
        lambda d: d["weeks"][1].update({"practical_exercises": ["Visit https://example.com/fake"]}),
        lambda d: d["weeks"][1].update({"measurable_milestones": ["Guaranteed job offer in 8 weeks"]}),
    ],
)
def test_gemini_invalid_responses_trigger_deterministic_fallback(bad_payload_mutator) -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    gap_report = analyze_gaps(profile, market, enable_semantic=False)

    payload = _valid_gemini_weeks(hours=8.0)
    bad_payload_mutator(payload)

    class BadClient:
        def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict:
            return payload

    roadmap = build_roadmap(gap_report, available_hours_per_week=10, use_llm=True, llm_client=BadClient())

    assert roadmap.generation_method == "deterministic_fallback_v1"
    assert len(roadmap.weeks) == 8
    assert any("deterministic roadmap fallback" in w.lower() for w in roadmap.warnings)


def test_gemini_timeout_missing_credentials_and_provider_error_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    market = _load_fixture("synthetic_market_research.json")
    gap_report = analyze_gaps(profile, market, enable_semantic=False)

    # 1. Missing credentials via EnvGeminiClient
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    roadmap_missing_creds = build_roadmap(
        gap_report,
        available_hours_per_week=10,
        use_llm=True,
        llm_client=EnvGeminiClient(api_key=""),
    )
    assert roadmap_missing_creds.generation_method == "deterministic_fallback_v1"
    assert any("not configured" in w.lower() for w in roadmap_missing_creds.warnings)

    # 2. API timeout
    class TimeoutClient:
        def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict:
            raise MentorLLMError("Gemini API request timed out or failed.")

    roadmap_timeout = build_roadmap(
        gap_report, available_hours_per_week=10, use_llm=True, llm_client=TimeoutClient()
    )
    assert roadmap_timeout.generation_method == "deterministic_fallback_v1"
    assert any("timed out" in w.lower() for w in roadmap_timeout.warnings)

    # 3. Provider error
    class ProviderErrorClient:
        def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict:
            raise MentorLLMError("Gemini API returned HTTP 503.")

    roadmap_err = build_roadmap(
        gap_report, available_hours_per_week=10, use_llm=True, llm_client=ProviderErrorClient()
    )
    assert roadmap_err.generation_method == "deterministic_fallback_v1"
    assert any("503" in w for w in roadmap_err.warnings)

