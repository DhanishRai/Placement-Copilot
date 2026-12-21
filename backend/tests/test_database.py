import asyncio
import secrets
from datetime import timedelta
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from app.auth.security import hash_password
from app.database.session import DatabaseUnavailable, connect, mongo_failure_category
from app.main import create_app
from pymongo.errors import ConfigurationError, OperationFailure, ServerSelectionTimeoutError


def test_repository(connection):
    user = connection.create_user("Student", " TEST@example.org ", hash_password("synthetic fixture"))
    assert isinstance(user.id, UUID)
    stored = connection.get_user_by_email(" Test@example.org ")
    assert stored.id == user.id and stored.is_active
    assert stored.created_at.utcoffset() == timedelta(0)
    assert connection.collection.index_information()["uq_users_email"]["unique"]
    with pytest.raises(DuplicateKeyError):
        connection.create_user("Duplicate", "test@example.org", user.password_hash)
    updated = connection.update_user(user.id, full_name="Updated Name")
    assert updated.updated_at >= stored.created_at and updated.full_name == "Updated Name"
    with pytest.raises(ValidationError):
        connection.update_user(user.id, email="invalid")
    assert connection.get_user_by_id(user.id).email == "test@example.org"


def test_lifespan_restart(test_database, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    async def verify():
        app = create_app()
        identity = None
        for _ in range(2):
            async with app.router.lifespan_context(app):
                users = app.state.users
                if identity is None:
                    user = users.create_user("Restart", "restart@example.org", hash_password("fixture password"))
                    identity = user.id
                else:
                    assert users.get_user_by_id(identity).email == "restart@example.org"
            assert app.state.users is None
    asyncio.run(verify())


def test_unavailable_backend(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    monkeypatch.setenv("MONGODB_URI", "mongodb://127.0.0.1:1")
    monkeypatch.setenv("MONGODB_DB_NAME", "career_test_unavailable")

    async def verify():
        app = create_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                assert (await client.get("/api/health")).json() == {"status": "ok", "service": "career-copilot-api"}
                result = await client.post("/api/auth/login", json={"email": "test@example.org", "password": "fixture"})
                assert result.status_code == 503 and "mongodb" not in result.text.lower()
    asyncio.run(verify())


def test_missing_configuration(monkeypatch):
    monkeypatch.delenv("MONGODB_URI", raising=False)
    with pytest.raises(DatabaseUnavailable) as failure:
        connect()
    assert failure.value.category == "missing_configuration"


@pytest.mark.parametrize(("failure", "category"), [
    (ConfigurationError("The DNS query failed during SRV lookup"), "dns_resolution"),
    (ServerSelectionTimeoutError("server selection timed out"), "network_unreachable"),
    (OperationFailure("authentication failed", 18), "authentication_or_authorization"),
    (ValueError("invalid URI"), "invalid_connection_configuration"),
])
def test_mongodb_failures_get_safe_actionable_categories(failure, category):
    assert mongo_failure_category(failure) == category
