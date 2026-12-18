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
from app.learning.plan import plan_task_keys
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
    completed_tasks: list[ProgressItem] = Field(max_length=300)


class LearningProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_version: str = Field(min_length=1, max_length=80)
    completed_tasks: list[ProgressItem] = Field(max_length=300)
    last_accessed_module: str | None = Field(default=None, max_length=80)


class AssessmentAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(min_length=1, max_length=80)
    selected_option: int = Field(ge=0, le=3)


class AssessmentSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: list[AssessmentAnswer] = Field(min_length=10, max_length=10)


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


def _assessment_result(attempt):
    result = {key: value for key, value in attempt.items() if key not in {"_id", "user_id", "analysis_id", "plan_version"}}
    result["attempt_id"] = str(attempt["_id"])
    return result


def _public_learning_plan(plan, progress=()):
    output = {**plan, "weeks": []}
    completed = {item["task_key"] for item in progress if item.get("completed")}
    for week in plan.get("weeks", []):
        modules = []
        for module in week.get("modules", []):
            public_module = {**module,
                "completed": f"{module['id']}:module" in completed,
                "practical_exercise_completed": f"{module['id']}:exercise" in completed,
                "concepts": [{key: value for key, value in concept.items()
                              if not key.startswith("assessment_")} | {
                                  "completed": f"{module['id']}:concept:{concept['id']}" in completed}
                             for concept in module.get("concepts", [])]}
            modules.append(public_module)
        public_week = {**week, "completed": f"w{week['week_number']}:week" in completed,
                       "modules": modules,
                       "assessment": [{key: value for key, value in question.items()
                                                if key not in {"answer_index", "explanation"}}
                                               for question in week.get("assessment", [])]}
        output["weeks"].append(public_week)
    return output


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


@router.get("/history/{analysis_id}/learning-plan")
async def get_learning_plan(analysis_id: UUID, user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.ensure_learning_plan, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        plan = row["learning_plan"]
        version = plan["plan_version"]
        progress = await run_in_threadpool(analyses.get_progress, user.id, analysis_id, version)
        journey = await run_in_threadpool(analyses.get_journey, user.id, analysis_id, version)
        assessment_summaries = []
        for week in plan.get("weeks", []):
            attempts = await run_in_threadpool(analyses.assessment_history, user.id, analysis_id, version, week["week_number"])
            stats = await run_in_threadpool(analyses.assessment_stats, user.id, analysis_id, version, week["week_number"])
            assessment_summaries.append({"week_number": week["week_number"], **stats,
                "attempts": [{"attempt_number": item["attempt_number"], "score": item["score"],
                              "total_questions": item["total_questions"], "percentage": item["percentage"],
                              "passed": item["passed"], "topics_to_review": item.get("topics_to_review", []),
                              "created_at": item["created_at"].isoformat()}
                             for item in attempts]})
        return {"analysis_id": str(analysis_id), "plan": _public_learning_plan(plan, progress),
                "progress": progress, "last_accessed_module": (journey or {}).get("last_accessed_module"),
                "assessment_summaries": assessment_summaries}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "learning_plan_unavailable", "message": "The saved learning plan is temporarily unavailable."}) from None


@router.put("/history/{analysis_id}/learning-progress")
async def update_learning_progress(analysis_id: UUID, data: LearningProgressUpdate,
                                   user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.ensure_learning_plan, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        plan = row["learning_plan"]
        version = plan["plan_version"]
        if data.plan_version != version:
            raise HTTPException(422, "Learning plan version is not available.")
        allowed = plan_task_keys(plan)
        supplied = {item.task_key: item.completed for item in data.completed_tasks}
        if len(supplied) != len(data.completed_tasks) or set(supplied) - allowed:
            raise HTTPException(422, "Learning progress contains invalid or duplicate task keys.")
        # Concepts and exercises determine module completion; all modules in a
        # week determine week completion. These derived states are persisted.
        for week in plan["weeks"]:
            module_states = []
            for module in week["modules"]:
                module_id = module["id"]
                required = [f"{module_id}:exercise", *[f"{module_id}:concept:{concept['id']}" for concept in module["concepts"]]]
                is_complete = all(supplied.get(key, False) for key in required)
                supplied[f"{module_id}:module"] = is_complete
                module_states.append(is_complete)
            supplied[f"w{week['week_number']}:week"] = bool(module_states) and all(module_states)
        module_ids = {module["id"] for week in plan["weeks"] for module in week["modules"]}
        if data.last_accessed_module is not None:
            if data.last_accessed_module not in module_ids:
                raise HTTPException(422, "Last accessed module is not part of this plan.")
        states = [{"task_key": key, "completed": supplied.get(key, False)} for key in sorted(allowed)]
        saved = await run_in_threadpool(analyses.save_progress, user.id, analysis_id, version, states)
        if data.last_accessed_module is not None:
            await run_in_threadpool(analyses.update_last_accessed, user.id, analysis_id, version, data.last_accessed_module)
        return {"progress": saved, "last_accessed_module": data.last_accessed_module}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "learning_progress_unavailable", "message": "Learning progress could not be saved."}) from None


