"""Persistence functions for traceable policy violations."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.evaluation import Evaluation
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
