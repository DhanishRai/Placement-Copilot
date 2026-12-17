"""Temporary test-local structural checks for synthetic Member 3 input fixtures.

NOTE: Shared Pydantic models (SkillEvidence, Education, StudentProfile, JobPosting,
MarketSkill, MarketResearchResult) and DATA_CONTRACTS.md are not yet implemented or
approved in the repository. These checks are strictly test-local until Member 1 and
Member 2 approve and implement the canonical schemas in backend/app/schemas/.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

ALLOWED_SKILL_ORIGINS = {"explicit", "inferred"}


class ContractValidationError(ValueError):
    """Raised when a fixture fails test-local structural contract checks."""


def _load_fixture(filename: str) -> dict[str, Any]:
    path = FIXTURES_DIR / filename
    assert path.exists(), f"Missing fixture file: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def _require_fields(obj: dict[str, Any], fields: tuple[str, ...], context: str) -> None:
    if not isinstance(obj, dict):
        raise ContractValidationError(f"{context} must be a dict")
    missing = [f for f in fields if f not in obj]
    if missing:
        raise ContractValidationError(f"{context} missing required fields: {missing}")


def _require_str(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ContractValidationError(f"{field} must be a non-empty string")


def _require_synthetic(obj: dict[str, Any], context: str) -> None:
    if obj.get("data_mode") != "synthetic":
        raise ContractValidationError(f"{context}.data_mode must be 'synthetic'")


def validate_student_profile(data: dict[str, Any]) -> None:
    """Test-local structural validator for StudentProfile, Education, SkillEvidence."""
    _require_fields(
        data,
        (
            "data_mode",
            "student_id",
            "full_name",
            "target_role",
            "skills",
            "skill_evidence",
            "education",
            "projects",
        ),
        "StudentProfile",
    )
    _require_synthetic(data, "StudentProfile")
    _require_str(data["student_id"], "StudentProfile.student_id")
    _require_str(data["full_name"], "StudentProfile.full_name")
    _require_str(data["target_role"], "StudentProfile.target_role")

    for field in ("skills", "skill_evidence", "education", "projects"):
        if not isinstance(data[field], list):
            raise ContractValidationError(f"StudentProfile.{field} must be a list")

    for skill in data["skills"]:
        _require_str(skill, "StudentProfile.skills[]")

    for idx, ev in enumerate(data["skill_evidence"]):
        _require_fields(
            ev,
            ("skill_name", "origin", "source_section", "evidence_text", "confidence"),
            f"SkillEvidence[{idx}]",
        )
        _require_str(ev["skill_name"], f"SkillEvidence[{idx}].skill_name")
        if ev["origin"] not in ALLOWED_SKILL_ORIGINS:
            raise ContractValidationError(
                f"SkillEvidence[{idx}].origin must be one of {sorted(ALLOWED_SKILL_ORIGINS)}"
            )
        _require_str(ev["source_section"], f"SkillEvidence[{idx}].source_section")
        _require_str(ev["evidence_text"], f"SkillEvidence[{idx}].evidence_text")
        conf = ev["confidence"]
        if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not (0.0 <= conf <= 1.0):
            raise ContractValidationError(f"SkillEvidence[{idx}].confidence must be in [0.0, 1.0]")

    for idx, edu in enumerate(data["education"]):
        _require_fields(
            edu,
            ("institution", "degree", "field_of_study", "graduation_year"),
            f"Education[{idx}]",
        )
        _require_str(edu["institution"], f"Education[{idx}].institution")
        _require_str(edu["degree"], f"Education[{idx}].degree")
        _require_str(edu["field_of_study"], f"Education[{idx}].field_of_study")
        if not isinstance(edu["graduation_year"], int) or isinstance(edu["graduation_year"], bool):
            raise ContractValidationError(f"Education[{idx}].graduation_year must be an int")


def validate_market_research(data: dict[str, Any]) -> None:
    """Test-local structural validator for MarketResearchResult, JobPosting, MarketSkill."""
    _require_fields(
        data,
        (
            "data_mode",
            "target_role",
            "sample_size",
            "retrieved_at",
            "source_metadata",
            "postings",
            "market_skills",
        ),
        "MarketResearchResult",
    )
    _require_synthetic(data, "MarketResearchResult")
    _require_str(data["target_role"], "MarketResearchResult.target_role")

    sample_size = data["sample_size"]
    if not isinstance(sample_size, int) or isinstance(sample_size, bool) or sample_size < 0:
        raise ContractValidationError("MarketResearchResult.sample_size must be a non-negative int")

    try:
        datetime.fromisoformat(data["retrieved_at"].replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ContractValidationError("MarketResearchResult.retrieved_at must be valid ISO-8601") from exc

    if not isinstance(data["source_metadata"], dict) or data["source_metadata"].get("is_synthetic") is not True:
        raise ContractValidationError("MarketResearchResult.source_metadata.is_synthetic must be True")

    postings = data["postings"]
    market_skills = data["market_skills"]
    if not isinstance(postings, list) or not isinstance(market_skills, list):
        raise ContractValidationError("postings and market_skills must be lists")

    if sample_size != len(postings):
        raise ContractValidationError(
            f"sample_size ({sample_size}) does not match len(postings) ({len(postings)})"
        )

    posting_skills_by_id: dict[str, set[str]] = {}
    for idx, posting in enumerate(postings):
        _require_fields(
            posting,
            ("posting_id", "title", "company", "location", "skills", "data_mode"),
            f"JobPosting[{idx}]",
        )
        _require_synthetic(posting, f"JobPosting[{idx}]")
        _require_str(posting["posting_id"], f"JobPosting[{idx}].posting_id")
        _require_str(posting["title"], f"JobPosting[{idx}].title")
        _require_str(posting["company"], f"JobPosting[{idx}].company")
        _require_str(posting["location"], f"JobPosting[{idx}].location")
        if not isinstance(posting["skills"], list):
            raise ContractValidationError(f"JobPosting[{idx}].skills must be a list")
        for s in posting["skills"]:
            _require_str(s, f"JobPosting[{idx}].skills[]")
        posting_skills_by_id[posting["posting_id"]] = set(posting["skills"])

    if sample_size == 0 and market_skills:
        raise ContractValidationError("market_skills must be empty when sample_size is 0")

    for idx, ms in enumerate(market_skills):
        _require_fields(
            ms,
            ("skill_name", "posting_count", "demand_frequency", "evidence_posting_ids"),
            f"MarketSkill[{idx}]",
        )
        _require_str(ms["skill_name"], f"MarketSkill[{idx}].skill_name")
        count = ms["posting_count"]
        freq = ms["demand_frequency"]
        ev_ids = ms["evidence_posting_ids"]

        if not isinstance(count, int) or isinstance(count, bool) or count < 0 or count > sample_size:
            raise ContractValidationError(f"MarketSkill[{idx}].posting_count out of range")
        if not isinstance(freq, (int, float)) or isinstance(freq, bool) or not (0.0 <= freq <= 1.0):
            raise ContractValidationError(f"MarketSkill[{idx}].demand_frequency must be in [0.0, 1.0]")
        if sample_size > 0 and freq != pytest.approx(count / sample_size):
            raise ContractValidationError(
                f"MarketSkill[{idx}].demand_frequency ({freq}) != {count}/{sample_size}"
            )
        if not isinstance(ev_ids, list) or len(ev_ids) != count:
            raise ContractValidationError(
                f"MarketSkill[{idx}].evidence_posting_ids length must equal posting_count"
            )
        for pid in ev_ids:
            if pid not in posting_skills_by_id:
                raise ContractValidationError(
                    f"MarketSkill[{idx}] references unknown posting_id: {pid}"
                )
            if ms["skill_name"] not in posting_skills_by_id[pid]:
                raise ContractValidationError(
                    f"Posting {pid} does not contain skill {ms['skill_name']}"
                )


def test_synthetic_student_profile_valid() -> None:
    profile = _load_fixture("synthetic_student_profile.json")
    validate_student_profile(profile)

    assert profile["data_mode"] == "synthetic"
    assert set(profile["skills"]) == {"Python", "SQL", "Pandas"}
    origins = {ev["skill_name"]: ev["origin"] for ev in profile["skill_evidence"]}
    assert origins["Python"] == "explicit"
    assert origins["SQL"] == "explicit"
    assert origins["Pandas"] == "inferred"
    assert len(profile["education"]) == 1
    assert len(profile["projects"]) == 1


def test_synthetic_market_research_valid() -> None:
    market = _load_fixture("synthetic_market_research.json")
    validate_market_research(market)

    assert market["data_mode"] == "synthetic"
    assert market["sample_size"] == 2

    by_skill = {item["skill_name"]: item for item in market["market_skills"]}
    assert set(by_skill.keys()) == {"SQL", "Excel", "Python", "Power BI"}

    assert by_skill["SQL"]["posting_count"] == 2
    assert by_skill["SQL"]["demand_frequency"] == pytest.approx(1.0)
    assert by_skill["SQL"]["evidence_posting_ids"] == ["syn-post-001", "syn-post-002"]

    assert by_skill["Excel"]["posting_count"] == 2
    assert by_skill["Excel"]["demand_frequency"] == pytest.approx(1.0)
    assert by_skill["Excel"]["evidence_posting_ids"] == ["syn-post-001", "syn-post-002"]

    assert by_skill["Python"]["posting_count"] == 1
    assert by_skill["Python"]["demand_frequency"] == pytest.approx(0.5)
    assert by_skill["Python"]["evidence_posting_ids"] == ["syn-post-001"]

    assert by_skill["Power BI"]["posting_count"] == 1
    assert by_skill["Power BI"]["demand_frequency"] == pytest.approx(0.5)
    assert by_skill["Power BI"]["evidence_posting_ids"] == ["syn-post-002"]


def test_synthetic_empty_fixtures_valid() -> None:
    empty_profile = _load_fixture("synthetic_empty_profile.json")
    empty_market = _load_fixture("synthetic_empty_market.json")

    validate_student_profile(empty_profile)
    validate_market_research(empty_market)

    assert empty_profile["skills"] == []
    assert empty_profile["skill_evidence"] == []
    assert empty_market["sample_size"] == 0
    assert empty_market["postings"] == []
    assert empty_market["market_skills"] == []


def test_malformed_student_profile_rejected() -> None:
    base = _load_fixture("synthetic_student_profile.json")

    missing_field = copy.deepcopy(base)
    del missing_field["target_role"]
    with pytest.raises(ContractValidationError, match="missing required fields"):
        validate_student_profile(missing_field)

    bad_origin = copy.deepcopy(base)
    bad_origin["skill_evidence"][0]["origin"] = "guessed"
    with pytest.raises(ContractValidationError, match="origin"):
        validate_student_profile(bad_origin)

    non_synthetic = copy.deepcopy(base)
    non_synthetic["data_mode"] = "production"
    with pytest.raises(ContractValidationError, match="data_mode"):
        validate_student_profile(non_synthetic)


def test_malformed_market_research_rejected() -> None:
    base = _load_fixture("synthetic_market_research.json")

    bad_sample_size = copy.deepcopy(base)
    bad_sample_size["sample_size"] = 5
    with pytest.raises(ContractValidationError, match="sample_size"):
        validate_market_research(bad_sample_size)

    bad_frequency = copy.deepcopy(base)
    bad_frequency["market_skills"][0]["demand_frequency"] = 1.5
    with pytest.raises(ContractValidationError, match="demand_frequency"):
        validate_market_research(bad_frequency)

    dangling_ref = copy.deepcopy(base)
    dangling_ref["market_skills"][2]["evidence_posting_ids"] = ["syn-post-999"]
    with pytest.raises(ContractValidationError, match="unknown posting_id"):
        validate_market_research(dangling_ref)

