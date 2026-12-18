import json
from pathlib import Path

import pytest

from app.market.errors import UnsupportedMarketEvidenceError
from app.market.market_analyzer import aggregate_market_research, validate_analysis_batch
from app.schemas.job_posting import JobCollectionResult
from app.schemas.market_research import MarketResearchResult, PostingAnalysisBatch

FIXTURES = Path(__file__).parent / "fixtures"


def data(): return json.loads((FIXTURES / "synthetic_market_extractions.json").read_text(encoding="utf-8"))


def collection_and_batch():
    fixture = data()
    postings = fixture["postings"]
    collection = JobCollectionResult(target_role="Data Analyst", location="Bengaluru",
        retrieved_at="2026-01-10T08:00:00Z", data_mode="synthetic", postings=postings,
        warnings=["Synthetic fixture data; not live market postings."])
    return collection, PostingAnalysisBatch.model_validate({"analyses": fixture["analyses"]}, strict=True)


def test_exact_deterministic_frequencies_and_punctuation():
    collection, batch = collection_and_batch()
    result = aggregate_market_research(collection, batch)
    expected = MarketResearchResult.model_validate_json(
        (FIXTURES / "synthetic_market_research.json").read_text(encoding="utf-8"), strict=True)
    counts = {skill.name: (skill.posting_count, skill.demand_frequency) for skill in result.skills}
    assert counts["Python"] == (2, 0.5)
    assert counts["SQL"] == (2, 0.5)
    assert counts["Excel"] == (2, 0.5)
    assert counts["C++"] == (1, 0.25) and counts["C#"] == (1, 0.25)
    assert counts[".NET"] == (1, 0.25)
    assert counts["Java"] == (1, 0.25) and counts["JavaScript"] == (1, 0.25)
    assert result.sample_size == 4 and result.postings[-1].source_id == "synthetic-market-004"
    assert result.data_mode == "synthetic" and result.retrieved_at == collection.retrieved_at
    assert {skill.name: (skill.posting_count, skill.demand_frequency, skill.evidence_posting_ids)
            for skill in result.skills} == {
        skill.name: (skill.posting_count, skill.demand_frequency, skill.evidence_posting_ids)
        for skill in expected.skills
    }
    assert [(-s.posting_count, s.name.casefold(), s.name) for s in result.skills] == sorted(
        (-s.posting_count, s.name.casefold(), s.name) for s in result.skills)


@pytest.mark.parametrize("mutation,reason_code", [
    ("missing", "missing_posting_analysis"), ("duplicate", "duplicate_posting_analysis"),
    ("unknown", "unknown_posting_id"), ("cross_post", "cross_posting_evidence"),
    ("fake_evidence", "evidence_excerpt_not_in_description"),
    ("false_java", "negated_requirement"),
])
def test_incomplete_or_unsupported_model_evidence_rejected(mutation, reason_code):
    collection, batch = collection_and_batch()
    analyses = list(batch.analyses)
    if mutation == "missing": analyses.pop()
    elif mutation == "duplicate": analyses.append(analyses[0])
    elif mutation == "unknown": analyses[-1] = analyses[-1].model_copy(update={"posting_id": "ghost"})
    elif mutation == "cross_post":
        first = analyses[0]
        item = first.technical_skills[0].model_copy(update={"posting_id": "synthetic-market-002"})
        analyses[0] = first.model_copy(update={"technical_skills": [item, *first.technical_skills[1:]]})
    elif mutation == "fake_evidence":
        first = analyses[0]
        item = first.technical_skills[0].model_copy(update={"evidence": "Python expertise"})
        analyses[0] = first.model_copy(update={"technical_skills": [item, *first.technical_skills[1:]]})
    elif mutation == "false_java":
        first = analyses[2]
        from app.schemas.market_research import JobSkillEvidence
        item = JobSkillEvidence(posting_id=first.posting_id, name="SQL",
            evidence="No SQL experience required.", requirement="required")
        analyses[2] = first.model_copy(update={"technical_skills": [*first.technical_skills, item]})
    bad = PostingAnalysisBatch(analyses=analyses)
    with pytest.raises(UnsupportedMarketEvidenceError) as raised:
        validate_analysis_batch(collection, bad)
    assert raised.value.reason_code == reason_code
    assert raised.value.posting_id


