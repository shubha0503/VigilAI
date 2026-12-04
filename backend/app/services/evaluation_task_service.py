"""Submission and sanitized status lookups for asynchronous evaluations."""

from typing import Any
from uuid import UUID, uuid4

from celery.result import AsyncResult

from app.core.config import Settings
from app.repositories.call_repository import get_call
from app.schemas.tasks import EvaluationTaskStatus, EvaluationTaskSubmission
from app.workers.celery_app import celery_app
from app.workers.evaluation_tasks import evaluate_call_task
from app.workers.submission_service import SubmissionLock


class BackgroundProcessingUnavailable(RuntimeError):
    """Redis broker/result backend are not configured or unreachable."""


class EvaluationCallNotFound(LookupError):
    """Requested call ID does not exist."""


def submit_evaluation(
    *, call_id: UUID, session: Any, settings: Settings
) -> EvaluationTaskSubmission:
    """Deduplicate by call ID, then enqueue only the call ID as JSON."""
    if get_call(session, call_id) is None:
        raise EvaluationCallNotFound
    if not settings.background_processing_configured:
        raise BackgroundProcessingUnavailable

    try:
        lock = SubmissionLock()
        task_id = str(uuid4())
        existing_task_id = lock.claim(call_id, task_id)
    except Exception as exc:
        raise BackgroundProcessingUnavailable from exc
    if existing_task_id:
        return EvaluationTaskSubmission(
            task_id=existing_task_id, call_id=call_id, state="PENDING", duplicate=True
        )
    try:
        evaluate_call_task.apply_async(args=[str(call_id)], task_id=task_id)
    except Exception as exc:
        try:
            lock.release(call_id, task_id)
        except Exception:
            pass
        raise BackgroundProcessingUnavailable from exc
    return EvaluationTaskSubmission(task_id=task_id, call_id=call_id, state="PENDING")


def get_task_status(task_id: str) -> EvaluationTaskStatus:
    """Map Celery's result without exposing exception messages or tracebacks."""
    if not task_id or len(task_id) > 128:
        return EvaluationTaskStatus(task_id=task_id or "unknown", state="UNKNOWN", error="task_not_found")
    try:
        result: AsyncResult = celery_app.AsyncResult(task_id)
        state = result.state
        info = result.info
        if state == "SUCCESS" and isinstance(info, dict):
            evaluation_id = info.get("evaluation_id")
            safe_result = {
                key: info[key]
                for key in ("call_id", "evaluation_id", "evaluation_status", "duplicate_delivery")
                if key in info
            }
            return EvaluationTaskStatus(
                task_id=task_id,
                state=state,
                progress=100,
                evaluation_id=UUID(evaluation_id) if evaluation_id else None,
                result=safe_result,
            )
        if state == "PROGRESS":
            progress = info.get("progress") if isinstance(info, dict) else None
            return EvaluationTaskStatus(task_id=task_id, state=state, progress=progress)
        if state == "FAILURE":
            return EvaluationTaskStatus(task_id=task_id, state=state, error="task_failed")
        if state == "REVOKED":
            return EvaluationTaskStatus(task_id=task_id, state=state, error="task_unavailable")
        return EvaluationTaskStatus(task_id=task_id, state=state)
    except Exception:
        return EvaluationTaskStatus(
            task_id=task_id, state="UNAVAILABLE", error="task_unavailable"
        )
