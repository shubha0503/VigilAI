"""Persistence functions for immutable policy versions."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.policy import Policy


def create_policy_version(session: Session, policy: Policy) -> Policy:
    """Insert a new policy version; an existing version is never updated."""
    session.add(policy)
    session.flush()
    return policy


def get_policy_version(session: Session, policy_code: str, version: str) -> Policy | None:
    """Return the exact version identified by policy code and version string."""
    return session.scalar(
        select(Policy).where(
            Policy.policy_code == policy_code,
            Policy.policy_version == version,
        )
    )


def list_policies(session: Session, *, active_only: bool = False) -> list[Policy]:
    """Return policies in stable order, optionally limited to active versions."""
    statement = select(Policy)
    if active_only:
        statement = statement.where(Policy.is_active.is_(True))
    statement = statement.order_by(Policy.policy_code, Policy.policy_version, Policy.id)
    return list(session.scalars(statement))
