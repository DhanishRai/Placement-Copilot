import json
from pathlib import Path

import pytest

from app.schemas.market_research import MarketResearchResult
from app.schemas.student_profile import StudentProfile
from app.workflow.adapters import (
    adapt_market_result, adapt_student_profile, extract_resume_input,
    serialize_career_report, translate_provider_error,
)
from app.workflow.exceptions import InvalidStudentProfileError, MarketProviderFailureError

FIXTURES = Path(__file__).parent / "member2" / "fixtures"


def test_profile_adapter_limits_match_inputs_to_technical_skills():
    profile = StudentProfile.model_validate_json((FIXTURES / "synthetic_student_profile.json").read_text())
    adapted, original = adapt_student_profile(profile, "using Python and Pandas. Led a team of four developers.")
    assert adapted["skills"] == ["Python", "Pandas"]
    assert all(item["category"] == "technical" for item in adapted["skill_evidence"])
    assert "Leadership" not in adapted["skills"]
    assert original.soft_skills[0].name == "Leadership"
    assert adapted["source_profile"]["soft_skills"][0]["name"] == "Leadership"


def test_profile_adapter_rejects_invalid_contract_without_input_leak():
    with pytest.raises(InvalidStudentProfileError) as error:
        adapt_student_profile({"password": "never serialize"}, "")
    assert "never serialize" not in str(error.value)


def test_extraction_adapter_uses_immutable_bytes_and_filename():
    seen = []
    data = bytearray(b"fixture")
    text, metadata = extract_resume_input({"file_bytes": data, "filename": "sample.pdf"},
                                          lambda content, name: seen.append((content, name)) or "text")
    assert seen == [(b"fixture", "sample.pdf")]
    assert text == "text" and metadata["extracted"]


def test_market_legacy_defaults_unknown_and_adapter_excludes_it():
    raw = json.loads((FIXTURES / "synthetic_market_research.json").read_text())
    model = MarketResearchResult.model_validate(raw, strict=True)
    assert model.schema_version == "0.1"
    assert {item.category for item in model.skills} == {"unknown"}
    converted = adapt_market_result(model, "Data Analyst", "Bengaluru")
    assert converted["market_skills"] == []
    assert len(converted["all_market_skills"]) == len(model.skills)
    assert converted["technical_score_eligible"] is False


def test_market_rejects_wrong_role_and_preserves_empty_results():
    raw = json.loads((FIXTURES / "synthetic_market_research.json").read_text())
    raw["postings"], raw["skills"], raw["sample_size"] = [], [], 0
    raw["warnings"].append("No postings available.")
    empty = MarketResearchResult.model_validate(raw, strict=True)
    assert adapt_market_result(empty, "Data Analyst", "Bengaluru")["market_skills"] == []
    with pytest.raises(MarketProviderFailureError):
        adapt_market_result(empty, "Developer", "Bengaluru")


def test_provider_error_translation_does_not_expose_provider_message():
    error = translate_provider_error(RuntimeError("credential=private"), "market_research")
    assert isinstance(error, Exception)
    assert "private" not in str(error)


def test_async_agent_invocation_uses_active_event_loop():
    import asyncio
    from app.workflow.adapters import invoke_agent

    async def run():
        loop = asyncio.get_running_loop()
        async def provider():
            assert asyncio.get_running_loop() is loop
            return "ok"
        assert await invoke_agent(provider) == "ok"
    asyncio.run(run())


def test_async_agent_cancellation_propagates():
    import asyncio
    from app.workflow.adapters import invoke_agent

    async def run():
        started = asyncio.Event()
        async def provider():
            started.set()
            await asyncio.Event().wait()
        task = asyncio.create_task(invoke_agent(provider))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(run())


def _market_result(sample_size, category="technical"):
    postings = [
        {"source_id": f"synthetic-{i}", "source": "synthetic",
         "source_url": None, "title": "Data Analyst",
         "company": None, "location": None, "posted_at": None,
         "description": "Python SQL"}
        for i in range(sample_size)
    ]
    skills = []
    if sample_size:
        skills = [{
            "name": "Python", "category": category, "posting_count": sample_size,
            "demand_frequency": 1.0,
            "evidence_posting_ids": [item["source_id"] for item in postings],
        }]
    warnings = ["Synthetic fixture data."]
    if not sample_size:
        warnings.append("No postings available.")
    return MarketResearchResult.model_validate({
        "schema_version": "0.2", "target_role": "Data Analyst",
        "location": None, "retrieved_at": "2026-01-01T00:00:00Z",
        "data_mode": "synthetic", "postings": postings,
        "sample_size": sample_size, "skills": skills, "warnings": warnings,
    }, strict=True)


