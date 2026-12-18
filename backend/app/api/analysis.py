"""Authenticated, bounded analysis and explicit fictional demonstration."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from io import BytesIO
import os
from typing import Annotated

from docx import Document
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile

from app.api.auth import current_user
from app.database.models import User
from app.resume.validator import MAX_RESUME_SIZE_BYTES, ResumeTooLargeError, validate_resume
from app.resume.extractor import ResumeExtractionError, UnsupportedFileTypeError
from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
from app.workflow.adapters import serialize_career_report
from app.workflow.exceptions import CareerWorkflowError, MarketProviderFailureError

router = APIRouter(prefix="/api/analysis", tags=["Career analysis"])
Authenticated = Annotated[User, Depends(current_user)]


def _response(report, mode: str) -> dict:
    data = serialize_career_report(report)
    return {"execution_mode": mode, "data_mode": data.get("data_mode"), "report": data}


def _workflow_error(exc: CareerWorkflowError) -> HTTPException:
    if isinstance(exc, MarketProviderFailureError):
        category = (exc.details or {}).get("category") if isinstance(exc.details, dict) else None
        status = 429 if category == "quota" else 504 if category == "timeout" else 503
        return HTTPException(status, {"code": exc.code, "message": "Market analysis is unavailable or could not be validated."})
    status = 422 if exc.code in {"resume_extraction_failed", "invalid_student_profile", "insufficient_market_data"} else 503
    return HTTPException(status, {"code": exc.code, "message": "Career analysis could not be completed."})


@router.post("")
async def analyze(
    user: Authenticated,
    resume: Annotated[UploadFile, File()],
    target_role: Annotated[str, Form()],
    consent_external_processing: Annotated[bool, Form()],
    location: Annotated[str | None, Form()] = None,
    study_hours_per_week: Annotated[float | None, Form()] = None,
    response: Response = None,
):
    if not consent_external_processing:
        raise HTTPException(422, "Explicit consent for external processing is required.")
    if not target_role.strip() or len(target_role.strip()) > 120:
        raise HTTPException(422, "Target role must contain 1 to 120 characters.")
    if location is not None and (not location.strip() or len(location.strip()) > 120):
        raise HTTPException(422, "Location must contain 1 to 120 characters when provided.")
    if study_hours_per_week is not None and not 1 <= study_hours_per_week <= 80:
        raise HTTPException(422, "Study hours must be between 1 and 80.")
    if os.getenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "false").lower() != "true":
        raise HTTPException(503, "Live market analysis is disabled by the operator.")
    content = await resume.read(MAX_RESUME_SIZE_BYTES + 1)
    try:
        validate_resume(content, resume.filename or "")
    except ResumeTooLargeError:
        raise HTTPException(413, "Resume exceeds the 10 MiB limit.") from None
    except (ResumeExtractionError, UnsupportedFileTypeError):
        raise HTTPException(422, "Resume must be a valid PDF or DOCX file.") from None
    try:
        report = await asyncio.wait_for(run_career_workflow_async(
            content, resume.filename, target_role.strip(), location.strip() if location else None,
            study_hours_per_week, use_llm=False, allow_synthetic_data=False,
        ), timeout=360)
        response.headers["Cache-Control"] = "no-store"
        return _response(report, "live")
    except CareerWorkflowError as exc:
        raise _workflow_error(exc) from None
    except asyncio.TimeoutError:
        raise HTTPException(504, "Career analysis timed out.") from None


def _fictional_input():
    from app.schemas.student_profile import StudentProfile, SkillEvidence
    from app.schemas.job_posting import JobPosting
    from app.schemas.market_research import MarketResearchResult, MarketSkill

    document = Document()
    document.add_paragraph("Fictional Student Example. Skills: SQL and Excel.")
    output = BytesIO()
    document.save(output)
    profile = StudentProfile(
        schema_version="0.1", education=[],
        technical_skills=[SkillEvidence(name="SQL", evidence="Skills: SQL and Excel.", origin="explicit"),
                          SkillEvidence(name="Excel", evidence="Skills: SQL and Excel.", origin="explicit")],
        soft_skills=[], projects=[], certifications=[], internships=[], work_experience=[],
        warnings=["Fictional synthetic demonstration profile; not extracted from a user's resume."],
    )
    postings = [JobPosting(source_id=f"synthetic-demo-{index}", source="synthetic_fixture", source_url=None,
                           title="Data Analyst", company="Fictional Employer", location="India", posted_at=None,
                           description="SQL and Excel are required for this fictional role.") for index in range(2)]
    market = MarketResearchResult(
        schema_version="0.2", target_role="Data Analyst", location="India",
        retrieved_at=datetime.now(timezone.utc).isoformat(), data_mode="synthetic", postings=postings,
        sample_size=2, skills=[MarketSkill(name=name, category="technical", posting_count=2,
                    demand_frequency=1.0, evidence_posting_ids=[item.source_id for item in postings])
                    for name in ("SQL", "Excel")],
        warnings=["Synthetic fictional postings; no live job-market data was used."],
    )
    return output.getvalue(), profile, market


@router.post("/demo")
async def demo(user: Authenticated, response: Response):
    if os.getenv("CAREER_DEMO_ENABLED", "false").lower() != "true":
        raise HTTPException(404, "Demo mode is disabled.")
    content, profile, market = _fictional_input()
    async def fictional_profile(_text):
        return profile
    async def fictional_market(_role, _location):
        return market
    try:
        report = await run_career_workflow_async(
            content, "fictional-demo.docx", "Data Analyst", "India", 6,
            use_llm=False, allow_synthetic_data=True,
            dependencies=WorkflowDependencies(profile_resume=fictional_profile,
                                              research_market=fictional_market),
        )
        response.headers["Cache-Control"] = "no-store"
        return _response(report, "synthetic_demo")
    except CareerWorkflowError as exc:
        raise _workflow_error(exc) from None
