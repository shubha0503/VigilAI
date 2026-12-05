"""Database-side analytics aggregation for dashboard metrics."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.call import Call
from app.models.evaluation import Evaluation
from app.models.violation import Violation
from app.schemas.records import AnalyticsSummary, CountBucket, RiskBucket

EVALUATION_STATES = ("pending", "running", "completed", "failed")
RISK_LEVELS = ("none", "low", "medium", "high", "critical")
SEVERITIES = ("info", "low", "medium", "high", "critical")


def get_analytics_summary(
    session: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> AnalyticsSummary:
    """Aggregate totals and grouped distributions without loading records."""
    call_filter = _date_filter(Call.created_at, start_date, end_date)
    evaluation_filter = _date_filter(Evaluation.created_at, start_date, end_date)
    violation_filter = _date_filter(Violation.created_at, start_date, end_date)
    total_calls = session.scalar(select(func.count(Call.id)).where(*call_filter)) or 0
    total_evaluations = (
        session.scalar(select(func.count(Evaluation.id)).where(*evaluation_filter)) or 0
    )
    total_violations = (
        session.scalar(select(func.count(Violation.id)).where(*violation_filter)) or 0
    )
    critical_violations = (
        session.scalar(
            select(func.count(Violation.id)).where(
                *violation_filter, Violation.severity == "critical"
            )
        )
        or 0
    )
    average = session.scalar(
        select(func.avg(Evaluation.risk_score)).where(*evaluation_filter)
    )

    risk_counts = dict(
        session.execute(
            select(Evaluation.risk_level, func.count(Evaluation.id))
            .where(*evaluation_filter)
            .group_by(Evaluation.risk_level)
        ).all()
    )
    status_counts = dict(
        session.execute(
            select(Evaluation.evaluation_status, func.count(Evaluation.id))
            .where(*evaluation_filter)
            .group_by(Evaluation.evaluation_status)
        ).all()
    )
    severity_counts = dict(
        session.execute(
            select(Violation.severity, func.count(Violation.id))
            .where(*violation_filter)
            .group_by(Violation.severity)
        ).all()
    )
    category_counts = session.execute(
        select(Violation.violation_category, func.count(Violation.id))
        .where(*violation_filter)
        .group_by(Violation.violation_category)
        .order_by(Violation.violation_category)
    ).all()

    return AnalyticsSummary(
        total_calls=total_calls,
        total_evaluations=total_evaluations,
        total_violations=total_violations,
        critical_violations=critical_violations,
        average_risk_score=float(average) if average is not None else None,
        risk_distribution=[
            RiskBucket(risk_level=level, count=risk_counts.get(level, 0))
            for level in RISK_LEVELS
        ]
        + ([RiskBucket(risk_level="unscored", count=risk_counts.get(None, 0))] if risk_counts.get(None) else []),
        evaluation_status_distribution=[
            CountBucket(name=state, count=status_counts.get(state, 0))
            for state in EVALUATION_STATES
        ],
        violations_by_severity=[
            CountBucket(name=severity, count=severity_counts.get(severity, 0))
            for severity in SEVERITIES
        ],
        policy_category_breakdown=[
            CountBucket(name=category, count=count) for category, count in category_counts
        ],
    )


def _date_filter(column, start_date: datetime | None, end_date: datetime | None):
    conditions = []
    if start_date:
        conditions.append(column >= start_date)
    if end_date:
        conditions.append(column < end_date)
    return conditions
