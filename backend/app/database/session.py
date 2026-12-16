"""Database engine, session management, lifecycle, and error handling."""

from collections.abc import Generator
import logging

from fastapi import FastAPI, Request, status
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.exceptions import AppError

logger = logging.getLogger(__name__)


def create_db_engine(database_url: str, *, echo: bool = False) -> Engine:
    """Create a SQLAlchemy engine configured for PostgreSQL or SQLite."""
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=not is_sqlite,
        connect_args=connect_args,
    )

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a bound SQLAlchemy sessionmaker."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def check_db_connection(engine: Engine) -> None:
    """Verify database connectivity with a lightweight SELECT 1 probe."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def init_db(app: FastAPI, settings: Settings) -> None:
    """Initialize SQLAlchemy engine and session factory on app.state."""
    engine = create_db_engine(settings.database_url, echo=settings.database_echo)
    session_factory = create_session_factory(engine)
    app.state.db_engine = engine
    app.state.db_session_factory = session_factory

    if settings.database_url.startswith("sqlite"):
        # Ensure tables exist in local SQLite dev when migrations haven't been run yet
        from app.database.base import Base
        import app.database.models  # noqa: F401

        Base.metadata.create_all(bind=engine)


def close_db(app: FastAPI) -> None:
    """Dispose the SQLAlchemy engine cleanly on application shutdown."""
    engine: Engine | None = getattr(app.state, "db_engine", None)
    if engine is not None:
        engine.dispose()
        logger.info("Database engine disposed")


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a database session per request with rollback and safe error handling."""
    session_factory: sessionmaker[Session] | None = getattr(
        request.app.state, "db_session_factory", None
    )
    if session_factory is None:
        raise AppError(
            "Database is not initialized.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="database_unavailable",
        )

    db = session_factory()
    try:
        yield db
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database operation failed: %s", exc.__class__.__name__)
        raise AppError(
            "A database error occurred. Please try again later.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="database_error",
        ) from exc
    finally:
        db.close()

