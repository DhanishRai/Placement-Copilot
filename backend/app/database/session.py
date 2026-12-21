import logging
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit, parse_qsl

from fastapi import Request
from pymongo import MongoClient
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError, ServerSelectionTimeoutError
from starlette.concurrency import run_in_threadpool

from .users import UserRepository
from .analyses import AnalysisRepository

logger = logging.getLogger("uvicorn.error")


class DatabaseUnavailable(Exception):
    def __init__(self, category: str = "unavailable"):
        self.category = category
        super().__init__(category)


def mongo_failure_category(exc: Exception) -> str:
    """Classify a Mongo failure without logging its message or connection URI."""
    chain = []
    current = exc
    seen = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__

    names = " ".join(type(item).__name__.casefold() for item in chain)
    # Inspect messages only in memory to classify PyMongo's SRV resolution errors.
    details = " ".join(str(item).casefold() for item in chain)
    if any(term in details for term in ("dns", "srv", "resolution lifetime", "query name does not exist")):
        return "dns_resolution"
    if any(term in names for term in ("authentication", "operationfailure")):
        if any(isinstance(item, OperationFailure) and getattr(item, "code", None) in {13, 18}
               for item in chain):
            return "authentication_or_authorization"
        if "authentication" in names:
            return "authentication_or_authorization"
    if any(term in names for term in ("ssl", "tls", "certificate")) or any(
        term in details for term in ("tlsv", "certificate verify failed", "ssl handshake")
    ):
        return "tls_handshake"
    if any(isinstance(item, ServerSelectionTimeoutError) for item in chain) or any(
        term in names for term in ("timeout", "network", "connectionfailure")
    ):
        return "network_unreachable"
    if any(isinstance(item, ConfigurationError) for item in chain) or isinstance(exc, ValueError):
        return "invalid_connection_configuration"
    if any(isinstance(item, OperationFailure) for item in chain):
        return "database_operation_or_permissions"
    if any(isinstance(item, PyMongoError) for item in chain):
        return "mongodb_unavailable"
    return "database_initialization"


def _mongo_failure_hint(category: str) -> str:
    return {
        "missing_configuration": "Set MONGODB_URI and MONGODB_DB_NAME in the backend process environment or backend/.env.",
        "invalid_connection_configuration": "Check the MongoDB URI format and backend database settings.",
        "dns_resolution": "MongoDB SRV DNS lookup failed. Check DNS and network access from the backend machine, then verify the Atlas cluster hostname.",
        "network_unreachable": "MongoDB could not be reached. Check outbound access to the cluster and its configured IP access list.",
        "authentication_or_authorization": "MongoDB rejected the configured database credentials or permissions. Check the Atlas database user and its roles.",
        "tls_handshake": "The secure MongoDB connection could not be verified. Check the system clock, certificate store and TLS configuration.",
        "database_operation_or_permissions": "MongoDB rejected a database operation. Check database permissions and required indexes.",
        "mongodb_unavailable": "MongoDB did not complete its startup check. Check cluster health and backend connectivity.",
    }.get(category, "MongoDB initialization failed. Check backend configuration and cluster availability.")


def connect():
    uri = os.environ.get("MONGODB_URI")
    name = os.environ.get("MONGODB_DB_NAME")
    if not uri or not name or name in {"admin", "config", "local"}:
        raise DatabaseUnavailable("missing_configuration")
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
    except (ValueError, PyMongoError) as exc:
        if client is not None:
            client.close()
        raise DatabaseUnavailable(mongo_failure_category(exc)) from None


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
        except DatabaseUnavailable as exc:
            logger.error("MongoDB startup check failed [%s]. %s",
                         exc.category, _mongo_failure_hint(exc.category))
        except PyMongoError as exc:
            category = mongo_failure_category(exc)
            logger.error("MongoDB startup check failed [%s]. %s",
                         category, _mongo_failure_hint(category))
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
