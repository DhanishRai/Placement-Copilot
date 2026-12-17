import os
from sqlalchemy.engine import make_url, URL
from sqlalchemy.exc import ArgumentError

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
