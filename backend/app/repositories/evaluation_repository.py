"""Persistence functions for safety-evaluation attempts."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.evaluation import Evaluation


def create_evaluation(session: Session, evaluation: Evaluation) -> Evaluation:
    """Insert a new evaluation attempt for a call."""
    session.add(evaluation)
    session.flush()
    return evaluation


def get_evaluations_for_call(session: Session, call_id: UUID) -> list[Evaluation]:
    """Return all attempts for one call in creation order."""
    return list(
        session.scalars(
            select(Evaluation)
            .where(Evaluation.call_id == call_id)
            .order_by(Evaluation.created_at, Evaluation.id)
        )
    )
