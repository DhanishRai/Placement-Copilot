import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.database import session as db


@pytest.fixture
def connection(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL test database")
    monkeypatch.setenv("DATABASE_URL", url)
    engine = db.get_engine()
    try:
        with engine.connect() as conn:
            outer = conn.begin()
            try:
                schema = "test_" + uuid4().hex
                conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
                conn.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
                assert inspect(conn).get_table_names() == []
                config = Config("alembic.ini")
                config.attributes["connection"] = conn
                command.upgrade(config, "head")
                yield conn
            finally:
                outer.rollback()
    finally:
        engine.dispose()
        db.get_engine.cache_clear()
