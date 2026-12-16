import asyncio
import logging

import httpx
import pytest

from app.main import create_app


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGINS", "http://localhost:5173")
    return create_app()


def request(app, method, path, **kwargs):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://test") as client:
            return await client.request(method, path, **kwargs)
    return asyncio.run(send())


def test_health(app):
    result = request(app, "GET", "/api/health", headers={"Origin": "http://localhost:5173"})
    assert result.status_code == 200
    assert result.json() == {"status": "ok", "service": "career-copilot-api"}
    assert result.headers["access-control-allow-origin"] == "http://localhost:5173"


@pytest.mark.parametrize("origin,status", [("http://localhost:5173", 200), ("https://other.invalid", 400)])
def test_preflight(app, origin, status):
    result = request(app, "OPTIONS", "/api/health", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET"})
    assert result.status_code == status
    assert result.headers.get("access-control-allow-origin") == (origin if status == 200 else None)


def test_missing_endpoint(app):
    assert request(app, "POST", "/api/auth/login").status_code == 404


def test_error_redaction(app, caplog):
    @app.get("/failure")
    async def failure():
        raise ValueError("synthetic-marker")

    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        result = request(app, "GET", "/failure?test=synthetic-marker")
    assert result.status_code == 500
    assert result.json() == {"detail": "Internal server error"}
    assert "synthetic-marker" not in caplog.text