@router.get("/history/{analysis_id}/assessments/{week_number}")
async def get_week_assessment(analysis_id: UUID, week_number: int, user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.ensure_learning_plan, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        week = next((item for item in row["learning_plan"]["weeks"] if item["week_number"] == week_number), None)
        if week is None:
            raise HTTPException(404, "Assessment week not found.")
        attempts = await run_in_threadpool(analyses.assessment_history, user.id, analysis_id,
                                           row["learning_plan"]["plan_version"], week_number)
        return {"week_number": week_number, "question_count": len(week["assessment"]),
                "questions": [{key: value for key, value in question.items()
                               if key not in {"answer_index", "explanation"}} for question in week["assessment"]],
                "attempts": [{"attempt_id": str(item["_id"]), "attempt_number": item["attempt_number"],
                              "score": item["score"], "total_questions": item["total_questions"],
                              "percentage": item["percentage"], "passed": item["passed"],
                              "created_at": item["created_at"].isoformat()} for item in attempts]}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "assessment_unavailable", "message": "The weekly assessment is temporarily unavailable."}) from None


@router.get("/history/{analysis_id}/assessments/{week_number}/attempts/{attempt_id}")
async def get_assessment_attempt(analysis_id: UUID, week_number: int, attempt_id: UUID,
                                user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.ensure_learning_plan, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        plan = row["learning_plan"]
        if not any(week["week_number"] == week_number for week in plan.get("weeks", [])):
            raise HTTPException(404, "Assessment week not found.")
        attempt = await run_in_threadpool(analyses.get_assessment_attempt, user.id, analysis_id,
                                          plan["plan_version"], week_number, attempt_id)
        if attempt is None:
            raise HTTPException(404, "Assessment attempt not found.")
        return _assessment_result(attempt)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "assessment_unavailable", "message": "The saved assessment result is temporarily unavailable."}) from None


@router.post("/history/{analysis_id}/assessments/{week_number}")
async def submit_week_assessment(analysis_id: UUID, week_number: int, data: AssessmentSubmission,
                                 user: Authenticated, analyses: Analyses):
    try:
        row = await run_in_threadpool(analyses.ensure_learning_plan, user.id, analysis_id)
        if row is None:
            raise HTTPException(404, "Analysis not found.")
        week = next((item for item in row["learning_plan"]["weeks"] if item["week_number"] == week_number), None)
        if week is None:
            raise HTTPException(404, "Assessment week not found.")
        questions = week["assessment"]
        submitted = {answer.question_id: answer.selected_option for answer in data.answers}
        expected_ids = {question["id"] for question in questions}
        if len(submitted) != len(data.answers) or set(submitted) != expected_ids:
            raise HTTPException(422, "Submit exactly one answer for every assessment question.")
        concepts = {f"{module['id']}:{concept['id']}": (module['id'], concept['title'])
                    for module in week["modules"] for concept in module["concepts"]}
        reviewed = []
        for question in questions:
            selected = submitted[question["id"]]
            correct = selected == question["answer_index"]
            reviewed.append({"question_id": question["id"], "concept_id": question["concept_id"],
                "selected_option": selected, "correct_option": question["answer_index"],
                "is_correct": correct, "explanation": question["explanation"], "prompt": question["prompt"],
                "options": question["options"]})
        score = sum(item["is_correct"] for item in reviewed)
        percentage = round(score / len(questions) * 100)
        missed = [item for item in reviewed if not item["is_correct"]]
        topics = list(dict.fromkeys(concepts[item["concept_id"]][1] for item in missed))
        module_ids = list(dict.fromkeys(concepts[item["concept_id"]][0] for item in missed))
        attempt = await run_in_threadpool(analyses.save_assessment_attempt, user.id, analysis_id,
            row["learning_plan"]["plan_version"], week_number, {
                "score": score, "total_questions": len(questions), "percentage": percentage,
                "passed": percentage >= 70, "answers": reviewed, "topics_to_review": topics,
                "recommended_module_ids": module_ids,
            })
        return _assessment_result(attempt)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, {"code": "assessment_save_failed", "message": "Assessment results could not be saved."}) from None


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
