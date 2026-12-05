"""Versioned aggregate dashboard analytics."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.records import AnalyticsSummary
from app.services.analytics_service import get_analytics_summary

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary, summary="Get dashboard analytics")
def analytics_summary(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    session: Session = Depends(get_db),
) -> AnalyticsSummary:
    """Return database aggregates for an optional half-open time range."""
    if start_date and end_date and start_date >= end_date:
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="start_date must be before end_date.")
    return get_analytics_summary(session, start_date=start_date, end_date=end_date)