@pytest.mark.parametrize("size", [0, 4, 9, 10, 15])
def test_integrated_readiness_sample_threshold(size):
    from app.workflow.adapters import adapt_market_result
    converted = adapt_market_result(_market_result(size), "Data Analyst", None)
    assert converted["technical_score_eligible"] == (size >= 10 and size > 0)
    assert len(converted["market_skills"]) == (1 if size else 0)
    if size < 10:
        assert any("Insufficient evidence" in warning for warning in converted["warnings"])


@pytest.mark.parametrize("category", ["soft", "mixed", "unknown"])
def test_nontechnical_market_categories_are_retained_but_excluded(category):
    converted = adapt_market_result(_market_result(15, category), "Data Analyst", None)
    assert converted["market_skills"] == []
    assert converted["all_market_skills"][0]["category"] == category
    assert converted["technical_score_eligible"] is False


def test_category_survives_market_serialization_and_legacy_defaults_unknown():
    value = _market_result(1)
    restored = MarketResearchResult.model_validate_json(value.model_dump_json(), strict=True)
    assert restored.skills[0].category == "technical"
    legacy = value.model_dump(mode="json")
    legacy["schema_version"] = "0.1"
    legacy["skills"][0].pop("category")
    assert MarketResearchResult.model_validate(legacy, strict=True).skills[0].category == "unknown"


def test_async_workflow_uses_actual_graph_once_and_keeps_full_report(monkeypatch):
    import asyncio
    from threading import Event, Thread
    from app.agents.gap_agent import analyze_gaps
    from app.agents.mentor_agent import build_roadmap
    from app.schemas.student_profile import StudentProfile
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
    import app.resume.extractor as extractor_module
    import app.resume.preprocessor as preprocessor_module

    profile = StudentProfile.model_validate_json((FIXTURES / "synthetic_student_profile.json").read_text())
    extraction_calls = []
    preprocessing_calls = []
    monkeypatch.setattr(extractor_module, "extract_pdf_text", lambda data: "Python Pandas SQL")
    import app.resume.validator as validator_module
    monkeypatch.setattr(validator_module, "validate_resume", lambda data, name: extraction_calls.append((data, name)))
    original_preprocess = preprocessor_module.preprocess_resume_text
    def preprocess(text):
        preprocessing_calls.append(text)
        return original_preprocess(text)
    monkeypatch.setattr(preprocessor_module, "preprocess_resume_text", preprocess)
    orders = []

    async def execute(first):
        release = asyncio.Event()
        counts = {"profile": 0, "market": 0, "gap": 0, "mentor": 0}
        async def profiler(text):
            counts["profile"] += 1
            orders.append("profiler-start")
            if first == "market": await release.wait()
            return profile
        async def market(role, location):
            counts["market"] += 1
            orders.append("market-start")
            if first == "profiler": await release.wait()
            return _market_result(10)
        # Each provider signals completion so the other can proceed.
        p_done, m_done = asyncio.Event(), asyncio.Event()
        async def profile_ordered(text):
            counts["profile"] += 1
            if first == "market": await m_done.wait()
            p_done.set()
            return profile
        async def market_ordered(role, location):
            counts["market"] += 1
            if first == "profiler": await p_done.wait()
            m_done.set()
            return _market_result(10)
        def gap(*args, **kwargs):
            counts["gap"] += 1
            assert counts["profile"] == counts["market"] == 1
            return analyze_gaps(*args, **kwargs)
        def mentor(*args, **kwargs):
            counts["mentor"] += 1
            return build_roadmap(*args, **kwargs)
        deps = WorkflowDependencies(profile_resume=profile_ordered,
                                    research_market=market_ordered,
                                    analyze_gaps_fn=gap, build_roadmap_fn=mentor)
        report = await run_career_workflow_async(
            b"synthetic document bytes", "synthetic.pdf", "Data Analyst",
            allow_synthetic_data=True, dependencies=deps,
        )
        assert counts == {"profile": 1, "market": 1, "gap": 1, "mentor": 1}
        assert report.student_profile["soft_skills"][0]["name"] == "Leadership"
        assert report.market_research["sample_size"] == 10
        assert report.readiness_score is None or 0 <= report.readiness_score <= 100
        return report
    import asyncio
    results = asyncio.run(asyncio.gather(execute("profiler"), execute("market"))) if False else None
    async def both():
        return await asyncio.gather(execute("profiler"), execute("market"))
    reports = asyncio.run(both())
    assert len(extraction_calls) == 2
    assert len(preprocessing_calls) == 2
    assert all(report.target_role == "Data Analyst" for report in reports)


