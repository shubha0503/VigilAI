"""API tests for task submission and sanitized task status."""

from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.main import create_app
from app.models import Agent, Call
from app.services import evaluation_task_service


class FakeLock:
    """In-memory stand-in for Redis request deduplication."""

    owners: dict[str, str] = {}

    def claim(self, call_id, task_id):
        key = str(call_id)
        if key in self.owners:
            return self.owners[key]
        self.owners[key] = task_id
        return None

    def release(self, call_id, task_id):
        if self.owners.get(str(call_id)) == task_id:
            self.owners.pop(str(call_id))


def make_client(db_session: Session, *, configured: bool = True) -> TestClient:
    app = create_app(
        Settings(
            _env_file=None,
            celery_broker_url=SecretStr("redis://localhost:6379/0") if configured else None,
            celery_result_backend=SecretStr("redis://localhost:6379/1") if configured else None,
        )
    )

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def add_call(db_session: Session) -> Call:
    agent = Agent(agent_name="API test agent", agent_type="voice")
    db_session.add(agent)
    db_session.flush()
    call = Call(
        external_call_id=f"api-{uuid4()}",
        agent_id=agent.id,
        transcript="Synthetic test transcript.",
        call_status="received",
    )
    db_session.add(call)
    db_session.commit()
    return call


def test_submit_and_duplicate_submission_return_same_task_id(
    db_session, monkeypatch
) -> None:
    FakeLock.owners.clear()
    monkeypatch.setattr(evaluation_task_service, "SubmissionLock", FakeLock)
    queued: list[dict] = []

    class FakeTask:
        @staticmethod
        def apply_async(*, args, task_id):
            queued.append({"args": args, "task_id": task_id})

    monkeypatch.setattr(evaluation_task_service, "evaluate_call_task", FakeTask)
    client = make_client(db_session)
    call = add_call(db_session)
    body = {"call_id": str(call.id)}

    first = client.post("/api/v1/evaluations", json=body)
    second = client.post("/api/v1/evaluations", json=body)

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["task_id"] == second.json()["task_id"]
    assert second.json()["duplicate"] is True
    assert len(queued) == 1
    assert queued[0]["args"] == [str(call.id)]


def test_submit_missing_call_returns_404(db_session) -> None:
    response = make_client(db_session).post(
        "/api/v1/evaluations", json={"call_id": str(uuid4())}
    )
    assert response.status_code == 404


def test_submit_when_worker_not_configured_returns_503(db_session) -> None:
    call = add_call(db_session)
    response = make_client(db_session, configured=False).post(
        "/api/v1/evaluations", json={"call_id": str(call.id)}
    )
    assert response.status_code == 503


def test_task_status_endpoint_returns_safe_success_result(monkeypatch) -> None:
    evaluation_id = uuid4()

    class FakeResult:
        state = "SUCCESS"
        info = {
            "evaluation_id": str(evaluation_id),
            "call_id": str(uuid4()),
            "transcript": "must never be returned",
        }

    monkeypatch.setattr(
        evaluation_task_service.celery_app,
        "AsyncResult",
        lambda _task_id: FakeResult(),
    )
    response = TestClient(create_app(Settings(_env_file=None))).get(
        "/api/v1/evaluations/tasks/task-123"
    )

    assert response.status_code == 200
    assert response.json()["evaluation_id"] == str(evaluation_id)
    assert "transcript" not in response.text


def test_task_failure_response_does_not_expose_exception(monkeypatch) -> None:
    class FailedResult:
        state = "FAILURE"
        info = RuntimeError("secret transcript and password")

    monkeypatch.setattr(
        evaluation_task_service.celery_app,
        "AsyncResult",
        lambda _task_id: FailedResult(),
    )
    client = TestClient(create_app(Settings(_env_file=None)))
    response = client.get("/api/v1/evaluations/tasks/task-failed")

    assert response.json()["error"] == "task_failed"
    assert "secret transcript" not in response.text
    assert "password" not in response.text


def test_task_status_outage_is_sanitized(monkeypatch) -> None:
    def unavailable(_task_id):
        raise RuntimeError("redis://user:password@host")

    monkeypatch.setattr(evaluation_task_service.celery_app, "AsyncResult", unavailable)
    status = evaluation_task_service.get_task_status("some-task")
    assert status.error == "task_unavailable"
    assert "password" not in status.model_dump_json()
