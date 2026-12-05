"""Versioned APIs for asynchronous evaluation submission and status."""

from math import ceil
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.evaluation import Evaluation
from app.repositories.evaluation_repository import get_evaluation_detail, list_evaluations
from app.schemas.records import EvaluationDetail, EvaluationListItem, Page, ViolationRead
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


def _evaluation_item(evaluation: Evaluation, violation_count: int) -> EvaluationListItem:
    return EvaluationListItem(
        id=evaluation.id,
        call_id=evaluation.call_id,
        external_call_id=evaluation.call.external_call_id,
        evaluation_status=evaluation.evaluation_status,
        risk_score=evaluation.risk_score,
        risk_level=evaluation.risk_level,
        rule_engine_status=evaluation.rule_engine_status,
        llm_evaluation_status=evaluation.llm_evaluation_status,
        violation_count=violation_count,
        policy_snapshot=evaluation.policy_snapshot,
        started_at=evaluation.started_at,
        completed_at=evaluation.completed_at,
        created_at=evaluation.created_at,
    )


def _violation_item(violation) -> ViolationRead:
    return ViolationRead(
        id=violation.id,
        evaluation_id=violation.evaluation_id,
        call_id=violation.evaluation.call.id,
        external_call_id=violation.evaluation.call.external_call_id,
        policy_id=violation.policy.id,
        policy_name=violation.policy.policy_name,
        policy_code=violation.policy.policy_code,
        policy_version=violation.policy.policy_version,
        violation_category=violation.violation_category,
        severity=violation.severity,
        confidence_score=float(violation.confidence_score) if violation.confidence_score is not None else None,
        evidence_text=violation.evidence_text,
        evidence_start_char=violation.evidence_start_char,
        evidence_end_char=violation.evidence_end_char,
        explanation=violation.explanation,
        detection_source=violation.detection_source,
        review_status=violation.review_status,
        created_at=violation.created_at,
    )


@router.get("", response_model=Page[EvaluationListItem], summary="List evaluations")
def evaluations_list(
    evaluation_status: Literal["pending", "running", "completed", "failed"] | None = None,
    risk_level: Literal["none", "low", "medium", "high", "critical"] | None = None,
    call_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> Page[EvaluationListItem]:
    rows, total = list_evaluations(
        session,
        page=page,
        page_size=page_size,
        evaluation_status=evaluation_status,
        risk_level=risk_level,
        call_id=call_id,
    )
    return Page[EvaluationListItem](
        items=[_evaluation_item(evaluation, count) for evaluation, count in rows],
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size) if total else 0,
    )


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


@router.get("/{evaluation_id}", response_model=EvaluationDetail, summary="Get evaluation details")
def evaluation_detail(
    evaluation_id: UUID, session: Session = Depends(get_db)
) -> EvaluationDetail:
    """Return persisted score, status, policy snapshot, and exact findings."""
    evaluation = get_evaluation_detail(session, evaluation_id)
    if evaluation is None:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    item = _evaluation_item(evaluation, len(evaluation.violations))
    return EvaluationDetail(
        **item.model_dump(),
        violations=[_violation_item(violation) for violation in evaluation.violations],
    )