def test_aliases_remain_separate_and_case_only_labels_merge_per_posting():
    collection, batch = collection_and_batch()
    first = batch.analyses[0]
    from app.schemas.market_research import JobSkillEvidence
    duplicate = JobSkillEvidence(posting_id=first.posting_id, name="PYTHON",
        evidence="Required: Python, SQL.", requirement="required")
    revised = first.model_copy(update={"technical_skills": [*first.technical_skills, duplicate]})
    revised_batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    result = aggregate_market_research(collection, revised_batch)
    assert next(s for s in result.skills if s.name.casefold() == "python").posting_count == 2
    # JS/JavaScript are deliberately not canonicalized by this phase.
    assert {s.name for s in result.skills} >= {"Java", "JavaScript"}


def test_required_and_preferred_same_skill_still_counts_once_per_posting():
    collection, batch = collection_and_batch()
    first_post = collection.postings[0].model_copy(update={
        "description": collection.postings[0].description + " Python is preferred."
    })
    collection = collection.model_copy(update={"postings": [first_post, *collection.postings[1:]]})
    first = batch.analyses[0]
    from app.schemas.market_research import JobSkillEvidence
    second_classification = JobSkillEvidence(posting_id=first.posting_id, name="Python",
        evidence="Python is preferred.", requirement="preferred")
    revised = first.model_copy(update={"technical_skills": [*first.technical_skills, second_classification]})
    batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    result = aggregate_market_research(collection, batch)
    assert next(s for s in result.skills if s.name.casefold() == "python").posting_count == 2


def test_sql_and_nosql_and_unmerged_semantic_aliases_remain_distinct():
    collection, batch = collection_and_batch()
    postings = list(collection.postings)
    analyses = list(batch.analyses)
    from app.schemas.market_research import JobSkillEvidence
    postings[0] = postings[0].model_copy(update={"description": postings[0].description + " ML is mentioned."})
    postings[1] = postings[1].model_copy(update={"description": postings[1].description + " Machine Learning is mentioned."})
    postings[3] = postings[3].model_copy(update={"description": postings[3].description + " NoSQL is mentioned."})
    first = analyses[0].model_copy(update={"technical_skills": [*analyses[0].technical_skills,
        JobSkillEvidence(posting_id=analyses[0].posting_id,name="ML",evidence="ML is mentioned.",requirement="unspecified")]})
    second = analyses[1].model_copy(update={"technical_skills": [*analyses[1].technical_skills,
        JobSkillEvidence(posting_id=analyses[1].posting_id,name="Machine Learning",evidence="Machine Learning is mentioned.",requirement="unspecified")]})
    fourth = analyses[3].model_copy(update={"technical_skills": [
        JobSkillEvidence(posting_id=analyses[3].posting_id,name="NoSQL",evidence="NoSQL is mentioned.",requirement="unspecified")]})
    collection = collection.model_copy(update={"postings": postings})
    batch = batch.model_copy(update={"analyses": [first, second, analyses[2], fourth]})
    names = {item.name for item in aggregate_market_research(collection, batch).skills}
    assert {"SQL", "NoSQL", "ML", "Machine Learning"} <= names


def test_punctuated_skill_label_requires_exact_supported_label():
    collection, batch = collection_and_batch()
    from app.schemas.market_research import JobSkillEvidence
    first = batch.analyses[0]
    source = collection.postings[0]
    excerpt = "C++ and C# are listed."
    collection = collection.model_copy(update={"postings": [
        source.model_copy(update={"description": source.description + " " + excerpt}),
        *collection.postings[1:],
    ]})
    bad = JobSkillEvidence(posting_id=first.posting_id, name="C", evidence=excerpt,
        requirement="unspecified")
    revised = first.model_copy(update={"technical_skills": [*first.technical_skills, bad]})
    batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    with pytest.raises(UnsupportedMarketEvidenceError) as raised:
        validate_analysis_batch(collection, batch)
    assert raised.value.reason_code == "skill_label_not_in_evidence"


