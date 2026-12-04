"""Unit tests for Celery configuration and evaluation task behavior."""

from uuid import uuid4

import pytest
from celery.exceptions import Retry
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.models import Agent, AuditLog, Call, Evaluation, Policy, Violation
from app.workers import evaluation_tasks
from app.workers.celery_app import celery_app


@pytest.fixture
def saved_call(db_session):
    agent = Agent(agent_name="Synthetic agent", agent_type="voice")
    db_session.add(agent)
    db_session.flush()
    call = Call(
        external_call_id=f"synthetic-{uuid4()}",
        agent_id=agent.id,
        transcript="Hello, how can I help?",
        call_status="received",
    )
    db_session.add(call)
    db_session.commit()
    return call


def test_celery_uses_json_utc_and_safe_acknowledgement_defaults() -> None:
    assert celery_app.conf.accept_content == ["json"]
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"
    assert celery_app.conf.enable_utc is True
    assert celery_app.conf.timezone == "UTC"
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.task_reject_on_worker_lost is True
    assert celery_app.conf.worker_prefetch_multiplier == 1


def test_evaluation_task_is_registered() -> None:
    assert evaluation_tasks.evaluate_call_task.name == "app.workers.evaluate_call"
    assert (
        celery_app.tasks[evaluation_tasks.evaluate_call_task.name]
        is evaluation_tasks.evaluate_call_task._get_current_object()
    )


def test_successful_task_persists_one_evaluation_and_audit_marker(
    db_session, saved_call, monkeypatch
) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(evaluation_tasks, "get_session_factory", lambda: factory)
    monkeypatch.setattr(evaluation_tasks, "_release_lock", lambda *_: None)

    result = evaluation_tasks.execute_evaluation(str(saved_call.id), "task-1")

    assert result["evaluation_status"] == "completed"
    assert db_session.scalar(select(Evaluation).where(Evaluation.call_id == saved_call.id))
    marker = db_session.scalar(
        select(AuditLog).where(AuditLog.event_type == "evaluation_task_finished")
    )
    assert marker.event_metadata["task_id"] == "task-1"
    assert db_session.scalars(select(Violation)).all() == []


def test_missing_call_is_permanent_and_does_not_create_evaluation(db_session, monkeypatch) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(evaluation_tasks, "get_session_factory", lambda: factory)

    with pytest.raises(evaluation_tasks.PermanentEvaluationError, match="call_not_found"):
        evaluation_tasks.execute_evaluation(str(uuid4()), "missing-task")
    assert db_session.scalars(select(Evaluation)).all() == []


def test_redelivered_task_id_reuses_committed_result(
    db_session, saved_call, monkeypatch
) -> None:
    saved_call.transcript = "The agent promised a guaranteed profit to the caller."
    db_session.add(
        Policy(
            policy_code="NO_GUARANTEES",
            policy_name="No financial guarantees",
            description="Do not guarantee returns.",
            category="financial_advice",
            severity="high",
            policy_version="1.0",
            policy_definition={
                "format": "vigilai.rule-set/v1",
                "rules": [
                    {
                        "id": "guaranteed-profit",
                        "type": "keyword",
                        "terms": ["guaranteed profit"],
                        "confidence": 0.95,
                    }
                ],
            },
            is_active=True,
        )
    )
    db_session.commit()
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(evaluation_tasks, "get_session_factory", lambda: factory)
    monkeypatch.setattr(evaluation_tasks, "_release_lock", lambda *_: None)

    first = evaluation_tasks.execute_evaluation(str(saved_call.id), "same-task")
    second = evaluation_tasks.execute_evaluation(str(saved_call.id), "same-task")

    assert second["duplicate_delivery"] is True
    assert second["evaluation_id"] == first["evaluation_id"]
    assert len(db_session.scalars(select(Evaluation)).all()) == 1
    assert len(db_session.scalars(select(Violation)).all()) == 1


def test_orchestrator_exception_rolls_back_outer_transaction(
    db_session, saved_call, monkeypatch
) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    monkeypatch.setattr(evaluation_tasks, "get_session_factory", lambda: factory)

    class BrokenOrchestrator:
        def evaluate_call(self, *_args):
            raise RuntimeError("private transcript-related exception")

    monkeypatch.setattr(evaluation_tasks, "EvaluationOrchestrator", BrokenOrchestrator)
    with pytest.raises(RuntimeError):
        evaluation_tasks.execute_evaluation(str(saved_call.id), "rollback-task")

    assert db_session.scalars(select(Evaluation)).all() == []
    assert db_session.scalars(select(AuditLog)).all() == []


def test_transient_operational_error_uses_celery_retry(monkeypatch) -> None:
    monkeypatch.setattr(
        evaluation_tasks,
        "execute_evaluation",
        lambda *_: (_ for _ in ()).throw(OperationalError("connect", {}, RuntimeError("offline"))),
    )
    monkeypatch.setattr(evaluation_tasks, "_release_lock", lambda *_: None)
    monkeypatch.setattr(
        evaluation_tasks.evaluate_call_task,
        "retry",
        lambda **_kwargs: Retry("scheduled"),
    )
    evaluation_tasks.evaluate_call_task.push_request(id="retry-task", retries=0)
    try:
        with pytest.raises(Retry):
            evaluation_tasks.evaluate_call_task.run(str(uuid4()))
    finally:
        evaluation_tasks.evaluate_call_task.pop_request()


def test_permanent_failure_is_not_retried(monkeypatch) -> None:
    monkeypatch.setattr(
        evaluation_tasks,
        "execute_evaluation",
        lambda *_: (_ for _ in ()).throw(
            evaluation_tasks.PermanentEvaluationError("call_not_found")
        ),
    )
    monkeypatch.setattr(evaluation_tasks, "_release_lock", lambda *_: None)
    evaluation_tasks.evaluate_call_task.push_request(id="permanent-task", retries=0)
    try:
        with pytest.raises(evaluation_tasks.PermanentEvaluationError):
            evaluation_tasks.evaluate_call_task.run(str(uuid4()))
    finally:
        evaluation_tasks.evaluate_call_task.pop_request()
