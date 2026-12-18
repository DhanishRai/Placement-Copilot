"""Offline API checks for authentication, upload boundaries, and synthetic mode."""
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.main import app
from app.api.auth import current_user
from app.workflow.exceptions import MarketProviderFailureError


def _docx():
    document = Document()
    document.add_paragraph("Fictional test student. SQL and Excel skills.")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_analysis_requires_authentication():
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/api/analysis/demo")
    assert response.status_code == 401


def test_demo_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("CAREER_DEMO_ENABLED", raising=False)
    app.dependency_overrides[current_user] = lambda: object()
    try:
        response = TestClient(app).post("/api/analysis/demo")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 404


def test_demo_returns_explicit_synthetic_report(monkeypatch):
    monkeypatch.setenv("CAREER_DEMO_ENABLED", "true")
    app.dependency_overrides[current_user] = lambda: object()
    try:
        response = TestClient(app).post("/api/analysis/demo")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["execution_mode"] == "synthetic_demo"
    assert body["data_mode"] == "synthetic"
    assert body["report"]["readiness_score"] is None
    assert "fictional" in str(body["report"]).lower()


def test_live_rejects_missing_consent_and_invalid_file(monkeypatch):
    monkeypatch.setenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "true")
    app.dependency_overrides[current_user] = lambda: object()
    try:
        client = TestClient(app)
        fields = {"target_role": "Data Analyst", "consent_external_processing": "false"}
        denied = client.post("/api/analysis", data=fields,
                             files={"resume": ("test.docx", _docx())})
        fields["consent_external_processing"] = "true"
        invalid = client.post("/api/analysis", data=fields,
                              files={"resume": ("test.pdf", b"invalid")})
    finally:
        app.dependency_overrides.clear()
    assert denied.status_code == 422
    assert invalid.status_code == 422


def test_disabled_live_gate_still_reports_invalid_upload(monkeypatch):
    monkeypatch.setenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "false")
    app.dependency_overrides[current_user] = lambda: object()
    try:
        client = TestClient(app)
        fields = {"target_role": "Data Analyst", "consent_external_processing": "true"}
        invalid = client.post("/api/analysis", data=fields,
                              files={"resume": ("invalid.pdf", b"invalid")})
        valid = client.post("/api/analysis", data=fields,
                            files={"resume": ("fictional.docx", _docx())})
    finally:
        app.dependency_overrides.clear()
    assert invalid.status_code == 422
    assert valid.status_code == 503
    assert valid.json()["detail"] == "Live market analysis is disabled by the operator."


def test_live_valid_docx_reaches_canonical_workflow(monkeypatch):
    from app.api import analysis
    monkeypatch.setenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "true")
    calls = []

    async def fake_workflow(*args, **kwargs):
        calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(analysis, "run_career_workflow_async", fake_workflow)
    monkeypatch.setattr(analysis, "serialize_career_report", lambda _: {
        "data_mode": "live", "readiness_score": None, "market_research": {"sample_size": 2},
    })
    app.dependency_overrides[current_user] = lambda: object()
    try:
        response = TestClient(app).post("/api/analysis", data={
            "target_role": "Data Analyst", "location": "India",
            "study_hours_per_week": "6", "consent_external_processing": "true",
        }, files={"resume": ("fictional.docx", _docx())})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["execution_mode"] == "live"
    assert response.json()["report"]["readiness_score"] is None
    assert len(calls) == 1
    assert calls[0][1]["allow_synthetic_data"] is False
    assert calls[0][1]["use_llm"] is False


def test_live_provider_failure_cannot_fall_back_to_demo(monkeypatch):
    from app.api import analysis
    monkeypatch.setenv("MARKET_ANALYSIS_ALLOW_LIVE_LLM", "true")
    monkeypatch.setenv("CAREER_DEMO_ENABLED", "true")

    async def failed_workflow(*args, **kwargs):
        raise MarketProviderFailureError("private upstream detail")

    monkeypatch.setattr(analysis, "run_career_workflow_async", failed_workflow)
    app.dependency_overrides[current_user] = lambda: object()
    try:
        response = TestClient(app).post("/api/analysis", data={
            "target_role": "Data Analyst", "consent_external_processing": "true",
        }, files={"resume": ("fictional.docx", _docx())})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert "private upstream detail" not in response.text
