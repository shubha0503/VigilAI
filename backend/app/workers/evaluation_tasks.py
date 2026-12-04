"""Celery task wrapper for the existing transactional evaluation workflow."""

from typing import Any
from uuid import UUID

from celery import Task
from celery.exceptions import Retry
from sqlalchemy.exc import DBAPIError, OperationalError

from app.ai_engine.evaluation_orchestrator import EvaluationOrchestrator
from app.core.database import get_session_factory
from app.models.audit_log import AuditLog
from app.repositories.audit_log_repository import (
    create_audit_log,
    get_evaluation_task_result,
)
from app.repositories.call_repository import get_call
from app.schemas.evaluation import EvaluationRunResult
from app.workers.celery_app import celery_app
from app.workers.submission_service import SubmissionLock


class PermanentEvaluationError(Exception):
    """A safe terminal error that should not be retried."""


class EvaluationPersistenceError(Exception):
    """The orchestrator did not persist an evaluation; outer transaction rolls back."""


def _release_lock(call_id: UUID, task_id: str) -> None:
    """Release submission lock when Redis is available; never mask task outcome."""
    try:
        SubmissionLock().release(call_id, task_id)
    except Exception:
        # Expiration is the fallback; a lock release outage must not rewrite a result.
        pass


def execute_evaluation(call_id_text: str, task_id: str) -> dict[str, Any]:
    """Run once in a DB transaction, with durable task idempotency in audit logs."""
    try:
        call_id = UUID(call_id_text)
    except (ValueError, TypeError) as exc:
        raise PermanentEvaluationError("invalid_call_id") from exc

    factory = get_session_factory()
    with factory.begin() as session:
        call = get_call(session, call_id)
        if call is None:
            raise PermanentEvaluationError("call_not_found")

        previous = get_evaluation_task_result(
            session, call_id=call_id, task_id=task_id
        )
        if previous is not None:
            return {
                "call_id": str(call_id),
                "evaluation_id": previous.event_metadata.get("evaluation_id"),
                "evaluation_status": previous.event_metadata.get("evaluation_status"),
                "duplicate_delivery": True,
            }

        result: EvaluationRunResult = EvaluationOrchestrator().evaluate_call(
            session, call_id
        )
        if result.evaluation_id is None:
            raise EvaluationPersistenceError("evaluation_not_persisted")

        create_audit_log(
            session,
            AuditLog(
                call_id=call_id,
                evaluation_id=result.evaluation_id,
                event_type="evaluation_task_finished",
                event_description="Asynchronous evaluation attempt finished.",
                event_metadata={
                    "task_id": task_id,
                    "evaluation_id": str(result.evaluation_id),
                    "evaluation_status": result.status,
                },
            ),
        )
        payload = {
            "call_id": str(call_id),
            "evaluation_id": str(result.evaluation_id),
            "evaluation_status": result.status,
            "duplicate_delivery": False,
        }

    # The transaction is committed before a failed evaluation becomes a Celery failure.
    if result.status != "completed":
        raise PermanentEvaluationError("evaluation_failed")
    return payload


@celery_app.task(
    bind=True,
    name="app.workers.evaluate_call",
    max_retries=3,
    default_retry_delay=5,
    acks_late=True,
)
def evaluate_call_task(self: Task, call_id: str) -> dict[str, Any]:
    """Evaluate a persisted call id; only transient database errors are retried."""
    task_id = str(self.request.id or "")
    try:
        self.update_state(state="PROGRESS", meta={"progress": 10})
        result = execute_evaluation(call_id, task_id)
        self.update_state(state="PROGRESS", meta={"progress": 100})
        _release_lock(UUID(call_id), task_id)
        return result
    except Retry:
        # A retry retains its deduplication lock across attempts.
        raise
    except (OperationalError, DBAPIError) as exc:
        if getattr(exc, "connection_invalidated", False) or isinstance(exc, OperationalError):
            if self.request.retries < self.max_retries:
                raise self.retry(exc=exc, countdown=min(30, 2 ** (self.request.retries + 1)))
        _release_lock(UUID(call_id), task_id)
        raise PermanentEvaluationError("database_unavailable") from exc
    except Exception:
        try:
            _release_lock(UUID(call_id), task_id)
        except (TypeError, ValueError):
            pass
        raise

