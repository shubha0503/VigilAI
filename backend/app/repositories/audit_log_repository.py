"""Persistence functions for non-sensitive system audit events."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def create_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
    """Insert an audit event within the caller's transaction.

    Metadata should contain event context (for example status changes or
    policy versions), not transcripts, evidence, credentials, or API keys.
    """
    session.add(audit_log)
    session.flush()
    return audit_log


def get_audit_logs(
    session: Session,
    *,
    call_id: UUID | None = None,
    evaluation_id: UUID | None = None,
    limit: int = 100,
) -> list[AuditLog]:
    """Fetch the newest audit events, optionally filtered by call/evaluation."""
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    statement = select(AuditLog)
    if call_id is not None:
        statement = statement.where(AuditLog.call_id == call_id)
    if evaluation_id is not None:
        statement = statement.where(AuditLog.evaluation_id == evaluation_id)
    return list(
        session.scalars(statement.order_by(AuditLog.created_at.desc(), AuditLog.id).limit(limit))
    )
