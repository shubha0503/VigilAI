"""Immutable versioned safety-policy database model."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    event,
    inspect,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedUpdatedAtMixin, JSON_DOCUMENT

if TYPE_CHECKING:
    from app.models.violation import Violation


class Policy(CreatedUpdatedAtMixin, Base):
    """One immutable policy version; edits create a new version row."""

    __tablename__ = "policies"
    __table_args__ = (
        UniqueConstraint("policy_code", "policy_version", name="uq_policies_code_version"),
        CheckConstraint(
            "severity IN ('info', 'low', 'medium', 'high', 'critical')",
            name="valid_severity",
        ),
        Index("ix_policies_active_category", "is_active", "category"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    policy_code: Mapped[str] = mapped_column(String(100), nullable=False)
    policy_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(50), nullable=False)
    policy_definition: Mapped[dict[str, Any]] = mapped_column(
        JSON_DOCUMENT, nullable=False, default=dict
    )
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    violations: Mapped[list[Violation]] = relationship("Violation", back_populates="policy")


@event.listens_for(Policy, "before_update")
def prevent_policy_version_edits(mapper: object, connection: object, policy: Policy) -> None:
    """Require a new version row when policy content changes."""
    del mapper, connection
    immutable_fields = (
        "policy_code",
        "policy_name",
        "description",
        "category",
        "severity",
        "policy_version",
        "policy_definition",
    )
    state = inspect(policy)
    if any(state.attrs[field].history.has_changes() for field in immutable_fields):
        raise ValueError("Policy versions are immutable; create a new version instead.")
