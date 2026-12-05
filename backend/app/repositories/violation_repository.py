"""Persistence functions for traceable policy violations."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.evaluation import Evaluation
from app.models.call import Call
from app.models.policy import Policy
from app.models.violation import Violation


def create_violation(session: Session, violation: Violation) -> Violation:
    """Insert a violation after validating evidence and its policy snapshot.

    Evidence offsets use Python string character positions into the original
    stored transcript. The snapshot must identify the exact immutable policy
    version referenced by ``policy_id``.
    """
    evaluation = session.scalar(
        select(Evaluation)
        .options(joinedload(Evaluation.call))
        .where(Evaluation.id == violation.evaluation_id)
    )
    if evaluation is None:
        raise LookupError("Evaluation does not exist.")

    start = violation.evidence_start_char
    end = violation.evidence_end_char
    transcript = evaluation.call.transcript
    if start < 0 or end <= start or end > len(transcript):
        raise ValueError("Evidence offsets are outside the original transcript.")
    if transcript[start:end] != violation.evidence_text:
        raise ValueError("Evidence text does not match the original transcript span.")

    policy = session.get(Policy, violation.policy_id)
    if policy is None:
        raise LookupError("Policy version does not exist.")
    snapshot_matches = any(
        item.get("policy_id") == str(policy.id)
        and item.get("policy_version") == policy.policy_version
        for item in evaluation.policy_snapshot
    )
    if not snapshot_matches:
        raise ValueError("Policy version is not recorded in the evaluation snapshot.")

    session.add(violation)
    session.flush()
    return violation


def list_violations(
    session: Session,
    *,
    page: int,
    page_size: int,
    severity: str | None = None,
    category: str | None = None,
    review_status: str | None = None,
    search: str | None = None,
    call_id: UUID | None = None,
) -> tuple[list[Violation], int]:
    """Fetch filtered violation rows with policy, call, and evaluation loaded."""
    conditions = []
    if severity:
        conditions.append(Violation.severity == severity)
    if category:
        conditions.append(Violation.violation_category == category)
    if review_status:
        conditions.append(Violation.review_status == review_status)
    if call_id:
        conditions.append(Evaluation.call_id == call_id)
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Policy.policy_name.ilike(pattern),
                Policy.policy_code.ilike(pattern),
                Violation.evidence_text.ilike(pattern),
                Violation.explanation.ilike(pattern),
                Call.external_call_id.ilike(pattern),
            )
        )

    joins = select(Violation).join(Policy).join(Evaluation).join(Call)
    count_statement = (
        select(func.count(Violation.id)).join(Policy).join(Evaluation).join(Call)
    )
    statement = (
        joins.options(
            joinedload(Violation.policy),
            joinedload(Violation.evaluation).joinedload(Evaluation.call),
        )
        .where(*conditions)
        .order_by(Violation.created_at.desc(), Violation.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    total = session.scalar(count_statement.where(*conditions)) or 0
    return list(session.scalars(statement)), total


def get_violation_detail(session: Session, violation_id: UUID) -> Violation | None:
    """Load violation context in one query graph."""
    return session.scalar(
        select(Violation)
        .options(
            joinedload(Violation.policy),
            joinedload(Violation.evaluation).joinedload(Evaluation.call),
        )
        .where(Violation.id == violation_id)
    )
