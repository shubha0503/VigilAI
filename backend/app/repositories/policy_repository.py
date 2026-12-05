"""Persistence functions for immutable policy versions."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from uuid import UUID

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


def get_policy_by_id(session: Session, policy_id: UUID) -> Policy | None:
    """Return one immutable policy version by its database identifier."""
    return session.get(Policy, policy_id)


def list_policies(session: Session, *, active_only: bool = False) -> list[Policy]:
    """Return policies in stable order, optionally limited to active versions."""
    statement = select(Policy)
    if active_only:
        statement = statement.where(Policy.is_active.is_(True))
    statement = statement.order_by(Policy.policy_code, Policy.policy_version, Policy.id)
    return list(session.scalars(statement))


def list_policy_versions(
    session: Session,
    *,
    page: int,
    page_size: int,
    search: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    active: bool | None = None,
    policy_code: str | None = None,
) -> tuple[list[Policy], int]:
    """Return immutable policy versions in stable, paginated order."""
    conditions = []
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            (Policy.policy_name.ilike(pattern))
            | (Policy.policy_code.ilike(pattern))
            | (Policy.category.ilike(pattern))
        )
    if category:
        conditions.append(Policy.category == category)
    if severity:
        conditions.append(Policy.severity == severity)
    if active is not None:
        conditions.append(Policy.is_active.is_(active))
    if policy_code:
        conditions.append(Policy.policy_code == policy_code)
    statement = (
        select(Policy)
        .where(*conditions)
        .order_by(Policy.policy_code, Policy.policy_version, Policy.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    total = session.scalar(select(func.count(Policy.id)).where(*conditions)) or 0
    return list(session.scalars(statement)), total
