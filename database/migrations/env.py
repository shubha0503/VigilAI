"""Alembic migration environment using application model metadata."""

from alembic import context

from app.core.config import get_settings
from app.core.database import build_engine
from app.models import Base  # Import all models through the package registry.

config = context.config
target_metadata = Base.metadata


def configured_database_url() -> str:
    """Read the database URL without printing it to logs or migration output."""
    database_url = get_settings().database_url
    if database_url is None:
        raise RuntimeError("DATABASE_URL must be configured before running migrations.")
    return database_url.get_secret_value()


def run_migrations_offline() -> None:
    """Render migration SQL without opening a database connection."""
    context.configure(
        url=configured_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations through a connection using the configured URL."""
    engine = build_engine(configured_database_url(), echo=False)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
