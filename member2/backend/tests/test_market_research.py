import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.market_research import (
    JobSkillEvidence, MarketResearchResult, MarketSkill,
)

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_market_research.json"


def result_data():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_valid_result_and_json_roundtrip():
    report = MarketResearchResult.model_validate(result_data(), strict=True)
    assert report.sample_size == len(report.postings) == 4
    restored = MarketResearchResult.model_validate_json(report.model_dump_json(), strict=True)
    assert restored.skills[0].demand_frequency == 0.5


def test_valid_market_skill():
    skill = MarketSkill(name="C++", posting_count=1, demand_frequency=0.25,
                        evidence_posting_ids=["synthetic-market-003"])
    assert skill.name == "C++"


def test_missing_required_field_rejected():
    data = result_data(); data.pop("skills")
    with pytest.raises(ValidationError): MarketResearchResult.model_validate(data, strict=True)


@pytest.mark.parametrize("change", [
    {"schema_version": "2"}, {"data_mode": "unknown"}, {"schema_version": None},
    {"sample_size": 3}, {"target_role": ""}, {"retrieved_at": "yesterday"},
    {"retrieved_at": "2026-01-10T08:00:00+02:00"}, {"unexpected": True},
    {"sample_size": "4"},
])
def test_invalid_result_fields(change):
    data = result_data(); data.update(change)
    with pytest.raises(ValidationError): MarketResearchResult.model_validate(data, strict=True)


@pytest.mark.parametrize("change", [
    {"name": " "}, {"posting_count": 0}, {"posting_count": -1},
    {"posting_count": 2}, {"demand_frequency": -0.1}, {"demand_frequency": 1.1},
    {"demand_frequency": float("inf")}, {"evidence_posting_ids": ["a", "a"]},
    {"unexpected": "field"},
])
def test_invalid_market_skill(change):
    data = dict(name="Python", posting_count=1, demand_frequency=0.5, evidence_posting_ids=["a"])
    data.update(change)
    with pytest.raises(ValidationError): MarketSkill.model_validate(data, strict=True)


@pytest.mark.parametrize("mutation", ["frequency", "unknown_evidence", "duplicate_evidence",
    "duplicate_posting", "duplicate_skill", "zero_sample_skill"])
def test_report_cross_field_invariants(mutation):
    data = result_data()
    if mutation == "frequency": data["skills"][0]["demand_frequency"] = 0.4
    elif mutation == "unknown_evidence": data["skills"][0]["evidence_posting_ids"] = ["ghost-1", "ghost-2"]
    elif mutation == "duplicate_evidence": data["skills"][0]["evidence_posting_ids"] = ["synthetic-market-001"] * 2
    elif mutation == "duplicate_posting": data["postings"].append(data["postings"][0])
    elif mutation == "duplicate_skill": data["skills"].append(dict(data["skills"][0], name="EXCEL"))
    elif mutation == "zero_sample_skill":
        data["postings"] = []; data["sample_size"] = 0
    with pytest.raises(ValidationError): MarketResearchResult.model_validate(data, strict=True)


def test_zero_sample_requires_warning_and_empty_skills():
    data = result_data(); data.update(postings=[], sample_size=0, skills=[],
                                      warnings=[
                                          "Synthetic test data; not live job postings.",
                                          "No usable job postings were available.",
                                      ])
    assert MarketResearchResult.model_validate(data, strict=True).sample_size == 0

    data["warnings"] = ["Synthetic test data; not live job postings."]
    with pytest.raises(ValidationError, match="zero-sample reports require an explanatory warning"):
        MarketResearchResult.model_validate(data, strict=True)

    data["warnings"] = ["No usable job postings were available."]
    with pytest.raises(ValidationError, match="synthetic reports must be identified in warnings"):
        MarketResearchResult.model_validate(data, strict=True)


def test_internal_evidence_classification_is_bounded():
    assert JobSkillEvidence(posting_id="p1", name="SQL", evidence="SQL preferred",
                            requirement="preferred").requirement == "preferred"
    with pytest.raises(ValidationError):
        JobSkillEvidence(posting_id="p1", name="SQL", evidence="SQL preferred", requirement="mandatory")
