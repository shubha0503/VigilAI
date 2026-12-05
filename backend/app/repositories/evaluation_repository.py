"""Persistence functions for safety-evaluation attempts."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.call import Call
from app.models.evaluation import Evaluation
from app.models.violation import Violation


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


def list_evaluations(
    session: Session,
    *,
    page: int,
    page_size: int,
    evaluation_status: str | None = None,
    risk_level: str | None = None,
    call_id: UUID | None = None,
) -> tuple[list[tuple[Evaluation, int]], int]:
    """Return a paginated history with call references and finding counts."""
    conditions = []
    if evaluation_status:
        conditions.append(Evaluation.evaluation_status == evaluation_status)
    if risk_level:
        conditions.append(Evaluation.risk_level == risk_level)
    if call_id:
        conditions.append(Evaluation.call_id == call_id)
    violation_count = (
        select(func.count(Violation.id))
        .where(Violation.evaluation_id == Evaluation.id)
        .correlate(Evaluation)
        .scalar_subquery()
    )
    statement = (
        select(Evaluation, violation_count)
        .options(joinedload(Evaluation.call))
        .where(*conditions)
        .order_by(Evaluation.created_at.desc(), Evaluation.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    total = session.scalar(select(func.count(Evaluation.id)).where(*conditions)) or 0
    return list(session.execute(statement)), total


def get_evaluation_detail(session: Session, evaluation_id: UUID) -> Evaluation | None:
    """Load call, findings, and policy rows without per-finding queries."""
    return session.scalar(
        select(Evaluation)
        .options(
            joinedload(Evaluation.call),
            selectinload(Evaluation.violations).joinedload(Violation.policy),
        )
        .where(Evaluation.id == evaluation_id)
    )
