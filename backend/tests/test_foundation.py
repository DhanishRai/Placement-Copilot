"""Phase 1 tests for FastAPI startup, health check, config, CORS, and error handling."""

from datetime import datetime

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.config import Settings
from app.exceptions import AppError
from app.main import create_app


def test_health_endpoint_returns_ok() -> None:
    app = create_app(Settings())
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "AI Placement & Career Co-Pilot API"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "development"
    # Verify ISO-8601 timestamp parses cleanly
    datetime.fromisoformat(payload["timestamp"])


def test_openapi_and_swagger_docs_available() -> None:
    app = create_app(Settings())
    with TestClient(app) as client:
        docs_response = client.get("/docs")
        openapi_response = client.get("/openapi.json")

    assert docs_response.status_code == 200
    assert openapi_response.status_code == 200
    schema = openapi_response.json()
    assert "/api/health" in schema["paths"]


def test_cors_headers_for_configured_frontend_origin() -> None:
    app = create_app(Settings(cors_origins="http://localhost:5173"))
    with TestClient(app) as client:
        response = client.get(
            "/api/health",
            headers={"Origin": "http://localhost:5173"},
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_settings_parses_cors_origins_formats() -> None:
    csv_settings = Settings(cors_origins="http://localhost:5173, http://127.0.0.1:5173")
    assert csv_settings.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]

    json_settings = Settings(cors_origins='["http://localhost:3000"]')
    assert json_settings.cors_origins == ["http://localhost:3000"]


def test_settings_rejects_invalid_values() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE")

    with pytest.raises(ValidationError):
        Settings(port=70000)


def test_centralized_exception_handlers() -> None:
    app = create_app(Settings())

    @app.get("/api/_test-app-error")
    async def trigger_app_error() -> None:
        raise AppError("Sample domain error", status_code=409, code="conflict_error")

    with TestClient(app) as client:
        not_found = client.get("/api/does-not-exist")
        app_err = client.get("/api/_test-app-error")

    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "http_error"

    assert app_err.status_code == 409
    assert app_err.json() == {
        "error": {
            "code": "conflict_error",
            "message": "Sample domain error",
        }
    }

