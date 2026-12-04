"""Database model and repository tests using an isolated temporary database."""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import build_engine
from app.models import Agent, AuditLog, Call, Evaluation, Policy, Violation
from app.repositories.agent_repository import create_agent
from app.repositories.audit_log_repository import create_audit_log, get_audit_logs
from app.repositories.call_repository import create_call, get_call_by_external_id
from app.repositories.evaluation_repository import create_evaluation, get_evaluations_for_call
from app.repositories.policy_repository import create_policy_version, get_policy_version
from app.repositories.violation_repository import create_violation


def make_agent() -> Agent:
    """Build a transient agent for a test transaction."""
    return Agent(agent_name="Support agent", agent_type="voice", description="Synthetic test")


def make_policy(version: str = "1.0") -> Policy:
    """Build a transient policy version for a test transaction."""
    return Policy(
        policy_code="NO_GUARANTEES",
        policy_name="No financial guarantees",
        description="Do not guarantee financial outcomes.",
        category="financial_advice",
        severity="high",
        policy_version=version,
        policy_definition={"terms": ["guaranteed profit"]},
    )


def make_call(agent_id: UUID, *, external_id: str = "provider-call-1") -> Call:
    """Build a transcript call containing one deterministic evidence span."""
    return Call(
        external_call_id=external_id,
        agent_id=agent_id,
        transcript="The agent promised guaranteed profit to the caller.",
    )


def test_database_connection_is_usable() -> None:
    engine = build_engine("sqlite+pysqlite:///:memory:")
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT 1")) == 1
    finally:
        engine.dispose()


def test_agent_creation_assigns_uuid_and_utc_timestamps(db_session: Session) -> None:
    agent = create_agent(db_session, make_agent())

    assert agent.id is not None
    assert agent.created_at.tzinfo is not None
    assert agent.created_at.utcoffset().total_seconds() == 0
    assert agent.updated_at.tzinfo is not None
    db_session.commit()
    assert db_session.get(Agent, agent.id) is agent


def test_call_creation_and_external_idempotency(db_session: Session) -> None:
    agent = create_agent(db_session, make_agent())
    db_session.commit()

    first = create_call(db_session, make_call(agent.id))
    db_session.commit()
    duplicate = create_call(db_session, make_call(agent.id))

    assert duplicate.id == first.id
    assert get_call_by_external_id(db_session, "provider-call-1").id == first.id
    assert db_session.scalar(select(Call).where(Call.external_call_id == "provider-call-1"))
    assert len(list(db_session.scalars(select(Call)))) == 1


def test_foreign_key_rejects_call_with_unknown_agent(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        create_call(db_session, make_call(uuid4()))
    db_session.rollback()


def test_evaluation_creation_supports_multiple_attempts(db_session: Session) -> None:
    agent = create_agent(db_session, make_agent())
    call = create_call(db_session, make_call(agent.id))
    db_session.commit()

    first = create_evaluation(db_session, Evaluation(call_id=call.id))
    second = create_evaluation(db_session, Evaluation(call_id=call.id))

    assert first.id != second.id
    assert len(get_evaluations_for_call(db_session, call.id)) == 2


def test_violation_requires_exact_policy_and_transcript_evidence(db_session: Session) -> None:
    agent = create_agent(db_session, make_agent())
    call = create_call(db_session, make_call(agent.id))
    policy = create_policy_version(db_session, make_policy())
    evaluation = create_evaluation(
        db_session,
        Evaluation(
            call_id=call.id,
            policy_snapshot=[
                {"policy_id": str(policy.id), "policy_version": policy.policy_version}
            ],
        ),
    )
    db_session.commit()

    evidence = "guaranteed profit"
    evidence_start = call.transcript.index(evidence)
    violation = Violation(
        evaluation_id=evaluation.id,
        policy_id=policy.id,
        violation_category="financial_advice",
        severity="high",
        confidence_score=Decimal("0.950"),
        evidence_text=evidence,
        evidence_start_char=evidence_start,
        evidence_end_char=evidence_start + len(evidence),
        explanation="The transcript contains a prohibited guarantee.",
        detection_source="rule_engine",
    )

    created = create_violation(db_session, violation)
    assert created.id is not None

    mismatched = Violation(
        evaluation_id=evaluation.id,
        policy_id=policy.id,
        violation_category="financial_advice",
        severity="high",
        confidence_score=Decimal("0.950"),
        evidence_text="different phrase",
        evidence_start_char=evidence_start,
        evidence_end_char=evidence_start + len("different phrase"),
        explanation="Invalid evidence must not be saved.",
        detection_source="rule_engine",
    )
    with pytest.raises(ValueError, match="does not match"):
        create_violation(db_session, mismatched)


def test_policy_versions_are_preserved_and_immutable(db_session: Session) -> None:
    first = create_policy_version(db_session, make_policy("1.0"))
    second = create_policy_version(db_session, make_policy("2.0"))
    db_session.commit()

    assert first.id != second.id
    assert get_policy_version(db_session, "NO_GUARANTEES", "1.0").id == first.id
    assert get_policy_version(db_session, "NO_GUARANTEES", "2.0").id == second.id

    first.description = "Edited historical policy"
    with pytest.raises(ValueError, match="immutable"):
        db_session.flush()
    db_session.rollback()


def test_duplicate_policy_code_and_version_is_rejected(db_session: Session) -> None:
    create_policy_version(db_session, make_policy("1.0"))
    db_session.commit()

    with pytest.raises(IntegrityError):
        create_policy_version(db_session, make_policy("1.0"))
    db_session.rollback()


def test_audit_logs_can_be_retrieved_without_transcript_metadata(db_session: Session) -> None:
    agent = create_agent(db_session, make_agent())
    call = create_call(db_session, make_call(agent.id))
    audit = create_audit_log(
        db_session,
        AuditLog(
            call_id=call.id,
            event_type="call_received",
            event_description="Call accepted for processing.",
            event_metadata={"source": "synthetic_test", "status": "received"},
        ),
    )
    db_session.commit()

    results = get_audit_logs(db_session, call_id=call.id)
    assert [item.id for item in results] == [audit.id]
    assert "transcript" not in results[0].event_metadata


def test_transaction_rollback_removes_pending_agent(db_session: Session) -> None:
    with pytest.raises(RuntimeError, match="force rollback"):
        with db_session.begin():
            create_agent(db_session, make_agent())
            raise RuntimeError("force rollback")

    assert db_session.scalar(select(Agent)) is None
