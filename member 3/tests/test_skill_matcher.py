"""Unit tests for Member 3 skill normalization and exact matching baseline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.skill_matcher import (  # noqa: E402
    canonical_skill_key,
    deduplicate_skills,
    match_profile_to_market,
    match_skills,
    normalize_skill,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("python", "Python"),
        ("PYTHON", "Python"),
        ("pYtHoN", "Python"),
        ("sql", "SQL"),
        ("Sql", "SQL"),
        ("javascript", "JavaScript"),
        ("JAVASCRIPT", "JavaScript"),
        ("power bi", "Power BI"),
        ("POWER BI", "Power BI"),
    ],
)
def test_normalization_capitalization(raw: str, expected: str) -> None:
    assert normalize_skill(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Python  ", "Python"),
        ("\tSQL\n", "SQL"),
        ("React   Native", "React Native"),
        ("  Scikit   Learn  ", "scikit-learn"),
        ("  Node   JS  ", "Node.js"),
        ("   ", ""),
        ("", ""),
    ],
)
def test_normalization_whitespace(raw: str, expected: str) -> None:
    assert normalize_skill(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("JS", "JavaScript"),
        ("TS", "TypeScript"),
        ("Py", "Python"),
        ("Postgres", "PostgreSQL"),
        ("React.js", "React"),
        ("NodeJS", "Node.js"),
        ("Scikit Learn", "scikit-learn"),
        ("sklearn", "scikit-learn"),
        ("PowerBI", "Power BI"),
    ],
)
def test_normalization_aliases(raw: str, expected: str) -> None:
    assert normalize_skill(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("C++", "C++"),
        ("  c++ ", "C++"),
        ("cpp", "C++"),
        ("C#", "C#"),
        (" c# ", "C#"),
        ("csharp", "C#"),
        (".NET", ".NET"),
        (".net", ".NET"),
        ("dotnet", ".NET"),
        ("ASP.NET", "ASP.NET"),
    ],
)
def test_meaningful_punctuation_preserved(raw: str, expected: str) -> None:
    assert normalize_skill(raw) == expected


@pytest.mark.parametrize(
    ("skill_a", "skill_b"),
    [
        ("Java", "JavaScript"),
        ("C", "C++"),
        ("C++", "C#"),
        ("C", "C#"),
        ("SQL", "MySQL"),
        ("SQL", "PostgreSQL"),
        ("React", "React Native"),
    ],
)
def test_distinct_technologies_remain_distinct(skill_a: str, skill_b: str) -> None:
    assert canonical_skill_key(skill_a) != canonical_skill_key(skill_b)
    assert normalize_skill(skill_a) != normalize_skill(skill_b)


def test_deduplicate_equivalent_skills_preserves_names_and_evidence() -> None:
    skills = ["JS", "JavaScript", "  js ", "Py", "Python", "C++", "cpp"]
    evidence = [
        {"skill_name": "JS", "origin": "explicit", "source_section": "skills", "confidence": 1.0},
        {"skill_name": "JavaScript", "origin": "inferred", "source_section": "projects", "confidence": 0.9},
        {"skill_name": "Py", "origin": "explicit", "source_section": "skills", "confidence": 1.0},
    ]

    deduped = deduplicate_skills(skills, evidence)
    assert [d.canonical_name for d in deduped] == ["JavaScript", "Python", "C++"]

    js_item = deduped[0]
    assert js_item.original_names == ["JS", "JavaScript", "  js "]
    assert len(js_item.evidence) == 2
    assert {e["origin"] for e in js_item.evidence} == {"explicit", "inferred"}

    py_item = deduped[1]
    assert py_item.original_names == ["Py", "Python"]
    assert len(py_item.evidence) == 1

    cpp_item = deduped[2]
    assert cpp_item.original_names == ["C++", "cpp"]
    assert cpp_item.evidence == []


def test_exact_matching_preserves_originals_and_evidence() -> None:
    student_skills = ["Py", "Postgres", "React.js", "Java"]
    student_evidence = [
        {"skill_name": "Py", "origin": "explicit", "source_section": "skills", "confidence": 1.0},
        {"skill_name": "React.js", "origin": "inferred", "source_section": "projects", "confidence": 0.85},
    ]
    market_skills = [
        {
            "skill_name": "Python",
            "posting_count": 2,
            "demand_frequency": 1.0,
            "evidence_posting_ids": ["p1", "p2"],
        },
        {
            "skill_name": "PostgreSQL",
            "posting_count": 1,
            "demand_frequency": 0.5,
            "evidence_posting_ids": ["p1"],
        },
        {
            "skill_name": "JavaScript",
            "posting_count": 2,
            "demand_frequency": 1.0,
            "evidence_posting_ids": ["p1", "p2"],
        },
        {
            "skill_name": "React",
            "posting_count": 1,
            "demand_frequency": 0.5,
            "evidence_posting_ids": ["p2"],
        },
    ]

    summary = match_skills(student_skills, market_skills, student_evidence)
    assert summary.total_market_skills == 4
    assert summary.matched_count == 3
    assert summary.missing_count == 1

    matched_names = {m.canonical_name: m for m in summary.matched_skills}
    assert set(matched_names.keys()) == {"Python", "PostgreSQL", "React"}
    assert matched_names["Python"].student_original_names == ["Py"]
    assert matched_names["Python"].market_original_names == ["Python"]
    assert len(matched_names["Python"].student_evidence) == 1
    assert matched_names["Python"].evidence_posting_ids == ["p1", "p2"]

    # Java must NOT match JavaScript
    assert [m.canonical_name for m in summary.missing_skills] == ["JavaScript"]
    assert [u.canonical_name for u in summary.unmatched_student_skills] == ["Java"]


def test_match_with_synthetic_fixtures() -> None:
    profile = json.loads((FIXTURES_DIR / "synthetic_student_profile.json").read_text(encoding="utf-8"))
    market = json.loads((FIXTURES_DIR / "synthetic_market_research.json").read_text(encoding="utf-8"))

    summary = match_profile_to_market(profile, market)
    assert summary.total_market_skills == 4
    assert summary.matched_count == 2
    assert summary.missing_count == 2
    assert {m.canonical_name for m in summary.matched_skills} == {"SQL", "Python"}
    assert {m.canonical_name for m in summary.missing_skills} == {"Excel", "Power BI"}
    assert [u.canonical_name for u in summary.unmatched_student_skills] == ["Pandas"]


def test_empty_and_invalid_inputs() -> None:
    empty_dedup = deduplicate_skills(["", "   ", "\t"])
    assert empty_dedup == []
    assert deduplicate_skills([]) == []

    empty_summary = match_skills([], [])
    assert empty_summary.total_market_skills == 0
    assert empty_summary.matched_count == 0
    assert empty_summary.missing_count == 0

    with pytest.raises(TypeError):
        normalize_skill(None)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        normalize_skill(123)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        deduplicate_skills("Python")  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        match_skills("Python", [])  # type: ignore[arg-type]

