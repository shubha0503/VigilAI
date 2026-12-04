"""Persistence functions for calls and external-call idempotency."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.call import Call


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
