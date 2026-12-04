"""Voice-agent conversation/call database model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.agent import Agent
from app.models.base import Base, CreatedAtMixin, utc_now

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.evaluation import Evaluation


class Call(CreatedAtMixin, Base):
    """A unique external conversation and its source transcript."""

    __tablename__ = "calls"
    __table_args__ = (
        CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="duration_nonnegative"),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at", name="completed_after_started"
        ),
        CheckConstraint(
            "call_status IN ('received', 'processing', 'completed', 'failed')",
            name="valid_status",
        ),
        Index("ix_calls_agent_started_at", "agent_id", "started_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    external_call_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    agent_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False
    )
    transcript: Mapped[str] = mapped_column(Text, nullable=False)
    call_status: Mapped[str] = mapped_column(String(32), nullable=False, default="received")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    agent: Mapped[Agent] = relationship("Agent", back_populates="calls")
    evaluations: Mapped[list[Evaluation]] = relationship("Evaluation", back_populates="call")
    audit_logs: Mapped[list[AuditLog]] = relationship("AuditLog", back_populates="call")
