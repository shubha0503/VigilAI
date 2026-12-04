"""Policy violation database model with original transcript offsets."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin

if TYPE_CHECKING:
    from app.models.evaluation import Evaluation
    from app.models.policy import Policy


class Violation(CreatedAtMixin, Base):
    """A detected violation tied to an evaluation and exact policy version."""

    __tablename__ = "violations"
    __table_args__ = (
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="confidence_range",
        ),
        CheckConstraint("evidence_start_char >= 0", name="evidence_start_nonnegative"),
        CheckConstraint("evidence_end_char > evidence_start_char", name="evidence_end_after_start"),
        CheckConstraint(
            "detection_source IN ('rule_engine', 'llm', 'hybrid')", name="valid_detection_source"
        ),
        CheckConstraint(
            "review_status IN ('pending', 'confirmed', 'dismissed')", name="valid_review_status"
        ),
        CheckConstraint(
            "severity IN ('info', 'low', 'medium', 'high', 'critical')", name="valid_severity"
        ),
        Index("ix_violations_evaluation_review", "evaluation_id", "review_status"),
        Index("ix_violations_policy_id", "policy_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evaluations.id", ondelete="RESTRICT"), nullable=False
    )
    policy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False
    )
    violation_category: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_start_char: Mapped[int] = mapped_column(nullable=False)
    evidence_end_char: Mapped[int] = mapped_column(nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    detection_source: Mapped[str] = mapped_column(String(20), nullable=False)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    evaluation: Mapped[Evaluation] = relationship("Evaluation", back_populates="violations")
    policy: Mapped[Policy] = relationship("Policy", back_populates="violations")
