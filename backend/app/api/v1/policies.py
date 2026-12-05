"""Versioned policy catalog and immutable version-history routes."""

from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.policy_repository import get_policy_by_id, list_policy_versions
from app.schemas.records import Page, PolicyRead

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("", response_model=Page[PolicyRead], summary="List policy versions")
def policies_list(
    search: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=100),
    severity: str | None = Query(default=None, max_length=20),
    active: bool | None = None,
    policy_code: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> Page[PolicyRead]:
    records, total = list_policy_versions(
        session,
        page=page,
        page_size=page_size,
        search=search,
        category=category,
        severity=severity,
        active=active,
        policy_code=policy_code,
    )
    return Page[PolicyRead](
        items=[PolicyRead.model_validate(record) for record in records],
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get("/{policy_id}", response_model=PolicyRead, summary="Get a policy version")
def policy_detail(policy_id: UUID, session: Session = Depends(get_db)) -> PolicyRead:
    record = get_policy_by_id(session, policy_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Policy version not found.")
    return PolicyRead.model_validate(record)


@router.get("/{policy_code}/versions", response_model=Page[PolicyRead], summary="List policy history")
def policy_versions(
    policy_code: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> Page[PolicyRead]:
    records, total = list_policy_versions(
        session, page=page, page_size=page_size, policy_code=policy_code
    )
    return Page[PolicyRead](
        items=[PolicyRead.model_validate(record) for record in records],
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size) if total else 0,
    )
