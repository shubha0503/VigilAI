"""Versioned violation explorer routes with database-side filters."""

from math import ceil
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.violation_repository import get_violation_detail, list_violations
from app.schemas.records import Page, ViolationRead

router = APIRouter(prefix="/violations", tags=["violations"])


def _violation_read(violation) -> ViolationRead:
    policy = violation.policy
    call = violation.evaluation.call
    return ViolationRead(
        id=violation.id,
        evaluation_id=violation.evaluation_id,
        call_id=call.id,
        external_call_id=call.external_call_id,
        policy_id=policy.id,
        policy_name=policy.policy_name,
        policy_code=policy.policy_code,
        policy_version=policy.policy_version,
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


@router.get("", response_model=Page[ViolationRead], summary="List violations")
def violations_list(
    severity: Literal["info", "low", "medium", "high", "critical"] | None = None,
    category: str | None = Query(default=None, max_length=100),
    review_status: Literal["pending", "confirmed", "dismissed"] | None = None,
    search: str | None = Query(default=None, max_length=200),
    call_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> Page[ViolationRead]:
    records, total = list_violations(
        session,
        page=page,
        page_size=page_size,
        severity=severity,
        category=category,
        review_status=review_status,
        search=search,
        call_id=call_id,
    )
    return Page[ViolationRead](
        items=[_violation_read(item) for item in records],
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get("/{violation_id}", response_model=ViolationRead, summary="Get violation details")
def violation_detail(violation_id: UUID, session: Session = Depends(get_db)) -> ViolationRead:
    record = get_violation_detail(session, violation_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Violation not found.")
    return _violation_read(record)