def test_serialization_preserves_report_payload_and_nullable_score():
    from dataclasses import replace
    from app.agents.gap_agent import SkillGapReport
    from app.agents.mentor_agent import LearningRoadmap, RoadmapWeek
    from app.workflow.state import CareerReport
    from app.workflow.adapters import serialize_career_report
    from app.agents.gap_agent import SkillMatch
    match = SkillMatch(market_skill="Python", normalized_market_skill="Python",
                       student_skill="Python", status="matched", match_method="exact",
                       similarity_score=None, rationale="Synthetic fixture match.",
                       priority="low", demand_frequency=1.0, posting_count=4,
                       evidence_posting_ids=["synthetic-1"],
                       student_evidence_origins=["explicit"], has_student_evidence=True)
    gap = SkillGapReport(student_id="synthetic", target_role="Data Analyst",
                         readiness_score=None, scoring_method="insufficient evidence",
                         sample_size=4, data_mode="synthetic", warnings=["synthetic"],
                         skill_matches=[match])
    roadmap = LearningRoadmap(target_role="Data Analyst",
                               weeks=[RoadmapWeek(week_number=i) for i in range(1, 9)],
                               student_id="synthetic", total_weeks=8,
                               available_hours_per_week=None)
    report = CareerReport(student_id="synthetic", target_role="Data Analyst",
                           target_location=None, readiness_score=None,
                           scoring_method=gap.scoring_method,
                           student_profile={"technical_skills": [{"name":"Python","origin":"explicit"}],
                                            "soft_skills":[{"name":"Leadership","origin":"inferred"}]},
                           market_research={"data_mode":"synthetic","sample_size":4,
                                            "retrieved_at":"2026-01-01T00:00:00Z",
                                            "source_metadata":{"source":"fixture"},
                                            "skills":[{"name":"Python","category":"technical"}],
                                            "postings":[{"source_id":"synthetic-1"}]},
                           gap_report=gap, roadmap=roadmap, warnings=["synthetic"],
                           data_mode="synthetic", generated_at="2026-01-01T00:00:00Z")
    payload = serialize_career_report(report)
    assert payload["readiness_score"] is None
    assert payload["market_research"]["source_metadata"]["source"] == "fixture"
    assert payload["market_research"]["postings"][0]["source_id"] == "synthetic-1"
    assert payload["market_research"]["sample_size"] == 4
    assert payload["market_research"]["retrieved_at"] == "2026-01-01T00:00:00Z"
    assert payload["market_research"]["data_mode"] == "synthetic"
    assert payload["market_research"]["skills"][0]["category"] == "technical"
    assert payload["student_profile"]["soft_skills"][0]["name"] == "Leadership"
    assert payload["gap_report"]["skill_matches"][0]["evidence_posting_ids"] == ["synthetic-1"]
    assert payload["gap_report"]["skill_matches"][0]["student_evidence_origins"] == ["explicit"]
    assert payload["warnings"] == ["synthetic"]
    assert len(payload["roadmap"]["weeks"]) == 8


