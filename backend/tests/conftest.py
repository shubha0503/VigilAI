"""Temporary, per-test SQLite databases with foreign keys enabled."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import build_engine
from app.models import Base


@pytest.fixture
def db_session(tmp_path: Path) -> Iterator[Session]:
    """Create an isolated SQLite file; never read the developer's DATABASE_URL."""
    database_file = tmp_path / "vigilai_test.sqlite3"
    engine = build_engine(f"sqlite+pysqlite:///{database_file}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    with factory() as session:
        yield session
        session.rollback()
    engine.dispose()
