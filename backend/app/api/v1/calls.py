"""Versioned call inventory, details, and transcript routes."""

from math import ceil
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.call_repository import count_call_evaluations, get_call_detail, list_calls
from app.schemas.records import CallDetail, CallRead, CallTranscript, Page

router = APIRouter(prefix="/calls", tags=["calls"])


def _call_read(call, evaluation_count: int = 0) -> CallRead:
    return CallRead(
        id=call.id,
        external_call_id=call.external_call_id,
        agent_id=call.agent_id,
        agent_name=call.agent.agent_name,
        agent_type=call.agent.agent_type,
        call_status=call.call_status,
        duration_seconds=call.duration_seconds,
        started_at=call.started_at,
        completed_at=call.completed_at,
        created_at=call.created_at,
        evaluation_count=evaluation_count,
    )


@router.get("", response_model=Page[CallRead], summary="List calls")
def calls_list(
    search: str | None = Query(default=None, max_length=200),
    call_status: Literal["received", "processing", "completed", "failed"] | None = None,
    agent_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
) -> Page[CallRead]:
    rows, total = list_calls(
        session,
        page=page,
        page_size=page_size,
        search=search,
        call_status=call_status,
        agent_id=agent_id,
    )
    return Page[CallRead](
        items=[_call_read(call, count) for call, count in rows],
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get("/{call_id}/transcript", response_model=CallTranscript, summary="Get call transcript")
def call_transcript(call_id: UUID, session: Session = Depends(get_db)) -> CallTranscript:
    call = get_call_detail(session, call_id)
    if call is None:
        raise HTTPException(status_code=404, detail="Call not found.")
    return CallTranscript(call_id=call.id, transcript=call.transcript)


@router.get("/{call_id}", response_model=CallDetail, summary="Get call details")
def call_detail(call_id: UUID, session: Session = Depends(get_db)) -> CallDetail:
    call = get_call_detail(session, call_id)
    if call is None:
        raise HTTPException(status_code=404, detail="Call not found.")
    read_model = _call_read(call, count_call_evaluations(session, call.id))
    return CallDetail(**read_model.model_dump(), transcript=call.transcript)
