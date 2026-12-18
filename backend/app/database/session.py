import logging
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit, parse_qsl

from fastapi import Request
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from .users import UserRepository
from .analyses import AnalysisRepository

logger = logging.getLogger("uvicorn.error")


class DatabaseUnavailable(Exception):
    pass


def connect():
    uri = os.environ.get("MONGODB_URI")
    name = os.environ.get("MONGODB_DB_NAME")
    if not uri or not name or name in {"admin", "config", "local"}:
        raise DatabaseUnavailable("Configure MONGODB_URI and MONGODB_DB_NAME")
    client = None
    try:
        address = urlsplit(uri)
        options = {key.lower(): value.lower() for key, value in parse_qsl(address.query)}
        if any(options.get(key) == "true" for key in
               ("tlsinsecure", "tlsallowinvalidcertificates", "tlsallowinvalidhostnames")):
            raise ValueError("Unsafe TLS settings")
        local = address.scheme == "mongodb" and address.hostname in {"127.0.0.1", "localhost", "::1"} and "," not in address.netloc
        tls_options = {} if local else {"tls": True}
        client = MongoClient(uri, tz_aware=True, uuidRepresentation="standard",
                             serverSelectionTimeoutMS=5000, connectTimeoutMS=5000, timeoutMS=10000,
                             **tls_options)
        db = client[name]
        db.command("ping")
        return client, db
    except (ValueError, PyMongoError):
        if client is not None:
            client.close()
        raise DatabaseUnavailable("MongoDB connection failed") from None


@asynccontextmanager
async def database_lifespan(app):
    client = None
    app.state.users = None
    app.state.analyses = None
    try:
        try:
            client, db = await run_in_threadpool(connect)
            users = UserRepository(db.users)
            analyses = AnalysisRepository(db.career_analyses, db.learning_progress,
                                          db.learning_journeys, db.learning_assessment_attempts)
            await run_in_threadpool(users.ensure_indexes)
            await run_in_threadpool(analyses.ensure_indexes)
            app.state.users = users
            app.state.analyses = analyses
        except (DatabaseUnavailable, PyMongoError):
            logger.error("MongoDB unavailable. Check backend configuration, connectivity and indexes.")
        yield
    finally:
        app.state.users = None
        app.state.analyses = None
        if client is not None:
            await run_in_threadpool(client.close)


def get_users(request: Request) -> UserRepository:
    users = getattr(request.app.state, "users", None)
    if users is None:
        raise DatabaseUnavailable
    return users


def get_analyses(request: Request) -> AnalysisRepository:
    repository = getattr(request.app.state, "analyses", None)
    if repository is None:
        raise DatabaseUnavailable
    return repository
