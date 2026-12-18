"""Offline regressions for explicit role/city equivalences and grounded extraction."""

import asyncio
from datetime import datetime, timezone
from io import BytesIO

from docx import Document

from app.agents.market_agent import MarketAnalysisConfig, MarketResearchAgent
from app.market.job_filter import filter_postings
from app.market.job_provider import collect_jobs
from app.market.deterministic_analyzer import analyze_deterministically
from app.market.job_cache import JobCache
from app.schemas.job_posting import JobCollectionResult, JobPosting
from app.schemas.student_profile import StudentProfile, SkillEvidence
from app.workflow.graph import WorkflowDependencies, run_career_workflow_async


def posting(index, title="Machine Learning Engineer", location="Bengaluru, Karnataka, India",
            description="Python and SQL are required. Docker is preferred."):
    return JobPosting(source_id=f"fictional-{index}", source="fixture", source_url=None,
                      title=title, company="Fictional Employer", location=location,
                      posted_at=None, description=description)


def collection(postings):
    return JobCollectionResult(target_role="AIML Engineer", location="Banglore",
                               retrieved_at=datetime.now(timezone.utc).isoformat(),
                               data_mode="live", postings=postings, warnings=[])


def test_ai_role_and_bengaluru_aliases_are_narrow():
    jobs = [posting(1, title="AI/ML Engineer", location="Bangalore, India"),
            posting(2, title="AI Engineer", location="Bengaluru, India"),
            posting(3, title="Artificial Intelligence Engineer", location="Banglore, India"),
            posting(4, title="AI Engineer", location="Pune, India"),
            posting(5, title="Senior Machine Learning Engineer"),
            posting(6, title="Data Engineer"),
            posting(7, location="Bengaluru, Canada")]
    kept, rejected = filter_postings(jobs, "AIML Engineer", "Banglore")
    assert [item.source_id for item in kept] == ["fictional-1", "fictional-2", "fictional-3"]
    assert rejected == 4


def test_original_query_is_preserved_and_normalized_search_is_traceable():
    class Provider:
        identity, country, language, max_pages = "fixture", "in", "en", 1
        calls = []

        async def search(self, role, location):
            self.calls.append((role, location))
            return [posting(1)], []

    provider = Provider()
    result = asyncio.run(collect_jobs("AIML Engineer", "Banglore", provider=provider,
                                      cache=JobCache(ttl_seconds=0)))
    assert provider.calls == [("Machine Learning Engineer", "Bengaluru")]
    assert result.target_role == "AIML Engineer" and result.location == "Banglore"
    assert any("searched as" in warning for warning in result.warnings)


def test_deterministic_analysis_uses_real_description_evidence_and_merges_aliases():
    posts = [posting(1, description="Python and SQL are required. Docker is preferred."),
             posting(2, description="Python3 and SQL are required. Docker is preferred."),
             posting(3, description="This role requires SQL.")]
    result = analyze_deterministically(collection(posts))
    by_name = {skill.name: skill for skill in result.skills}
    assert result.sample_size == 3
    assert by_name["Python"].posting_count == 2
    assert by_name["SQL"].posting_count == 3
    assert "TensorFlow" not in by_name  # Never inferred from the job title.
    assert all(skill.category == "technical" for skill in result.skills)
    assert all(set(skill.evidence_posting_ids) <= {post.source_id for post in posts} for skill in result.skills)


def test_deterministic_market_agent_never_calls_gemini():
    class FailingProvider:
        async def generate_structured_json(self, **_):
            raise AssertionError("Gemini must not be called")

    agent = MarketResearchAgent(provider=FailingProvider(),
                                config=MarketAnalysisConfig(strategy="deterministic", max_postings=15))
    result = asyncio.run(agent.analyze_collection(collection([posting(i) for i in range(12)])))
    assert result.sample_size == 12
    assert result.skills[0].posting_count == 12


def test_offline_full_workflow_with_grounded_deterministic_market():
    document = Document()
    document.add_paragraph("Fictional candidate. Skills: Python and SQL.")
    buffer = BytesIO()
    document.save(buffer)
    profile = StudentProfile(schema_version="0.1", education=[],
                             technical_skills=[SkillEvidence(name="Python", evidence="Skills: Python and SQL.", origin="explicit"),
                                               SkillEvidence(name="SQL", evidence="Skills: Python and SQL.", origin="explicit")],
                             soft_skills=[], projects=[], certifications=[], internships=[], work_experience=[],
                             warnings=["Fictional profile for an isolated offline test only."])
    agent = MarketResearchAgent(
        collector=lambda *_: asyncio.sleep(0, result=collection([posting(i) for i in range(12)])),
        config=MarketAnalysisConfig(strategy="deterministic", max_postings=20),
    )
    report = asyncio.run(run_career_workflow_async(
        buffer.getvalue(), "fictional.docx", "AIML Engineer", "Banglore", 10,
        dependencies=WorkflowDependencies(
            profile_resume=lambda _: asyncio.sleep(0, result=profile),
            research_market=agent.research_market,
        ),
    ))
    assert report.market_research["sample_size"] == 12
    assert report.readiness_score is not None
    assert report.gap_report.missing_skills
    assert report.roadmap.available_hours_per_week == 10
    assert any("Docker" in item.market_skill for item in report.gap_report.missing_skills)
