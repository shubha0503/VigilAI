"""Versioned APIs for asynchronous evaluation submission and status."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.tasks import (
    EvaluationTaskRequest,
    EvaluationTaskStatus,
    EvaluationTaskSubmission,
)
from app.services.evaluation_task_service import (
    BackgroundProcessingUnavailable,
    EvaluationCallNotFound,
    get_task_status,
    submit_evaluation,
)

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


@router.post(
    "",
    response_model=EvaluationTaskSubmission,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit an asynchronous call evaluation",
)
def create_evaluation_task(
    payload: EvaluationTaskRequest,
    request: Request,
    session: Session = Depends(get_db),
) -> EvaluationTaskSubmission:
    """Accept an existing call identifier and enqueue the worker task."""
    try:
        return submit_evaluation(
            call_id=payload.call_id, session=session, settings=request.app.state.settings
        )
    except EvaluationCallNotFound as exc:
        raise HTTPException(status_code=404, detail="Call not found.") from exc
    except BackgroundProcessingUnavailable as exc:
        raise HTTPException(status_code=503, detail="Background processing is unavailable.") from exc


@router.get(
    "/tasks/{task_id}",
    response_model=EvaluationTaskStatus,
    summary="Get evaluation task status",
)
def evaluation_task_status(task_id: str) -> EvaluationTaskStatus:
    """Return a sanitized Celery task status."""
    return get_task_status(task_id)
