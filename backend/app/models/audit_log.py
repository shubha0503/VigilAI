"""Audit event database model."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, JSON_DOCUMENT

if TYPE_CHECKING:
    from app.models.call import Call
    from app.models.evaluation import Evaluation


class AuditLog(CreatedAtMixin, Base):
    """A non-transcript system event, optionally related to a call/evaluation."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_call_created_at", "call_id", "created_at"),
        Index("ix_audit_logs_evaluation_id", "evaluation_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    call_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True
    )
    evaluation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evaluations.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_description: Mapped[str] = mapped_column(Text, nullable=False)
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSON_DOCUMENT, nullable=False, default=dict
    )

    call: Mapped[Call | None] = relationship("Call", back_populates="audit_logs")
    evaluation: Mapped[Evaluation | None] = relationship(
        "Evaluation", back_populates="audit_logs"
    )
