"""Offline integration handoff checks for Member 2's public schemas and entry points."""

import asyncio
from io import BytesIO
import json
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.agents.market_agent import research_market
from app.agents.profiler_agent import ProfilerAgent, profile_resume
from app.market.job_provider import collect_jobs
from app.market.market_analyzer import aggregate_market_research
from app.resume.extractor import extract_resume
from app.schemas.job_posting import JobCollectionResult
from app.schemas.market_research import MarketResearchResult, PostingAnalysisBatch
from app.schemas.student_profile import StudentProfile

FIXTURES = Path(__file__).parent / "fixtures"


def test_student_profile_fixture_round_trips_through_schema():
    raw = (FIXTURES / "synthetic_student_profile.json").read_text(encoding="utf-8")
    profile = StudentProfile.model_validate_json(raw, strict=True)
    restored = StudentProfile.model_validate_json(profile.model_dump_json(), strict=True)
    assert restored == profile
    assert restored.education and restored.technical_skills and restored.warnings == []


def test_market_fixture_round_trips_with_consistent_evidence():
    raw = (FIXTURES / "synthetic_market_research.json").read_text(encoding="utf-8")
    report = MarketResearchResult.model_validate_json(raw, strict=True)
    restored = MarketResearchResult.model_validate_json(report.model_dump_json(), strict=True)
    posting_ids = {posting.source_id for posting in restored.postings}
    assert restored == report
    assert restored.sample_size == len(restored.postings)
    assert restored.data_mode == "synthetic"
    assert any("synthetic" in warning.casefold() for warning in restored.warnings)
    assert all(set(skill.evidence_posting_ids) <= posting_ids for skill in restored.skills)
    assert all(skill.posting_count == len(skill.evidence_posting_ids) for skill in restored.skills)


def test_public_entry_points_import_without_provider_initialization():
    assert all(callable(item) for item in (extract_resume, profile_resume, collect_jobs, research_market))


def test_offline_analyzer_builds_valid_report_from_synthetic_fixture():
    fixture = json.loads((FIXTURES / "synthetic_market_extractions.json").read_text(encoding="utf-8"))
    collection = JobCollectionResult(
        target_role="Data Analyst", location="Bengaluru", retrieved_at="2026-01-10T08:00:00Z",
        data_mode="synthetic", postings=fixture["postings"],
        warnings=["Synthetic fixture data; not live market postings."],
    )
    batch = PostingAnalysisBatch.model_validate({"analyses": fixture["analyses"]}, strict=True)
    report = aggregate_market_research(collection, batch)
    restored = MarketResearchResult.model_validate_json(report.model_dump_json(), strict=True)
    assert restored.sample_size == len(fixture["postings"])
    assert restored.data_mode == "synthetic" and restored.skills
    assert all(skill.posting_count == len(skill.evidence_posting_ids) for skill in restored.skills)


def test_synthetic_resume_extraction_to_injected_profiler_provider():
    resume = (FIXTURES / "synthetic_resume.txt").read_text(encoding="utf-8")
    output = (FIXTURES / "synthetic_student_profile.json").read_text(encoding="utf-8")
    pdf_buffer = BytesIO()
    pdf = canvas.Canvas(pdf_buffer, pagesize=letter)
    y = 740
    for line in resume.splitlines():
        if line:
            pdf.drawString(72, y, line)
            y -= 24
        else:
            y -= 12
    pdf.save()
    extracted = extract_resume(pdf_buffer.getvalue(), "synthetic_resume.pdf")

    class FixtureProvider:
        async def generate_json(self, **kwargs):
            assert kwargs["resume_text"] == extracted
            return output

    profile = asyncio.run(ProfilerAgent(FixtureProvider()).profile(extracted))
    assert isinstance(profile, StudentProfile)
    assert "Python" in {item.name for item in profile.technical_skills}
