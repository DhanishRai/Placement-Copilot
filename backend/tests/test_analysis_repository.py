from uuid import uuid4
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.api.auth import current_user
from app.database.analyses import AnalysisRepository
from app.database.session import get_analyses
from app.main import app
from app.learning.plan import plan_task_keys


def _valid_resume():
    document = Document()
    document.add_paragraph("Synthetic integration fixture: SQL and Excel experience.")
    stream = BytesIO()
    document.save(stream)
    return stream.getvalue()


def _repository(database):
    return AnalysisRepository(database.career_analyses, database.learning_progress,
                              database.learning_journeys, database.learning_assessment_attempts)


def test_saved_reports_and_task_progress_are_isolated_by_user(test_database):
    repository = _repository(test_database)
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
    repository = _repository(test_database)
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

    repository = _repository(test_database)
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

    workflow_calls = []
    async def deterministic_workflow(*args, **kwargs):
        workflow_calls.append((args, kwargs))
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
            learning = client.get(f"/api/analysis/history/{latest['analysis_id']}/learning-plan").json()
            plan = learning["plan"]
            assert len(plan["weeks"]) == 1
            week = plan["weeks"][0]
            assert 2 <= len(week["modules"]) <= 4
            assert len(week["assessment"]) == 10
            assert all(len(question["options"]) == 4 and "answer_index" not in question and "explanation" not in question
                       for question in week["assessment"])
            assert all("assessment_answer" not in concept for module in week["modules"] for concept in module["concepts"])
            assert client.get(f"/api/analysis/history/{latest['analysis_id']}/assessments/1").status_code == 200
            stored_plan = repository.get(owner, __import__("uuid").UUID(latest["analysis_id"]))["learning_plan"]
            questions = stored_plan["weeks"][0]["assessment"]
            submitted = client.post(f"/api/analysis/history/{latest['analysis_id']}/assessments/1", json={
                "answers": [{"question_id": item["id"], "selected_option": item["answer_index"] if index < 7 else (item["answer_index"] + 1) % 4} for index, item in enumerate(questions)],
            })
            assert submitted.status_code == 200
            assert submitted.json()["score"] == 7
            assert submitted.json()["percentage"] == 70
            assert submitted.json()["passed"] is True
            assert len(submitted.json()["answers"]) == 10
            retry = client.post(f"/api/analysis/history/{latest['analysis_id']}/assessments/1", json={
                "answers": [{"question_id": item["id"], "selected_option": item["answer_index"] if index < 6 else (item["answer_index"] + 1) % 4} for index, item in enumerate(questions)],
            })
            assert retry.status_code == 200 and retry.json()["percentage"] == 60 and retry.json()["passed"] is False
            assessment_view = client.get(f"/api/analysis/history/{latest['analysis_id']}/assessments/1").json()
            attempt_list = assessment_view["attempts"]
            assert len(attempt_list) == 2
            assert all("correct_option" not in answer and "answers" not in answer for answer in assessment_view["questions"])
            assert all("answers" not in attempt for attempt in attempt_list)
            reviewed = client.get(f"/api/analysis/history/{latest['analysis_id']}/assessments/1/attempts/{attempt_list[0]['attempt_id']}")
            assert reviewed.status_code == 200 and len(reviewed.json()["answers"]) == 10
            states = [{"task_key": key, "completed": True} for key in plan_task_keys(plan)]
            progress_response = client.put(f"/api/analysis/history/{latest['analysis_id']}/learning-progress", json={
                "plan_version": plan["plan_version"], "completed_tasks": states,
                "last_accessed_module": week["modules"][0]["id"],
            })
            assert progress_response.status_code == 200
            restored = client.get(f"/api/analysis/history/{latest['analysis_id']}/learning-plan").json()
            assert restored["last_accessed_module"] == week["modules"][0]["id"]
            assert all(item["completed"] for item in restored["progress"])
            assert restored["plan"]["weeks"][0]["completed"] is True
            assert all(module["completed"] and module["practical_exercise_completed"] for module in restored["plan"]["weeks"][0]["modules"])
            assert all(concept["completed"] for module in restored["plan"]["weeks"][0]["modules"] for concept in module["concepts"])
            assert restored["assessment_summaries"][0]["attempt_count"] == 2
            assert restored["assessment_summaries"][0]["attempts"][0]["percentage"] == 60
            assert restored["assessment_summaries"][0]["average_percentage"] == 65
            assert client.get(f"/api/analysis/history/{latest['analysis_id']}/learning-plan").json()["plan"]["generated_at"] == plan["generated_at"]
            assert len(workflow_calls) == 1
            app.dependency_overrides[current_user] = lambda: type("User", (), {"id": uuid4()})()
            assert client.get(f"/api/analysis/history/{latest['analysis_id']}/assessments/1").status_code == 404
    finally:
        app.dependency_overrides.clear()
