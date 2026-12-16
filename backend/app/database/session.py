from collections.abc import Iterator
from functools import cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import database_url


class Base(DeclarativeBase):
    pass


@cache
def get_engine():
    return create_engine(database_url(), pool_pre_ping=True, pool_size=5, max_overflow=5,
                         hide_parameters=True, connect_args={"connect_timeout": 5,
                                                             "options": "-c timezone=UTC"})


@cache
def session_factory():
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    factory = session_factory()
    with factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
