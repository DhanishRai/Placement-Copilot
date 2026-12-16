import os
from urllib.parse import urlsplit

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


def frontend_origins() -> list[str]:
    value = os.getenv("FRONTEND_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    origins = []
    for item in value.split(","):
        origin = item.strip().rstrip("/")
        url = urlsplit(origin)
        if (url.scheme not in {"http", "https"} or not url.hostname or url.username
                or url.password or url.path or url.query or url.fragment or "*" in origin):
            raise ValueError("FRONTEND_ORIGINS requires comma-separated HTTP(S) origins")
        origins.append(origin)
    return origins


class DatabaseConfigurationError(ValueError):
    pass


def database_url() -> URL:
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise DatabaseConfigurationError("Set DATABASE_URL in the backend process environment")
    try:
        url = make_url(value)
        if url.drivername == "postgresql+psycopg" and url.host and url.database:
            return url
    except (ArgumentError, ValueError):
        pass
    raise DatabaseConfigurationError("DATABASE_URL requires a postgresql+psycopg URL with a host and database")
