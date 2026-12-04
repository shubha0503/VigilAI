"""Safety evaluation database model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, JSON_DOCUMENT, utc_now

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.call import Call
    from app.models.violation import Violation

EVALUATION_STATES = "'pending', 'running', 'completed', 'failed'"
COMPONENT_STATES = "'pending', 'running', 'completed', 'failed', 'skipped'"


class Evaluation(CreatedAtMixin, Base):
    """One evaluation attempt; retry attempts are separate rows."""

    __tablename__ = "evaluations"
    __table_args__ = (
        CheckConstraint(f"evaluation_status IN ({EVALUATION_STATES})", name="valid_status"),
        CheckConstraint(f"rule_engine_status IN ({COMPONENT_STATES})", name="valid_rule_status"),
        CheckConstraint(f"llm_evaluation_status IN ({COMPONENT_STATES})", name="valid_llm_status"),
        CheckConstraint(
            "risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 100)",
            name="risk_score_range",
        ),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at", name="completed_after_started"
        ),
        Index("ix_evaluations_call_started_at", "call_id", "started_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="RESTRICT"), nullable=False
    )
    evaluation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    risk_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rule_engine_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    llm_evaluation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    policy_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON_DOCUMENT, nullable=False, default=list
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    call: Mapped[Call] = relationship("Call", back_populates="evaluations")
    violations: Mapped[list[Violation]] = relationship("Violation", back_populates="evaluation")
    audit_logs: Mapped[list[AuditLog]] = relationship("AuditLog", back_populates="evaluation")