@pytest.mark.parametrize("claimed,expected", [("required", "unspecified"), ("preferred", "unspecified")])
def test_unsupported_skill_classification_is_downgraded_and_warned(claimed, expected):
    collection, batch = collection_and_batch()
    from app.schemas.market_research import JobSkillEvidence
    first = batch.analyses[0]
    skill = JobSkillEvidence(posting_id=first.posting_id, name="Python", evidence="Python",
        requirement=claimed)
    revised = first.model_copy(update={"technical_skills": [skill, *first.technical_skills[1:]]})
    batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    report = aggregate_market_research(collection, batch)
    assert batch.analyses[0].technical_skills[0].requirement == claimed
    assert report.data_mode == "synthetic"
    assert any("classification" in warning.casefold() and "downgraded" in warning.casefold()
               for warning in report.warnings)
    assert next(item for item in validate_analysis_batch(collection, batch).analyses[first.posting_id].technical_skills
                if item.name == "Python").requirement == expected
    # The already-present Python mention counts once for this posting despite a duplicate label.
    assert next(item for item in report.skills if item.name.casefold() == "python").posting_count == 2


def test_fixture_required_and_preferred_classifications_remain_unchanged():
    collection, batch = collection_and_batch()
    validated = validate_analysis_batch(collection, batch)
    first = validated.analyses["synthetic-market-001"]
    assert next(item for item in first.technical_skills if item.name == "Python").requirement == "required"
    assert next(item for item in first.technical_skills if item.name == "Excel").requirement == "preferred"


def test_qualification_classification_and_experience_evidence_remain_strict():
    collection, batch = collection_and_batch()
    from app.schemas.market_research import JobRequirementEvidence
    first = batch.analyses[0]
    weak_qualification = JobRequirementEvidence(name="Bachelor's degree",
        evidence="Bachelor's degree", classification="required")
    revised = first.model_copy(update={"qualifications": [weak_qualification]})
    batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    with pytest.raises(UnsupportedMarketEvidenceError) as raised:
        validate_analysis_batch(collection, batch)
    assert raised.value.reason_code == "classification_lacks_required_evidence"

    # Start from the valid fixture again so the prior invalid qualification
    # cannot mask the experience-evidence condition under test.
    collection, batch = collection_and_batch()
    first = batch.analyses[0]
    fabricated_experience = JobRequirementEvidence(name="years experience",
        evidence="Five years experience required.", classification="required")
    revised = first.model_copy(update={"experience_requirements": [fabricated_experience]})
    batch = batch.model_copy(update={"analyses": [revised, *batch.analyses[1:]]})
    with pytest.raises(UnsupportedMarketEvidenceError) as raised:
        validate_analysis_batch(collection, batch)
    assert raised.value.reason_code == "requirement_excerpt_not_in_description"


def test_aggregation_preserves_skill_category_without_inflating_counts():
    collection, batch = collection_and_batch()
    first, second, third, fourth = batch.analyses
    # Python is technical in one posting and soft in another.
    first_python = first.technical_skills[0]
    first = first.model_copy(update={
        "technical_skills": first.technical_skills[1:],
        "soft_skills": [*first.soft_skills, first_python],
    })
    # SQL appears twice across categories in one posting. It counts once.
    sql = first.technical_skills[0]
    first = first.model_copy(update={"soft_skills": [*first.soft_skills, sql]})
    result = aggregate_market_research(collection, PostingAnalysisBatch(
        analyses=[first, second, third, fourth]))
    skills = {skill.name: skill for skill in result.skills}
    assert skills["Python"].category == "mixed"
    assert skills["communication skills"].category == "soft"
    assert skills["SQL"].category == "mixed"
    assert skills["SQL"].posting_count == 2
    assert skills["SQL"].demand_frequency == 0.5
    restored = MarketResearchResult.model_validate_json(result.model_dump_json(), strict=True)
    assert {s.name: s.category for s in restored.skills} == {
        name: skill.category for name, skill in skills.items()
    }


def test_new_aggregation_marks_technical_only_and_serializes_v02():
    collection, batch = collection_and_batch()
    result = aggregate_market_research(collection, batch)
    assert result.schema_version == "0.2"
    skills = {skill.name: skill for skill in result.skills}
    assert skills["SQL"].category == "technical"
    assert skills["communication skills"].category == "soft"
    assert skills["SQL"].evidence_posting_ids == [
        "synthetic-market-001", "synthetic-market-002"
    ]