@pytest.mark.parametrize("size,expected", [(0, None), (4, None), (9, None), (10, 100.0), (15, 100.0)])
def test_async_integrated_scoring_uses_sample_boundary(size, expected, monkeypatch):
    import asyncio
    import app.resume.extractor as extractor_module
    from app.schemas.student_profile import StudentProfile
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async

    monkeypatch.setattr(extractor_module, "extract_resume", lambda *_: "Python Pandas SQL")
    profile = StudentProfile.model_validate_json((FIXTURES / "synthetic_student_profile.json").read_text())
    market = _market_result(size)
    async def profiler(_):
        return profile
    async def researcher(*_):
        return market
    deps = __import__("app.workflow.graph", fromlist=["WorkflowDependencies"]).WorkflowDependencies(
        profile_resume=profiler, research_market=researcher)
    async def run():
        return await run_career_workflow_async(
            b"synthetic", "synthetic.pdf", "Data Analyst", allow_synthetic_data=True,
            dependencies=deps)
    report = asyncio.run(run())
    assert report.readiness_score == expected, (report.gap_report.warnings, report.gap_report.skill_matches)
    assert report.gap_report.readiness_score == expected


@pytest.mark.parametrize("category", ["soft", "mixed", "unknown"])
def test_integrated_scoring_excludes_nontechnical_market_weights(category, monkeypatch):
    import asyncio
    import app.resume.extractor as extractor_module
    from app.schemas.student_profile import StudentProfile
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async

    monkeypatch.setattr(extractor_module, "extract_resume", lambda *_: "Python Pandas SQL")
    profile = StudentProfile.model_validate_json((FIXTURES / "synthetic_student_profile.json").read_text())
    market = _market_result(15, category)
    deps = WorkflowDependencies(profile_resume=lambda _: _async_value(profile),
                                research_market=lambda *_: _async_value(market))
    report = asyncio.run(run_career_workflow_async(
        b"synthetic", "synthetic.pdf", "Data Analyst", allow_synthetic_data=True,
        dependencies=deps))
    assert report.readiness_score is None
    assert len(report.market_research["skills"]) == 1
    assert report.market_research["skills"][0]["category"] == category


async def _async_value(value):
    return value


def test_async_workflow_provider_failure_is_typed_and_does_not_run_graph(monkeypatch):
    import asyncio
    import app.resume.extractor as extractor_module
    from app.agents.errors import ProfilerRateLimitError
    from app.workflow.exceptions import MarketProviderFailureError
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
    monkeypatch.setattr(extractor_module, "extract_resume", lambda *_: "synthetic text")
    async def fail(_):
        raise ProfilerRateLimitError("private provider data")
    async def market(*_):
        return _market_result(10)
    with pytest.raises(MarketProviderFailureError) as error:
        asyncio.run(run_career_workflow_async(
            b"synthetic", "synthetic.pdf", "Data Analyst",
            dependencies=WorkflowDependencies(profile_resume=fail, research_market=market)))
    assert "private provider data" not in str(error.value)


def test_async_workflow_cancellation_does_not_return_report(monkeypatch):
    import asyncio
    import app.resume.extractor as extractor_module
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
    monkeypatch.setattr(extractor_module, "extract_resume", lambda *_: "synthetic text")
    async def blocked(*_):
        await asyncio.Event().wait()
    async def run():
        task = asyncio.create_task(run_career_workflow_async(
            b"synthetic", "synthetic.pdf", "Data Analyst",
            dependencies=WorkflowDependencies(profile_resume=blocked, research_market=blocked)))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(run())


def test_excluded_market_soft_weight_does_not_change_technical_score(monkeypatch):
    import asyncio
    import app.resume.extractor as extractor_module
    from app.schemas.student_profile import StudentProfile
    from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
    monkeypatch.setattr(extractor_module, "extract_resume", lambda *_: "Python Pandas SQL")
    profile = StudentProfile.model_validate_json((FIXTURES / "synthetic_student_profile.json").read_text())
    raw = _market_result(10).model_dump(mode="json")
    raw["skills"].append({
        "name": "Leadership", "category": "soft", "posting_count": 10,
        "demand_frequency": 1.0,
        "evidence_posting_ids": [item["source_id"] for item in raw["postings"]],
    })
    market = MarketResearchResult.model_validate(raw, strict=True)
    async def provider(value):
        return value
    deps = WorkflowDependencies(profile_resume=lambda _: provider(profile),
                                research_market=lambda *_: provider(market))
    report = asyncio.run(run_career_workflow_async(
        b"synthetic", "synthetic.pdf", "Data Analyst", allow_synthetic_data=True,
        dependencies=deps))
    assert report.readiness_score == 100.0
    assert {item["category"] for item in report.market_research["skills"]} == {"technical", "soft"}
