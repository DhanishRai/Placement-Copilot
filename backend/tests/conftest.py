import os
from uuid import uuid4

import pytest

from app.database.session import connect
from app.database.users import UserRepository


@pytest.fixture
def test_database(monkeypatch):
    uri = os.getenv("TEST_MONGODB_URI")
    if not uri:
        pytest.skip("Set TEST_MONGODB_URI to a dedicated MongoDB test deployment")
    name = "career_test_" + uuid4().hex
    monkeypatch.setenv("MONGODB_URI", uri)
    monkeypatch.setenv("MONGODB_DB_NAME", name)
    client, db = connect()
    try:
        assert not db.list_collection_names()
        yield db
    finally:
        client.close()


@pytest.fixture
def connection(test_database):
    users = UserRepository(test_database.users)
    users.ensure_indexes()
    return users
