"""Authenticated, bounded analysis and explicit fictional demonstration."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from io import BytesIO
import os
from typing import Annotated

from docx import Document
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from starlette.concurrency import run_in_threadpool

from app.api.auth import current_user
from app.database.models import User
from app.database.analyses import AnalysisRepository
from app.database.session import get_analyses, DatabaseUnavailable
from app.resume.validator import MAX_RESUME_SIZE_BYTES, ResumeTooLargeError, validate_resume
from app.resume.extractor import ResumeExtractionError, UnsupportedFileTypeError
from app.workflow.graph import WorkflowDependencies, run_career_workflow_async
from app.workflow.adapters import serialize_career_report
from app.workflow.exceptions import CareerWorkflowError, MarketProviderFailureError

router = APIRouter(prefix="/api/analysis", tags=["Career analysis"])
Authenticated = Annotated[User, Depends(current_user)]
Analyses = Annotated[AnalysisRepository, Depends(get_analyses)]


class ProgressItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_key: str = Field(min_length=1, max_length=120)
    completed: bool


class ProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roadmap_version: str = Field(min_length=1, max_length=80)
    completed_tasks: list[ProgressItem] = Field(max_length=100)


def _record_response(record, progress=None):
    report = record.get("report") or {}
    gaps = report.get("gap_report") or {}
    return {"analysis_id": str(record["_id"]), "created_at": record["created_at"].isoformat(),
        "target_role": record["target_role"], "target_location": record.get("target_location"),
        "resume_filename": record.get("resume_filename"), "market_data_mode": record.get("market_data_mode"),
        "market_retrieved_at": record.get("market_retrieved_at"), "report_schema_version": record.get("report_schema_version"),
        "readiness_score": report.get("readiness_score"),
        "matched_skills": [item.get("market_skill") for item in gaps.get("matched_skills", []) if item.get("market_skill")],
        "missing_skills": [item.get("market_skill") for item in gaps.get("missing_skills", []) if item.get("market_skill")],
        "report": record.get("report"), "progress": progress or []}


@router.get("/history")
async def analysis_history(user: Authenticated, analyses: Analyses):
    try:
        rows = await run_in_threadpool(analyses.history, user.id)
        return {"analyses": [{key: value for key, value in _record_response(row).items() if key != "report"} for row in rows]}
    except Exception:
        raise HTTPException(503, {"code": "analysis_storage_unavailable", "message": "Saved analyses are temporarily unavailable."}) from None


@router.get("/latest")
async def latest_analysis(user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.latest, user.id)
        if row is None:
            return {"analysis": None}
        progress = await run_in_threadpool(analyses.get_progress, user.id, row["_id"], "roadmap-v1")
        return {"analysis": _record_response(row, progress)}
    except Exception:
        raise HTTPException(503, {"code": "analysis_storage_unavailable", "message": "Saved analysis is temporarily unavailable."}) from None


@router.get("/history/{analysis_id}")
async def get_analysis(analysis_id: UUID, user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.get, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        progress = await run_in_threadpool(analyses.get_progress, user.id, analysis_id, "roadmap-v1")
        return _record_response(row, progress)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "analysis_storage_unavailable", "message": "Saved analysis is temporarily unavailable."}) from None


@router.put("/{analysis_id}/progress")
async def update_progress(analysis_id: UUID, data: ProgressUpdate, user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.get, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        roadmap = row["report"].get("roadmap") or {}
        version = "roadmap-v1"
        if data.roadmap_version != version or not roadmap.get("weeks"):
            raise HTTPException(422, "Roadmap version is not available.")
        allowed = set()
        for wi, week in enumerate(roadmap["weeks"]):
            for group, field in (("objective", "learning_objectives"), ("exercise", "practical_exercises"), ("milestone", "measurable_milestones")):
                for ti, _ in enumerate(week.get(field) or []): allowed.add(f"w{wi+1}:{group}:{ti+1}")
        if any(item.task_key not in allowed for item in data.completed_tasks):
            raise HTTPException(422, "A roadmap task key is invalid.")
        tasks = await run_in_threadpool(analyses.save_progress, user.id, analysis_id, version,
                                        [item.model_dump() for item in data.completed_tasks])
        return {"progress": tasks}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "progress_storage_unavailable", "message": "Learning progress could not be saved."}) from None


def _response(report, mode: str) -> dict:
    data = serialize_career_report(report)
    return {"execution_mode": mode, "data_mode": data.get("data_mode"), "report": data}


def _workflow_error(exc: CareerWorkflowError) -> HTTPException:
    if isinstance(exc, MarketProviderFailureError):
        details = exc.details if isinstance(exc.details, dict) else {}
        category = details.get("category")
        status = 429 if category == "quota" else 504 if category == "timeout" else 503
        node = getattr(exc, "node", "")
        if node == "profiler":
            safe_category = "profiler_configuration" if "Configuration" in str(details.get("source_type", "")) else "profiler_unavailable"
            message = "Resume profiling is unavailable. Check Profiler configuration and provider access."
        elif category in {"authentication", "quota", "timeout", "configuration", "invalid_response"}:
            safe_category = f"market_{category}"
            message = {
                "authentication": "Market provider authentication failed. Check JSearch configuration.",
                "quota": "Market provider quota was reached. Try again later.",
                "timeout": "Market provider timed out. Try again later.",
                "configuration": "Market analysis configuration is invalid. Check backend settings.",
                "invalid_response": "Market provider response could not be validated.",
            }[category]
        else:
            source = str(details.get("source_type", ""))
            if source == "MarketConfigurationError":
                safe_category, message = "market_configuration", "Market provider configuration is incomplete. Check JSearch settings."
            elif source in {"InvalidMarketQueryError", "InvalidMarketAnalysisInputError"}:
                safe_category, message = "market_request_invalid", "Market analysis settings are invalid. Check role, location and analysis limits."
            elif source in {"MarketProviderError", "MarketAuthenticationError", "MarketTimeoutError", "InvalidMarketResponseError"}:
                safe_category, message = "market_collection_failed", "Job-market collection failed. Check JSearch availability and configuration."
            elif source == "UnsupportedMarketEvidenceError":
                safe_category, message = "market_evidence_rejected", "Market evidence failed validation. No unsupported results were used."
            else:
                safe_category, message = "market_analysis_failed", "Market analysis failed. Check backend logs for the sanitized failure stage."
        return HTTPException(status, {"code": exc.code, "category": safe_category, "message": message})
    if exc.node == "profiler":
        return HTTPException(503, {"code": exc.code, "category": "profiler_failed", "message": "Resume profiling failed. Check Profiler configuration and provider availability."})
    status = 422 if exc.code in {"resume_extraction_failed", "invalid_student_profile", "insufficient_market_data"} else 503
    return HTTPException(status, {"code": exc.code, "message": "Career analysis could not be completed."})


@router.post("")
async def analyze(
    user: Authenticated,
    analyses: Analyses,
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
    content = await resume.read(MAX_RESUME_SIZE_BYTES + 1)
    try:
        validate_resume(content, resume.filename or "")
    except ResumeTooLargeError:
        raise HTTPException(413, "Resume exceeds the 10 MiB limit.") from None
    except (ResumeExtractionError, UnsupportedFileTypeError):
        raise HTTPException(422, "Resume must be a valid PDF or DOCX file.") from None
    strategy = os.getenv("MARKET_ANALYSIS_STRATEGY", "gemini").strip().casefold()
    permission = ("MARKET_ANALYSIS_ALLOW_LIVE_DETERMINISTIC" if strategy == "deterministic"
                  else "MARKET_ANALYSIS_ALLOW_LIVE_LLM")
    if os.getenv(permission, "false").strip().casefold() != "true":
        raise HTTPException(503, "Live market analysis is disabled by the operator.")
    try:
        report = await asyncio.wait_for(run_career_workflow_async(
            content, resume.filename, target_role.strip(), location.strip() if location else None,
            study_hours_per_week, use_llm=False, allow_synthetic_data=False,
        ), timeout=360)
        serialized = serialize_career_report(report)
        try:
            await run_in_threadpool(analyses.save_live, user.id, serialized, resume.filename or "resume")
        except Exception:
            raise HTTPException(503, {"code": "analysis_save_failed", "message": "Analysis completed but could not be saved. Please try again."}) from None
        response.headers["Cache-Control"] = "no-store"
        return {"execution_mode": "live", "data_mode": serialized.get("data_mode"), "report": serialized}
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
