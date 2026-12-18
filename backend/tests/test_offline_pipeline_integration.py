"""Full synthetic offline integration through the canonical career workflow.

All resumes, job listings, provider responses, and reports made here are fictional.
JSearch is exercised through httpx.MockTransport; Gemini boundaries are injected
into the real ProfilerAgent and MarketResearchAgent. No external service is called.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import httpx
import pytest
from docx import Document
from reportlab.pdfgen import canvas
from app.schemas.market_research import MarketResearchResult

from app.agents.errors import (
    ProfilerConfigurationError,
    ProfilerProviderError,
    ProfilerRateLimitError,
)
from app.agents.gap_agent import analyze_gaps
from app.agents.market_agent import MarketAnalysisConfig, MarketResearchAgent
from app.agents.mentor_agent import build_roadmap
from app.agents.profiler_agent import ProfilerAgent
from app.intelligence.readiness_score import ReadinessScoringConfig
from app.market.job_cache import JobCache
from app.market.job_provider import collect_jobs
from app.market.jsearch_provider import JSearchProvider
from app.resume import extractor as extractor_module
from app.resume import preprocessor as preprocessor_module
from app.workflow.adapters import serialize_career_report
from app.workflow.exceptions import (
    InvalidStudentProfileError,
    MarketProviderFailureError,
    ResumeExtractionFailureError,
)
from app.workflow.graph import WorkflowDependencies, run_career_workflow_async


TARGET_ROLE = "Data Analyst"
TARGET_LOCATION = "Bengaluru"
SYNTHETIC_WARNING = "Synthetic offline fixture; not live or cached market data."


def _resume_text(skills: tuple[str, ...] = ("SQL", "Python", "Excel", "Power BI", "JS"),
                 *, include_inferred: bool = True, include_soft: bool = True) -> str:
    listed = ", ".join(skills) or "Java"
    lines = [
        "Fictional Graduate Candidate",
        "Education: Fictional B.E. in Information Systems, graduation 2026.",
        f"Technical skills: {listed}.",
        "Project: Built a fictional dashboard for a classroom dataset.",
    ]
    if include_soft:
        lines.append("Communication skills: presented the project to a fictional class.")
    if include_inferred:
        lines.append("Cleaned 2,000 fictional records and documented transformations.")
    return "\n".join(lines)


def _pdf_bytes(text: str) -> bytes:
    buffer = BytesIO()
    page = canvas.Canvas(buffer)
    y = 790
    for line in text.splitlines():
        page.drawString(48, y, line)
        y -= 22
        if y < 50:
            page.showPage()
            y = 790
    page.save()
    return buffer.getvalue()


def _docx_bytes(text: str) -> bytes:
    buffer = BytesIO()
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(buffer)
    return buffer.getvalue()


def _synthetic_postings(count: int = 15, *, technical: bool = True,
                        include_missing_skill: bool = False) -> list[dict[str, Any]]:
    """Build synthetic JSearch-shaped records with deterministic skill frequencies."""
    records: list[dict[str, Any]] = []
    for index in range(count):
        sentences = ["This is a fictional junior role for an entry-level candidate."]
        if technical:
            if index < 15:
                sentences.append("SQL is required.")
            if index < 12:
                sentences.append("Python is required.")
            if index < 10:
                sentences.append("Excel is preferred.")
            if index < 9:
                sentences.append("Power BI is required.")
            if index < 5:
                sentences.append("JavaScript is required.")
            if index < 6:
                sentences.append("Data cleaning is required.")
            if include_missing_skill and index < 4:
                sentences.append("Tableau is required.")
        sentences.append("Communication skills are valued.")
        if technical and index == 0:
            # Deliberate category conflict: the aggregator must mark Excel mixed.
            sentences.append("Excel supports team collaboration.")
        records.append({
            "job_id": f"synthetic-market-{index:03d}",
            "job_title": f"Junior Data Analyst {index:02d}",
            "employer_name": f"Fictional Analytics Studio {index:02d}",
            "job_apply_link": f"https://jobs.example.invalid/synthetic/{index:03d}",
            "job_description": " ".join(sentences),
            "job_location": "Bengaluru, India",
            "job_posted_at_datetime_utc": "2026-01-10T08:00:00Z",
        })
    return records


def _jsearch_records(count: int = 15, *, technical: bool = True,
                     include_missing_skill: bool = False) -> list[dict[str, Any]]:
    records = _synthetic_postings(count, technical=technical,
                                  include_missing_skill=include_missing_skill)
    if records:
        records.append(dict(records[0]))  # duplicate ID and duplicate content
    records.append({
        "job_id": "synthetic-market-irrelevant",
        "job_title": "Registered Nurse",
        "employer_name": "Fictional Hospital",
        "job_apply_link": "https://jobs.example.invalid/synthetic/irrelevant",
        "job_description": "Fictional entry-level healthcare role unrelated to data analysis.",
        "job_location": "Bengaluru, India",
    })
    return records


class SyntheticProfileProvider:
    """Deterministic Gemini substitute below the actual ProfilerAgent boundary."""

    def __init__(self, *, failure: str | None = None, malformed: bool = False):
        self.calls = 0
        self.failure = failure
        self.malformed = malformed
        self.last_resume_text = ""

    async def generate_json(self, *, system_instruction: str, resume_text: str,
                            response_schema: dict, timeout: float = 30) -> str:
        self.calls += 1
        self.last_resume_text = resume_text
        if self.failure == "configuration":
            raise ProfilerConfigurationError("Synthetic missing provider configuration.")
        if self.failure == "authentication":
            raise ProfilerProviderError("Synthetic provider authorization failure.",
                                        category="authentication", http_status=401)
        if self.failure == "rate_limit":
            raise ProfilerRateLimitError("Synthetic provider rate limit.", category="quota", http_status=429)
        if self.malformed:
            return "{ malformed synthetic JSON"

        def present(value: str) -> bool:
            return re.search(rf"(?<!\w){re.escape(value)}(?!\w)", resume_text, re.I) is not None

        technical = [
            {"name": name, "evidence": name, "origin": "explicit"}
            for name in ("SQL", "Python", "Excel", "Power BI", "JS", "JavaScript", "Java", "Data cleaning")
            if present(name)
        ]
        if "Cleaned 2,000 fictional records" in resume_text:
            technical.append({
                "name": "Data cleaning",
                "evidence": "Cleaned 2,000 fictional records",
                "origin": "inferred",
            })
        soft = []
        if present("Communication skills"):
            soft.append({"name": "Communication skills",
                         "evidence": "Communication skills", "origin": "explicit"})
        result = {
            "schema_version": "0.1",
            "education": [{"degree": "Fictional B.E. in Information Systems",
                           "institution": None, "graduation_year": 2026,
                           "cgpa": None, "cgpa_scale": None}],
            "technical_skills": technical,
            "soft_skills": soft,
            "projects": ["Built a fictional dashboard for a classroom dataset."],
            "certifications": [], "internships": [], "work_experience": [],
            "warnings": ["Synthetic profile fixture; no real student information."],
        }
        return json.dumps(result)


class SyntheticMarketProvider:
    """Structured Gemini substitute; the real MarketResearchAgent parses and validates it."""

    TECHNICAL = ("SQL", "Python", "Excel", "Power BI", "JavaScript", "Data cleaning", "Tableau")

    def __init__(self, *, failure: str | None = None):
        self.calls = 0
        self.failure = failure
        self.posting_ids: list[str] = []

    async def generate_structured_json(self, *, system_instruction: str, input_text: str,
                                       response_schema: dict, timeout: float = 30,
                                       max_output_tokens: int = 8192) -> str:
        self.calls += 1
        if self.failure == "provider":
            raise RuntimeError("synthetic provider failure; secret text must not escape")
        if self.failure == "authentication":
            raise ProfilerProviderError("Synthetic Gemini authorization failure.",
                                        category="authentication", http_status=401)
        if self.failure == "malformed":
            return "{ malformed synthetic response"
        payload = json.loads(input_text)
        analyses = []
        for posting in payload["postings"]:
            posting_id = posting["posting_id"]
            self.posting_ids.append(posting_id)
            description = posting["description"]
            technical_skills = []
            soft_skills = []
            for name in self.TECHNICAL:
                sentence = next((item.strip() for item in description.split(".")
                                 if name.casefold() in item.casefold()), None)
                if sentence:
                    evidence = sentence + "."
                    requirement = ("preferred" if "preferred" in sentence.casefold()
                                   else "required" if "required" in sentence.casefold()
                                   else "unspecified")
                    technical_skills.append({"posting_id": posting_id, "name": name,
                                             "evidence": evidence, "requirement": requirement})
            for name in ("Communication skills", "Excel"):
                sentence = next((item.strip() for item in description.split(".")
                                 if name.casefold() in item.casefold()
                                 and not (name == "Excel" and "preferred" in item.casefold())), None)
                if sentence:
                    soft_skills.append({"posting_id": posting_id, "name": name,
                                        "evidence": sentence + ".", "requirement": "unspecified"})
            analyses.append({"posting_id": posting_id,
                             "technical_skills": technical_skills,
                             "soft_skills": soft_skills,
                             "qualifications": [], "experience_requirements": []})
        if self.failure == "unknown_evidence" and analyses:
            analyses[0]["posting_id"] = "synthetic-market-not-in-collection"
        if self.failure == "invalid_evidence" and analyses and analyses[0]["technical_skills"]:
            analyses[0]["technical_skills"][0]["evidence"] = "Synthetic invented evidence absent from the posting."
        return json.dumps({"analyses": analyses})


class _FailingTransport(httpx.AsyncBaseTransport):
    def __init__(self, mode: str):
        self.mode = mode
        self.calls = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        assert request.url.host == "api.openwebninja.com"
        if self.mode == "auth":
            return httpx.Response(401, json={"error": "synthetic unauthorized"}, request=request)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        raise AssertionError("unexpected network request")


async def _no_sleep(_: float) -> None:
    return None


async def _make_pipeline(
    resume_bytes: bytes,
    filename: str,
    *,
    posting_count: int = 15,
    technical_market: bool = True,
    include_missing_skill: bool = False,
    profile_failure: str | None = None,
    malformed_profile: bool = False,
    market_failure: str | None = None,
    transport_mode: str | None = None,
    target_mismatch: bool = False,
    block_upstream: bool = False,
    providers_ready: asyncio.Event | None = None,
    extraction_counter: list[str] | None = None,
    preprocessing_counter: list[str] | None = None,
) -> tuple[Any, dict[str, Any]]:
    counts: dict[str, Any] = {
        "profile_agent": 0, "market_agent": 0, "gap_agent": 0,
        "mentor_agent": 0, "jsearch_requests": 0,
    }
    both_started = asyncio.Event()
    release = asyncio.Event()
    profile_provider = SyntheticProfileProvider(failure=profile_failure, malformed=malformed_profile)
    profile_agent = ProfilerAgent(profile_provider)
    market_provider = SyntheticMarketProvider(failure=market_failure)
    records = _jsearch_records(posting_count, technical=technical_market,
                               include_missing_skill=include_missing_skill)
    transport = _FailingTransport(transport_mode) if transport_mode else None

    async def collector(role: str, location: str | None):
        counts["collector"] = counts.get("collector", 0) + 1
        if target_mismatch:
            role = "Software Developer"
        handler = httpx.MockTransport(
            lambda request: _jsearch_response(request, records, counts)
        ) if transport is None else transport
        async with httpx.AsyncClient(transport=handler) as client:
            provider = JSearchProvider(
                api_key="synthetic-offline-key", country="in", language="en",
                max_pages=1, client=client, sleep=_no_sleep,
            )
            collected = await collect_jobs(
                role, location, provider=provider,
                cache=JobCache(ttl_seconds=0),
                clock=lambda: datetime(2026, 1, 15, tzinfo=timezone.utc),
            )
        return collected.model_copy(update={
            "data_mode": "synthetic",
            "warnings": [*collected.warnings, SYNTHETIC_WARNING],
        })

    market_agent = MarketResearchAgent(
        collector=collector,
        provider=market_provider,
        config=MarketAnalysisConfig(
            batch_size=5, max_postings=30, min_sample_size=10,
            allow_live_llm=True, allow_synthetic_llm=True,
        ),
    )

    async def run_profile(text: str):
        counts["profile_agent"] += 1
        if providers_ready is not None and counts["profile_agent"] + counts["market_agent"] >= 2:
            both_started.set()
            providers_ready.set()
        elif counts["profile_agent"] + counts["market_agent"] >= 2:
            both_started.set()
        await both_started.wait()
        if block_upstream:
            await release.wait()
        result = await profile_agent.profile(text)
        counts["profile_completed"] = True
        return result

    async def run_market(role: str, location: str | None):
        counts["market_agent"] += 1
        if providers_ready is not None and counts["profile_agent"] + counts["market_agent"] >= 2:
            both_started.set()
            providers_ready.set()
        elif counts["profile_agent"] + counts["market_agent"] >= 2:
            both_started.set()
        await both_started.wait()
        if block_upstream:
            await release.wait()
        result = await market_agent.research_market(role, location)
        counts["market_completed"] = True
        return result

    def run_gap(*args: Any, **kwargs: Any):
        counts["gap_agent"] += 1
        assert counts.get("profile_completed") and counts.get("market_completed")
        return analyze_gaps(
            *args, **kwargs, enable_semantic=False,
            readiness_config=ReadinessScoringConfig(min_sample_size=10),
        )

    def run_mentor(*args: Any, **kwargs: Any):
        counts["mentor_agent"] += 1
        return build_roadmap(*args, **kwargs)

    dependencies = WorkflowDependencies(
        profile_resume=run_profile,
        research_market=run_market,
        analyze_gaps_fn=run_gap,
        build_roadmap_fn=run_mentor,
    )
    report = await run_career_workflow_async(
        resume_bytes, filename, TARGET_ROLE, TARGET_LOCATION, 6,
        allow_synthetic_data=True, require_semantic=False,
        dependencies=dependencies,
    )
    counts["profile_provider_calls"] = profile_provider.calls
    counts["market_provider_calls"] = market_provider.calls
    counts["market_posting_ids"] = list(market_provider.posting_ids)
    counts["jsearch_requests"] = counts.get("jsearch_requests", 0)
    return report, counts


def _jsearch_response(request: httpx.Request, records: list[dict[str, Any]],
                      counts: dict[str, Any]) -> httpx.Response:
    assert request.url.host == "api.openwebninja.com"
    assert request.url.path == "/jsearch/search-v2"
    assert request.headers.get("x-api-key") == "synthetic-offline-key"
    counts["jsearch_requests"] += 1
    return httpx.Response(200, json={"status": "OK", "data": {"jobs": records, "cursor": None}},
                          request=request)


@pytest.fixture
def counted_resume_processing(monkeypatch):
    extraction_calls: list[str] = []
    preprocessing_calls: list[str] = []
    original_extract = extractor_module.extract_resume
    original_preprocess = preprocessor_module.preprocess_resume_text

    def extract_once(file_bytes: bytes, filename: str) -> str:
        extraction_calls.append(filename)
        return original_extract(file_bytes, filename)

    def preprocess_once(text: str) -> str:
        preprocessing_calls.append(text)
        return original_preprocess(text)

    monkeypatch.setattr(extractor_module, "extract_resume", extract_once)
    monkeypatch.setattr(preprocessor_module, "preprocess_resume_text", preprocess_once)
    return extraction_calls, preprocessing_calls


@pytest.fixture(autouse=True)
def prevent_local_environment_file_reads(monkeypatch):
    """Keep offline fixtures independent of private .env configuration."""
    from app.market import job_provider, jsearch_provider

    monkeypatch.setattr(job_provider, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(jsearch_provider, "load_dotenv", lambda *args, **kwargs: False)


@pytest.mark.parametrize("extension,build", [("pdf", _pdf_bytes), ("docx", _docx_bytes)])
def test_full_pipeline_exercises_real_agents_with_offline_provider_boundaries(
    extension, build, counted_resume_processing
):
    text = _resume_text(("SQL", "Python", "Excel", "Power BI", "JS", "Data cleaning"),
                        include_inferred=False)
    content = build(text)
    extraction_calls, preprocessing_calls = counted_resume_processing
    report, counts = asyncio.run(_make_pipeline(content, f"fictional-resume.{extension}"))

    serialized = serialize_career_report(report)
    assert report.data_mode == "synthetic"
    assert report.market_research["data_mode"] == "synthetic"
    assert report.market_research["sample_size"] == 15
    assert SYNTHETIC_WARNING in report.market_research["warnings"]
    assert counts["profile_agent"] == counts["market_agent"] == 1
    assert counts["profile_provider_calls"] == 1
    assert counts["market_provider_calls"] == 3  # 15 analyzed postings, batches of five
    assert counts["collector"] == counts["jsearch_requests"] == 1
    assert counts["gap_agent"] == counts["mentor_agent"] == 1
    assert len(extraction_calls) == len(preprocessing_calls) == 1
    assert report.student_profile["technical_skills"]
    assert report.student_profile["soft_skills"]
    assert report.market_research["postings"]
    assert len({item["source_id"] for item in report.market_research["postings"]}) == 15
    assert any("duplicate" in warning.casefold() for warning in report.market_research["warnings"])
    assert any("filtered" in warning.casefold() for warning in report.market_research["warnings"])
    categories = {item["name"]: item["category"] for item in report.market_research["skills"]}
    assert categories["Excel"] == "mixed"
    assert categories["Communication skills"] == "soft"
    assert categories["SQL"] == "technical"
    assert serialized["market_research"]["postings"] == report.market_research["postings"]
    assert serialized["student_profile"]["soft_skills"] == report.student_profile["soft_skills"]
    assert len(serialized["roadmap"]["weeks"]) == 8
    assert all(week["estimated_hours"] <= 6 for week in serialized["roadmap"]["weeks"])
    assert "https://" not in json.dumps(serialized["roadmap"])
    assert any(week["measurable_milestones"] for week in serialized["roadmap"]["weeks"])
    assert report.readiness_score == pytest.approx(100.0, abs=0.01)
    data_cleaning = next(item for item in serialized["gap_report"]["skill_matches"]
                         if item["market_skill"] == "Data cleaning")
    assert data_cleaning["status"] == "matched"
    assert data_cleaning["student_evidence_origins"] == ["explicit"]
    assert data_cleaning["evidence_posting_ids"]


@pytest.mark.parametrize(
    "skills,expected_score",
    [
        (("SQL", "Python", "Excel", "Power BI", "JS"), 87.23),
        (("SQL",), 31.91),
        (("Java",), 0.0),
        (("JS",), 10.64),
    ],
)
def test_integrated_score_matches_independent_demand_weight_calculation(skills, expected_score):
    report, _ = asyncio.run(_make_pipeline(_pdf_bytes(_resume_text(skills, include_inferred=False)),
                                            "fictional-score-resume.pdf"))
    assert report.readiness_score == pytest.approx(expected_score, abs=0.02)
    if skills == ("JS",):
        alias = next(item for item in report.gap_report.skill_matches
                     if item.market_skill == "JavaScript")
        assert alias.status == "matched"
        assert alias.student_skill == "JavaScript"  # canonical alias resolution
        assert any(item["name"] == "JS" for item in report.student_profile["technical_skills"])


def test_soft_only_profile_and_market_have_no_technical_score():
    report, _ = asyncio.run(_make_pipeline(
        _docx_bytes(_resume_text((), include_inferred=False, include_soft=True)),
        "fictional-soft-only.docx", technical_market=False,
    ))
    assert report.student_profile["soft_skills"]
    assert report.gap_report.skill_matches == []
    assert report.readiness_score is None
    assert report.market_research["sample_size"] == 15
    assert {item["category"] for item in report.market_research["skills"]} == {"soft"}


def test_legacy_unknown_market_categories_remain_excluded_at_integration_boundary():
    from pathlib import Path
    from app.workflow.adapters import adapt_market_result

    source = Path(__file__).parent / "member2" / "fixtures" / "synthetic_market_research.json"
    legacy = MarketResearchResult.model_validate_json(source.read_text(encoding="utf-8"), strict=True)
    assert legacy.schema_version == "0.1"
    assert all(item.category == "unknown" for item in legacy.skills)
    adapted = adapt_market_result(legacy, legacy.target_role, legacy.location)
    assert adapted["market_skills"] == []
    assert adapted["technical_score_eligible"] is False
    assert len(adapted["all_market_skills"]) == len(legacy.skills)


def test_inferred_skill_matches_but_receives_existing_zero_credit():
    report, _ = asyncio.run(_make_pipeline(
        _pdf_bytes(_resume_text(include_inferred=True)), "fictional-inferred-skill.pdf",
    ))
    inferred = next(item for item in report.gap_report.skill_matches
                    if item.market_skill == "Data cleaning")
    assert inferred.status == "matched"
    assert inferred.student_evidence_origins == ["inferred"]
    # The unchanged scorer gives inferred-only evidence zero credit.
    assert report.readiness_score == pytest.approx(87.23, abs=0.01)


def test_insufficient_market_evidence_yields_null_score_with_complete_synthetic_report():
    report, _ = asyncio.run(_make_pipeline(_pdf_bytes(_resume_text()), "fictional-small-market.pdf",
                                            posting_count=9))
    assert report.market_research["sample_size"] == 9
    assert report.readiness_score is None
    assert any("at least 10" in warning for warning in report.warnings)
    assert report.data_mode == "synthetic"


def test_market_skill_gaps_drive_prioritized_roadmap_within_study_time():
    report, _ = asyncio.run(_make_pipeline(
        _pdf_bytes(_resume_text()), "fictional-roadmap-gaps.pdf", include_missing_skill=True,
    ))
    tableau = next(item for item in report.gap_report.skill_matches
                   if item.market_skill == "Tableau")
    assert tableau.status == "missing"
    assert tableau.priority == "low"  # 4/15 demand is below the existing 0.40 medium threshold
    roadmap = serialize_career_report(report)["roadmap"]
    assert len(roadmap["weeks"]) == 8
    assert any("Tableau" in week["skills_to_learn"] for week in roadmap["weeks"])
    assert all(week["estimated_hours"] <= 6 for week in roadmap["weeks"])
    assert any(week["measurable_milestones"] for week in roadmap["weeks"])


@pytest.mark.parametrize("extension,build", [("pdf", _pdf_bytes), ("docx", _docx_bytes)])
def test_extraction_failures_are_typed_and_do_not_return_reports(extension, build):
    async def run_bad(content: bytes):
        return await run_career_workflow_async(
            content, f"fictional-invalid.{extension}", TARGET_ROLE, TARGET_LOCATION,
            allow_synthetic_data=True,
            dependencies=WorkflowDependencies(
                profile_resume=lambda _: None, research_market=lambda *_: None,
            ),
        )

    with pytest.raises(ResumeExtractionFailureError):
        asyncio.run(run_bad(b"not a valid document"))
    if extension == "pdf":
        empty = _pdf_bytes("")
    else:
        empty = _docx_bytes("")
    with pytest.raises(ResumeExtractionFailureError):
        asyncio.run(run_bad(empty))


@pytest.mark.parametrize("failure", ["configuration", "authentication", "rate_limit", "malformed"])
def test_real_profiler_agent_failures_are_safe_and_typed(failure):
    provider_error = failure if failure != "malformed" else None
    async def run():
        return await _make_pipeline(
            _pdf_bytes(_resume_text()), "fictional-profiler-failure.pdf",
            profile_failure=provider_error, malformed_profile=failure == "malformed",
        )
    expected = InvalidStudentProfileError if failure == "malformed" else MarketProviderFailureError
    with pytest.raises(expected) as raised:
        asyncio.run(run())
    assert "fictional" not in str(raised.value).casefold() or failure == "malformed"
    assert "secret text" not in str(raised.value)


@pytest.mark.parametrize("failure,expected", [
    ("malformed", MarketProviderFailureError),
    ("unknown_evidence", MarketProviderFailureError),
    ("authentication", MarketProviderFailureError),
    ("provider", MarketProviderFailureError),
])
def test_real_market_agent_failures_never_produce_success(failure, expected):
    with pytest.raises(expected) as raised:
        asyncio.run(_make_pipeline(
            _pdf_bytes(_resume_text()), "fictional-market-failure.pdf", market_failure=failure,
        ))
    assert "secret text" not in str(raised.value)


def test_invalid_market_evidence_is_excluded_without_blocking_valid_postings():
    report, _ = asyncio.run(_make_pipeline(
        _pdf_bytes(_resume_text()), "fictional-partial-market.pdf",
        market_failure="invalid_evidence",
    ))
    market = serialize_career_report(report)["market_research"]
    assert market["sample_size"] == 12
    assert len(market["postings"]) == 12
    assert any("Incomplete market analysis" in item for item in market["warnings"])
    valid_ids = {item["source_id"] for item in market["postings"]}
    assert all(set(skill["evidence_posting_ids"]) <= valid_ids for skill in market["skills"])


@pytest.mark.parametrize("mode,expected", [
    ("auth", MarketProviderFailureError),
    ("timeout", MarketProviderFailureError),
])
def test_real_jsearch_adapter_errors_are_translated_without_live_network(mode, expected):
    with pytest.raises(expected):
        asyncio.run(_make_pipeline(
            _pdf_bytes(_resume_text()), "fictional-jsearch-failure.pdf", transport_mode=mode,
        ))


def test_empty_market_is_a_valid_empty_synthetic_result_not_a_provider_failure():
    report, counts = asyncio.run(_make_pipeline(
        _pdf_bytes(_resume_text()), "fictional-empty-market.pdf", posting_count=0,
    ))
    assert report.market_research["sample_size"] == 0
    assert report.market_research["postings"] == []
    assert report.market_research["skills"] == []
    assert report.readiness_score is None
    assert counts["market_provider_calls"] == 0


def test_market_target_role_mismatch_is_rejected_not_relabelled():
    with pytest.raises(MarketProviderFailureError, match="target role"):
        asyncio.run(_make_pipeline(
            _pdf_bytes(_resume_text()), "fictional-role-mismatch.pdf", target_mismatch=True,
        ))


def test_async_upstream_agents_run_concurrently_and_cancellation_returns_no_report():
    ready = asyncio.Event()

    async def run_cancelled():
        task = asyncio.create_task(_make_pipeline(
            _pdf_bytes(_resume_text()), "fictional-cancelled.pdf",
            block_upstream=True, providers_ready=ready,
        ))
        await asyncio.wait_for(ready.wait(), timeout=3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run_cancelled())


def test_report_serialization_retains_validated_synthetic_provenance_and_evidence():
    report, _ = asyncio.run(_make_pipeline(
        _docx_bytes(_resume_text()), "fictional-serialization.docx",
    ))
    payload = serialize_career_report(report)
    round_trip = json.loads(json.dumps(payload))
    assert round_trip["data_mode"] == round_trip["market_research"]["data_mode"] == "synthetic"
    assert round_trip["target_role"] == TARGET_ROLE
    assert round_trip["market_research"]["sample_size"] == 15
    assert round_trip["market_research"]["retrieved_at"] == "2026-01-15T00:00:00Z"
    assert all(item["source_id"].startswith("synthetic-market-")
               for item in round_trip["market_research"]["postings"])
    assert all(item["evidence_posting_ids"]
               for item in round_trip["market_research"]["skills"])
    assert round_trip["student_profile"]["education"][0]["degree"].startswith("Fictional")
    assert round_trip["roadmap"]["data_mode"] == "synthetic"
    assert round_trip["warnings"]
