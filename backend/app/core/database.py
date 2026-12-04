"""SQLAlchemy engine and session helpers."""

from collections.abc import Iterator
from functools import lru_cache

from pydantic import SecretStr
from sqlalchemy import Engine, create_engine as sqlalchemy_create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(database_url: str | SecretStr, *, echo: bool = False) -> Engine:
    """Build an engine without logging credentials or SQL parameters."""
    url = database_url.get_secret_value() if isinstance(database_url, SecretStr) else database_url
    engine = sqlalchemy_create_engine(url, echo=echo, pool_pre_ping=True)

    if engine.dialect.name == "postgresql":

        @event.listens_for(engine, "connect")
        def set_postgres_timezone(dbapi_connection: object, connection_record: object) -> None:
            del connection_record
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            try:
                cursor.execute("SET TIME ZONE 'UTC'")
            finally:
                cursor.close()

    elif engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(dbapi_connection: object, connection_record: object) -> None:
            del connection_record
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create the configured engine lazily, when database access is requested."""
    database_url = get_settings().database_url
    if database_url is None:
        raise RuntimeError("DATABASE_URL must be configured before database access.")
    return build_engine(database_url)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the shared session factory; sessions themselves are not shared."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False, class_=Session)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a session and rolling back uncaught failures.

    Callers should commit explicitly or use ``with session.begin()`` so the
    transaction boundary remains visible at the call site.
    """
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
