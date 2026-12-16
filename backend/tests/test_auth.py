import asyncio
import secrets
from time import time
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import (
    AuthConfigurationError, hash_password, issue_access_token, token_settings,
    verify_access_token, verify_password,
)
from app.database.models import User
from app.database.session import get_db
from app.main import create_app


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")


@pytest.fixture
def api(connection, configured):
    app = create_app()

    def test_session():
        with Session(connection, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
            yield db

    app.dependency_overrides[get_db] = test_session

    def send(method, route, **kwargs):
        async def run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://test") as client:
                return await client.request(method, "/api/auth/" + route, **kwargs)
        return asyncio.run(run())
    return send


@pytest.fixture
def registration():
    return {"email": "  STUDENT@example.org ", "full_name": " Test Student ", "password": secrets.token_urlsafe(24)}


def test_password_hashing():
    password = secrets.token_urlsafe(32)
    hashed = hash_password(password)
    assert hashed.startswith("$argon2id$")
    assert hash_password(password) != hashed
    assert verify_password(password, hashed)
    assert not verify_password("different", hashed)
    for invalid in ("broken", "$argon2id$v=19$m=1,t=1,p=1$x$x"):
        assert not verify_password(password, invalid)


def test_token_round_trip(configured):
    identity = uuid4()
    token, lifetime = issue_access_token(identity)
    assert lifetime == 900
    assert verify_access_token(token) == identity


@pytest.mark.parametrize("setting,value", [
    ("JWT_SECRET_KEY", ""), ("JWT_SECRET_KEY", "weak"), ("JWT_SECRET_KEY", "A" * 44),
    ("ACCESS_TOKEN_EXPIRE_MINUTES", "0"), ("ACCESS_TOKEN_EXPIRE_MINUTES", "invalid"),
])
def test_bad_settings(configured, monkeypatch, setting, value):
    monkeypatch.setenv(setting, value)
    with pytest.raises(AuthConfigurationError):
        token_settings()


def test_signup_login_and_me(api, registration, connection):
    response = api("POST", "signup", json=registration)
    assert response.status_code == 201
    public = response.json()
    assert set(public) == {"id", "email", "full_name", "is_active"}
    assert public["email"] == "student@example.org" and public["full_name"] == "Test Student"
    with Session(connection) as db:
        record = db.get(User, UUID(public["id"]))
        assert record.password_hash.startswith("$argon2id$")
        assert verify_password(registration["password"], record.password_hash)
    login = api("POST", "login", json={k: registration[k] for k in ("email", "password")})
    assert login.status_code == 200
    data = login.json()
    assert data["expires_in"] == 900 and data["token_type"] == "bearer"
    me = api("GET", "me", headers={"Authorization": "Bearer " + data["access_token"]})
    assert me.status_code == 200 and me.json() == public
    assert api("POST", "signup", json={**registration, "email": public["email"]}).status_code == 409


@pytest.mark.parametrize("field,value", [
    ("email", "invalid"), ("email", ""), ("full_name", "  "), ("full_name", "x" * 201),
    ("password", ""), ("password", "short"), ("password", "x" * 129),
])
def test_invalid_signup(api, registration, field, value, caplog):
    result = api("POST", "signup", json={**registration, field: value})
    assert result.status_code == 422
    assert result.json() == {"detail": "Invalid request data"}
    assert registration["password"] not in caplog.text


def test_generic_login_denial(api, registration, connection):
    credentials = {k: registration[k] for k in ("email", "password")}
    unknown = api("POST", "login", json=credentials)
    assert api("POST", "signup", json=registration).status_code == 201
    wrong = api("POST", "login", json={**credentials, "password": "wrong"})
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        db.scalar(select(User)).is_active = False
        db.commit()
    inactive = api("POST", "login", json=credentials)
    assert unknown.status_code == wrong.status_code == inactive.status_code == 401
    assert unknown.json() == wrong.json() == inactive.json()


def test_rate_limit(api, registration):
    credentials = {k: registration[k] for k in ("email", "password")}
    for _ in range(10):
        assert api("POST", "login", json=credentials).status_code == 401
    limited = api("POST", "login", json=credentials)
    assert limited.status_code == 429 and limited.headers["retry-after"] == "60"


def test_invalid_tokens(api):
    key, _ = token_settings()
    now = int(time())
    claims = {"sub": str(uuid4()), "iat": now - 60, "exp": now + 60}
    tokens = ["malformed", jwt.encode({**claims, "exp": now - 1}, key),
              jwt.encode(claims, secrets.token_bytes(32)), jwt.encode(claims, key, algorithm="HS384")]
    for missing in claims:
        tokens.append(jwt.encode({k: v for k, v in claims.items() if k != missing}, key))
    assert api("GET", "me").status_code == 401
    for token in tokens:
        assert api("GET", "me", headers={"Authorization": "Bearer " + token}).status_code == 401


def test_account_rechecked(api, registration, connection):
    public = api("POST", "signup", json=registration).json()
    headers = {"Authorization": "Bearer " + issue_access_token(UUID(public["id"]))[0]}
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        user = db.get(User, UUID(public["id"]))
        user.is_active = False
        db.commit()
        assert api("GET", "me", headers=headers).status_code == 401
        db.delete(user)
        db.commit()
    assert api("GET", "me", headers=headers).status_code == 401


def test_openapi_contract():
    schema = create_app().openapi()
    login = schema["paths"]["/api/auth/login"]["post"]
    assert set(login["requestBody"]["content"]) == {"application/json"}
    assert schema["paths"]["/api/auth/me"]["get"]["security"] == [{"HTTPBearer": []}]
    assert schema["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"
