import hashlib
import os
from datetime import timedelta

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import database_url
from app.database import session as db
from app.database.models import User, normalize_email


@pytest.mark.parametrize("setting", [None, "not-a-url", "sqlite:///example", "postgresql+psycopg://host"])
def test_configuration_rejects_invalid(monkeypatch, setting):
    if setting is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", setting)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        database_url()


def test_configuration_loads(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/example")
    assert database_url().database == "example"


def test_migration(connection):
    assert connection.scalar(text("SELECT 1")) == 1
    assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001_users"
    index, = inspect(connection).get_indexes("users")
    assert index["column_names"] == ["email"] and index["unique"]


def user_fields():
    return dict(full_name="Synthetic Student", email=" student@example.invalid ",
                password_hash=hashlib.sha256(os.urandom(32)).hexdigest())


def test_user_lifecycle(connection):
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        user = User(**user_fields())
        session.add(user)
        session.flush()
        identity = user.id
        assert user.is_active
        assert user.created_at.utcoffset() == user.updated_at.utcoffset() == timedelta(0)
        session.expunge_all()
        saved = session.scalar(select(User).where(User.email == normalize_email(" STUDENT@example.invalid ")))
        assert saved.id == identity
        assert saved.email == "student@example.invalid"
        # Give updated_at a known earlier value within this single outer transaction.
        session.execute(text("UPDATE users SET updated_at = '2000-01-01T00:00:00Z' WHERE id = :id"),
                        {"id": identity})
        saved.full_name = "Updated Student"
        session.flush()
        session.refresh(saved)
        assert saved.updated_at.year > 2000


def test_duplicate_and_request_rollback(connection, monkeypatch):
    factory = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(db, "session_factory", lambda: factory)
    dependency = db.get_db()
    session = next(dependency)
    assert session is not None
    session.add(User(**user_fields()))
    session.flush()
    fields = user_fields()
    fields["email"] = "STUDENT@EXAMPLE.INVALID"
    session.add(User(**fields))
    with pytest.raises(IntegrityError) as failure:
        session.flush()
    with pytest.raises(IntegrityError):
        dependency.throw(failure.value)
    assert not session.in_transaction()
    assert connection.scalar(text("SELECT count(*) FROM users")) == 0


@pytest.mark.parametrize("column", ["full_name", "email", "password_hash"])
def test_required_fields(connection, column):
    fields = user_fields()
    del fields[column]
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        session.add(User(**fields))
        with pytest.raises(IntegrityError):
            session.flush()
