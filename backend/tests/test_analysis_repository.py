from uuid import uuid4
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.api.auth import current_user
from app.database.analyses import AnalysisRepository
from app.database.session import get_analyses
from app.main import app


def _valid_resume():
    document = Document()
    document.add_paragraph("Synthetic integration fixture: SQL and Excel experience.")
    stream = BytesIO()
    document.save(stream)
    return stream.getvalue()


def test_saved_reports_and_task_progress_are_isolated_by_user(test_database):
    repository = AnalysisRepository(test_database.career_analyses, test_database.learning_progress)
    repository.ensure_indexes()
    first_user, second_user = uuid4(), uuid4()
    report = {
        "target_role": "Data Analyst",
        "readiness_score": None,
        "market_research": {"data_mode": "live", "sample_size": 10},
        "gap_report": {"matched_skills": [], "missing_skills": []},
        "roadmap": {"weeks": [{"learning_objectives": ["Practice SQL"],
                                "practical_exercises": [], "measurable_milestones": []}]},
    }

    saved = repository.save_live(first_user, report, "resume.pdf")
    analysis_id = saved["_id"]
    assert repository.latest(first_user)["_id"] == analysis_id
    assert repository.get(first_user, analysis_id)["report"] == report
    assert repository.get(second_user, analysis_id) is None
    assert repository.history(second_user) == []

    completed = repository.save_progress(first_user, analysis_id, "roadmap-v1", [
        {"task_key": "w1:objective:1", "completed": True},
    ])
    assert [item["task_key"] for item in completed] == ["w1:objective:1"]
    assert repository.get_progress(second_user, analysis_id, "roadmap-v1") == []

    # Unchecking a task is persisted explicitly, not inferred from absence.
    unchecked = repository.save_progress(first_user, analysis_id, "roadmap-v1", [
        {"task_key": "w1:objective:1", "completed": False},
    ])
    assert unchecked[0]["completed"] is False
    assert repository.get(first_user, analysis_id)["report"] == report


def test_authenticated_analysis_routes_restore_report_and_progress(test_database):
    repository = AnalysisRepository(test_database.career_analyses, test_database.learning_progress)
    repository.ensure_indexes()
    owner, other = uuid4(), uuid4()
    report = {"target_role": "Data Analyst", "readiness_score": None,
              "market_research": {"data_mode": "live", "sample_size": 10},
              "gap_report": {"matched_skills": [], "missing_skills": []},
              "roadmap": {"weeks": [{"week_number": 1, "learning_objectives": ["Practice SQL"],
                                       "practical_exercises": [], "measurable_milestones": []}]}}
    saved = repository.save_live(owner, report, "resume.pdf")
    app.dependency_overrides[current_user] = lambda: type("User", (), {"id": owner})()
    app.dependency_overrides[get_analyses] = lambda: repository
    try:
        with TestClient(app) as client:
            latest = client.get("/api/analysis/latest")
            assert latest.status_code == 200
            assert latest.json()["analysis"]["report"] == report
            analysis_id = latest.json()["analysis"]["analysis_id"]
            update = client.put(f"/api/analysis/{analysis_id}/progress", json={
                "roadmap_version": "roadmap-v1",
                "completed_tasks": [{"task_key": "w1:objective:1", "completed": True}],
            })
            assert update.status_code == 200
            assert update.json()["progress"][0]["task_key"] == "w1:objective:1"
            history = client.get("/api/analysis/history").json()["analyses"]
            assert history[0]["readiness_score"] is None
            assert history[0]["missing_skills"] == []
            app.dependency_overrides[current_user] = lambda: type("User", (), {"id": other})()
            assert client.get(f"/api/analysis/history/{analysis_id}").status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_live_upload_endpoint_persists_report_before_returning_success(test_database, monkeypatch):
    from app.api import analysis
    from app.agents.gap_agent import SkillGapReport
    from app.agents.mentor_agent import LearningRoadmap, RoadmapWeek
    from app.workflow.state import CareerReport

    repository = AnalysisRepository(test_database.career_analyses, test_database.learning_progress)
    repository.ensure_indexes()
    owner = uuid4()
    gap_report = SkillGapReport(student_id=str(owner), target_role="Data Analyst",
                                readiness_score=None, scoring_method="test fixture",
                                sample_size=2, data_mode="live")
    career_report = CareerReport(
        student_id=str(owner), target_role="Data Analyst", target_location="India",
        readiness_score=None, scoring_method="test fixture",
        student_profile={"technical_skills": [{"name": "SQL", "origin": "explicit"}], "soft_skills": []},
        market_research={"data_mode": "live", "sample_size": 2, "postings": [], "skills": [],
                         "retrieved_at": "2026-12-18T00:00:00Z"},
        gap_report=gap_report,
        roadmap=LearningRoadmap(student_id=str(owner), target_role="Data Analyst", total_weeks=1,
                                available_hours_per_week=4,
                                weeks=[RoadmapWeek(week_number=1, learning_objectives=["Practice SQL"]) ]),
        generated_at="2026-12-18T00:00:00Z", data_mode="live")

    async def deterministic_workflow(*args, **kwargs):
        return career_report

    monkeypatch.setenv("MARKET_ANALYSIS_STRATEGY", "gemini")
    monkeypatch.setenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "true")
    monkeypatch.setattr(analysis, "run_career_workflow_async", deterministic_workflow)
    app.dependency_overrides[current_user] = lambda: type("User", (), {"id": owner})()
    app.dependency_overrides[get_analyses] = lambda: repository
    try:
        with TestClient(app) as client:
            response = client.post("/api/analysis", data={
                "target_role": "Data Analyst", "location": "India",
                "consent_external_processing": "true",
            }, files={"resume": ("fixture.docx", _valid_resume())})
            assert response.status_code == 200, response.text
            assert response.json()["execution_mode"] == "live"
            assert response.json()["report"]["student_profile"]["technical_skills"][0]["name"] == "SQL"
            latest = client.get("/api/analysis/latest").json()["analysis"]
            assert latest["report"]["target_role"] == "Data Analyst"
            assert latest["resume_filename"] == "fixture.docx"
            assert latest["progress"] == []
            assert repository.history(owner)[0]["report"] == response.json()["report"]
    finally:
        app.dependency_overrides.clear()
