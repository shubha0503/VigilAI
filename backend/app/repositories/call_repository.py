"""Persistence functions for calls and external-call idempotency."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.agent import Agent
from app.models.call import Call
from app.models.evaluation import Evaluation


def create_call(session: Session, call: Call) -> Call:
    """Insert a call, returning the existing row for a duplicate external ID.

    The unique database constraint is authoritative. A savepoint lets this
    repository safely recover from a concurrent duplicate without discarding
    other work in the caller's transaction.
    """
    try:
        with session.begin_nested():
            session.add(call)
            session.flush()
    except IntegrityError:
        existing = session.scalar(
            select(Call).where(Call.external_call_id == call.external_call_id)
        )
        if existing is not None:
            return existing
        raise
    return call


def get_call(session: Session, call_id: UUID) -> Call | None:
    """Return one call by its internal UUID."""
    return session.get(Call, call_id)


def get_call_by_external_id(session: Session, external_call_id: str) -> Call | None:
    """Return a call by its provider-supplied idempotency key."""
    return session.scalar(select(Call).where(Call.external_call_id == external_call_id))


def list_calls(
    session: Session,
    *,
    page: int,
    page_size: int,
    search: str | None = None,
    call_status: str | None = None,
    agent_id: UUID | None = None,
) -> tuple[list[tuple[Call, int]], int]:
    """Return a page of calls with agent data and correlated evaluation counts."""
    conditions = []
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(or_(Call.external_call_id.ilike(pattern), Agent.agent_name.ilike(pattern)))
    if call_status:
        conditions.append(Call.call_status == call_status)
    if agent_id:
        conditions.append(Call.agent_id == agent_id)

    count_statement = select(func.count(Call.id)).join(Agent, Agent.id == Call.agent_id)

    eval_count = (
        select(func.count(Evaluation.id))
        .where(Evaluation.call_id == Call.id)
        .correlate(Call)
        .scalar_subquery()
    )
    statement = (
        select(Call, eval_count)
        .join(Agent, Agent.id == Call.agent_id)
        .options(joinedload(Call.agent))
        .where(*conditions)
        .order_by(Call.started_at.desc(), Call.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list(session.execute(statement))
    total = session.scalar(count_statement.where(*conditions)) or 0
    return [(call, count) for call, count in rows], total


def get_call_detail(session: Session, call_id: UUID) -> Call | None:
    """Load a call and its agent in one query for the transcript detail page."""
    return session.scalar(
        select(Call).options(joinedload(Call.agent)).where(Call.id == call_id)
    )


def count_call_evaluations(session: Session, call_id: UUID) -> int:
    """Count evaluation attempts in SQL without materializing their rows."""
    return session.scalar(
        select(func.count(Evaluation.id)).where(Evaluation.call_id == call_id)
    ) or 0
