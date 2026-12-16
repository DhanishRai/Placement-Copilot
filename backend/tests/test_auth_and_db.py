"""Isolated tests for Phase 2 database models, authentication, and authorization."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from fastapi import Depends
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_record_owner
from app.config import Settings
from app.database.models import AnalysisStatus, CareerAnalysis, CareerReport, User
from app.database.session import check_db_connection, create_db_engine, get_db
from app.main import create_app


@pytest.fixture
def isolated_settings(tmp_path: Path) -> Settings:
    """Provide isolated per-test SQLite database and JWT configuration."""
    db_file = tmp_path / "test_phase2.db"
    return Settings(
        database_url=f"sqlite:///{db_file}",
        jwt_secret_key="test-secret-key-at-least-32-characters-long",
        access_token_expire_minutes=30,
        remember_token_expire_days=7,
    )


@pytest.fixture
def client(isolated_settings: Settings) -> TestClient:
    """Create a FastAPI TestClient backed by an isolated test database."""
    app = create_app(isolated_settings)
    with TestClient(app) as test_client:
        yield test_client


def _signup_user(
    client: TestClient,
    *,
    full_name: str = "Asha Patel",
    email: str = "asha@example.com",
    password: str = "StrongPass123",
) -> dict:
    response = client.post(
        "/api/auth/signup",
        json={"fullName": full_name, "email": email, "password": password},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_successful_registration_and_no_plaintext_password(
    client: TestClient, isolated_settings: Settings
) -> None:
    data = _signup_user(client)
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["full_name"] == "Asha Patel"
    assert data["user"]["email"] == "asha@example.com"
    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]

    engine = create_db_engine(isolated_settings.database_url)
    with Session(engine) as db:
        stored = db.get(User, uuid.UUID(data["user"]["id"]))
        assert stored is not None
        assert stored.password_hash != "StrongPass123"
        assert stored.password_hash.startswith("$2")
    engine.dispose()


def test_duplicate_email_rejection(client: TestClient) -> None:
    _signup_user(client, email="dup@example.com")
    duplicate = client.post(
        "/api/auth/signup",
        json={
            "fullName": "Another User",
            "email": "DUP@example.com",
            "password": "AnotherPassword123",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_already_registered"


def test_successful_login_and_remember_expiry(client: TestClient) -> None:
    _signup_user(client, email="login@example.com", password="LoginPass123")

    normal = client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "LoginPass123", "remember": False},
    )
    remembered = client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "LoginPass123", "remember": True},
    )

    assert normal.status_code == 200
    assert remembered.status_code == 200
    normal_exp = datetime.fromisoformat(normal.json()["expires_at"])
    remembered_exp = datetime.fromisoformat(remembered.json()["expires_at"])
    assert remembered_exp > normal_exp + timedelta(days=6)


def test_incorrect_password_rejection(client: TestClient) -> None:
    _signup_user(client, email="wrongpw@example.com", password="CorrectPass123")
    response = client.post(
        "/api/auth/login",
        json={"email": "wrongpw@example.com", "password": "WrongPassword!"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_invalid_and_expired_credentials_rejected(
    client: TestClient, isolated_settings: Settings
) -> None:
    signup_data = _signup_user(client, email="expired@example.com")
    user_id = signup_data["user"]["id"]

    malformed = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert malformed.status_code == 401
    assert malformed.json()["error"]["code"] == "invalid_token"

    expired_payload = {
        "sub": user_id,
        "jti": str(uuid.uuid4()),
        "type": "access",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload,
        isolated_settings.jwt_secret_key,
        algorithm=isolated_settings.jwt_algorithm,
    )
    expired = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "invalid_token"


def test_authenticated_user_retrieval_and_unauthenticated_rejection(client: TestClient) -> None:
    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401
    assert unauth_me.json()["error"]["code"] == "not_authenticated"

    unauth_logout = client.post("/api/auth/logout")
    assert unauth_logout.status_code == 401

    signup_data = _signup_user(client, email="me@example.com")
    token = signup_data["access_token"]
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "me@example.com"
    assert "password_hash" not in me_resp.json()


def test_logout_revokes_token(client: TestClient) -> None:
    signup_data = _signup_user(client, email="logout@example.com")
    headers = {"Authorization": f"Bearer {signup_data['access_token']}"}

    logout_resp = client.post("/api/auth/logout", headers=headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["message"] == "Successfully logged out."

    after_logout = client.get("/api/auth/me", headers=headers)
    assert after_logout.status_code == 401
    assert after_logout.json()["error"]["code"] == "token_revoked"


def test_cross_user_access_prevention(isolated_settings: Settings) -> None:
    app = create_app(isolated_settings)

    @app.get("/api/_test-analyses/{analysis_id}")
    def read_analysis(
        analysis_id: uuid.UUID,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> dict:
        analysis = db.get(CareerAnalysis, analysis_id)
        assert analysis is not None
        require_record_owner(analysis.user_id, current_user)
        return {"id": str(analysis.id), "target_role": analysis.target_role}

    with TestClient(app) as test_client:
        owner = _signup_user(test_client, email="owner@example.com")
        other = _signup_user(test_client, email="other@example.com")

        with app.state.db_session_factory() as db:
            analysis = CareerAnalysis(
                user_id=uuid.UUID(owner["user"]["id"]),
                target_role="Backend Engineer",
                status=AnalysisStatus.COMPLETED,
                source_filename="resume.pdf",
            )
            db.add(analysis)
            db.flush()
            report = CareerReport(
                analysis_id=analysis.id,
                user_id=analysis.user_id,
                readiness_score=84.5,
                report_payload={"summary": "Strong Python foundation"},
            )
            db.add(report)
            db.commit()
            analysis_id = analysis.id

        owner_resp = test_client.get(
            f"/api/_test-analyses/{analysis_id}",
            headers={"Authorization": f"Bearer {owner['access_token']}"},
        )
        assert owner_resp.status_code == 200
        assert owner_resp.json()["target_role"] == "Backend Engineer"

        other_resp = test_client.get(
            f"/api/_test-analyses/{analysis_id}",
            headers={"Authorization": f"Bearer {other['access_token']}"},
        )
        assert other_resp.status_code == 403
        assert other_resp.json()["error"]["code"] == "forbidden"


def test_career_report_readiness_score_constraint(isolated_settings: Settings) -> None:
    app = create_app(isolated_settings)
    with TestClient(app):
        with app.state.db_session_factory() as db:
            user = User(
                full_name="Constraint User",
                email="constraint@example.com",
                password_hash="hashed",
            )
            db.add(user)
            db.flush()
            analysis = CareerAnalysis(user_id=user.id, target_role="ML Engineer")
            db.add(analysis)
            db.flush()
            invalid_report = CareerReport(
                analysis_id=analysis.id,
                user_id=user.id,
                readiness_score=150.0,
                report_payload={},
            )
            db.add(invalid_report)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()


def test_database_connection_and_session_failures(isolated_settings: Settings) -> None:
    app = create_app(isolated_settings)

    @app.get("/api/_test-db-error")
    def trigger_db_error(_db: Session = Depends(get_db)) -> None:
        raise OperationalError("SELECT 1", {}, Exception("simulated connection drop"))

    with TestClient(app) as test_client:
        db_err_resp = test_client.get("/api/_test-db-error")
        assert db_err_resp.status_code == 503
        assert db_err_resp.json()["error"]["code"] == "database_error"

        # Simulate uninitialized session factory
        original_factory = app.state.db_session_factory
        app.state.db_session_factory = None
        try:
            unavail_resp = test_client.get("/api/_test-db-error")
            assert unavail_resp.status_code == 503
            assert unavail_resp.json()["error"]["code"] == "database_unavailable"
        finally:
            app.state.db_session_factory = original_factory

    bad_engine = create_db_engine("postgresql+psycopg://invalid:invalid@127.0.0.1:1/nonexistent")
    with pytest.raises(SQLAlchemyError):
        check_db_connection(bad_engine)
    bad_engine.dispose()

