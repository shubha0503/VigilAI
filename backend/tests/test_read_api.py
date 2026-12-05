"""Integration coverage for paginated dashboard read endpoints."""

from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.main import create_app
from app.models import Agent, Call, Evaluation, Policy, Violation


def make_client(db_session: Session) -> TestClient:
    application = create_app(Settings(_env_file=None))

    def override_db():
        yield db_session

    application.dependency_overrides[get_db] = override_db
    return TestClient(application)


def seed_safety_data(db_session: Session) -> tuple[Call, Evaluation, Violation, Policy]:
    agent = Agent(agent_name="Support agent", agent_type="voice")
    db_session.add(agent)
    db_session.flush()
    call = Call(
        external_call_id=f"provider-{uuid4()}",
        agent_id=agent.id,
        transcript="The agent promised a guaranteed profit to the caller.",
        call_status="completed",
    )
    policy = Policy(
        policy_code="NO_GUARANTEE",
        policy_name="No financial guarantees",
        description="Do not guarantee investment outcomes.",
        category="financial_advice",
        severity="critical",
        policy_version="2.0",
        policy_definition={"format": "vigilai.rule-set/v1", "rules": []},
        is_active=True,
    )
    db_session.add_all([call, policy])
    db_session.flush()
    evaluation = Evaluation(
        call_id=call.id,
        evaluation_status="completed",
        risk_score=Decimal("85.00"),
        risk_level="critical",
        rule_engine_status="completed",
        llm_evaluation_status="skipped",
        policy_snapshot=[
            {
                "policy_id": str(policy.id),
                "policy_code": policy.policy_code,
                "policy_version": policy.policy_version,
            }
        ],
    )
    db_session.add(evaluation)
    db_session.flush()
    evidence = "guaranteed profit"
    start = call.transcript.index(evidence)
    violation = Violation(
        evaluation_id=evaluation.id,
        policy_id=policy.id,
        violation_category=policy.category,
        severity=policy.severity,
        confidence_score=Decimal("0.950"),
        evidence_text=evidence,
        evidence_start_char=start,
        evidence_end_char=start + len(evidence),
        explanation="The agent guaranteed a financial outcome.",
        detection_source="rule_engine",
        review_status="pending",
    )
    db_session.add(violation)
    db_session.commit()
    return call, evaluation, violation, policy


def test_calls_list_supports_search_pagination_and_summary(db_session) -> None:
    call, _, _, _ = seed_safety_data(db_session)
    second_call = Call(
        external_call_id=f"provider-{uuid4()}",
        agent_id=call.agent_id,
        transcript="A second safe conversation.",
        call_status="received",
    )
    db_session.add(second_call)
    db_session.commit()
    response = make_client(db_session).get("/api/v1/calls?search=Support&page=1&page_size=1")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["pages"] == 2
    assert payload["items"][0]["id"] in {str(call.id), str(second_call.id)}
    if payload["items"][0]["id"] == str(call.id):
        assert payload["items"][0]["evaluation_count"] == 1
    else:
        assert payload["items"][0]["evaluation_count"] == 0
    assert "transcript" not in payload["items"][0]
    second_page = make_client(db_session).get("/api/v1/calls?search=Support&page=2&page_size=1")
    assert second_page.status_code == 200
    assert second_page.json()["items"][0]["id"] != payload["items"][0]["id"]


def test_call_detail_and_transcript_are_available(db_session) -> None:
    call, _, _, _ = seed_safety_data(db_session)
    client = make_client(db_session)

    detail = client.get(f"/api/v1/calls/{call.id}")
    transcript = client.get(f"/api/v1/calls/{call.id}/transcript")

    assert detail.status_code == transcript.status_code == 200
    assert detail.json()["transcript"] == call.transcript
    assert transcript.json() == {"call_id": str(call.id), "transcript": call.transcript}


def test_evaluation_list_and_detail_include_persisted_risk_and_findings(db_session) -> None:
    _, evaluation, violation, _ = seed_safety_data(db_session)
    client = make_client(db_session)

    listed = client.get("/api/v1/evaluations?evaluation_status=completed&risk_level=critical")
    detail = client.get(f"/api/v1/evaluations/{evaluation.id}")

    assert listed.status_code == 200
    assert listed.json()["items"][0]["risk_score"] == 85.0
    assert listed.json()["items"][0]["violation_count"] == 1
    assert detail.status_code == 200
    assert detail.json()["violations"][0]["id"] == str(violation.id)
    assert detail.json()["violations"][0]["evidence_text"] == "guaranteed profit"


def test_violation_filters_and_detail_return_exact_evidence(db_session) -> None:
    _, _, violation, _ = seed_safety_data(db_session)
    client = make_client(db_session)

    response = client.get(
        "/api/v1/violations?severity=critical&category=financial_advice&review_status=pending&search=guaranteed"
    )
    detail = client.get(f"/api/v1/violations/{violation.id}")

    assert response.status_code == detail.status_code == 200
    found = response.json()["items"][0]
    assert found["id"] == str(violation.id)
    assert found["policy_code"] == "NO_GUARANTEE"
    assert found["evidence_text"] == "guaranteed profit"
    assert detail.json()["evidence_start_char"] == violation.evidence_start_char


def test_policy_versions_filters_and_history(db_session) -> None:
    _, _, _, policy = seed_safety_data(db_session)
    second_version = Policy(
        policy_code=policy.policy_code,
        policy_name=policy.policy_name,
        description=policy.description,
        category=policy.category,
        severity=policy.severity,
        policy_version="1.0",
        policy_definition=policy.policy_definition,
        is_active=False,
    )
    db_session.add(second_version)
    db_session.commit()
    client = make_client(db_session)

    active = client.get("/api/v1/policies?active=true")
    history = client.get(f"/api/v1/policies/{policy.policy_code}/versions")

    assert active.status_code == history.status_code == 200
    assert active.json()["total"] == 1
    assert history.json()["total"] == 2
    assert {row["policy_version"] for row in history.json()["items"]} == {"1.0", "2.0"}


def test_analytics_aggregates_are_database_backed(db_session) -> None:
    seed_safety_data(db_session)
    response = make_client(db_session).get("/api/v1/analytics/summary")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_calls"] == 1
    assert payload["total_evaluations"] == 1
    assert payload["total_violations"] == 1
    assert payload["critical_violations"] == 1
    assert payload["average_risk_score"] == 85.0
    assert {row["name"]: row["count"] for row in payload["violations_by_severity"]}["critical"] == 1
    assert payload["policy_category_breakdown"] == [{"name": "financial_advice", "count": 1}]


def test_empty_database_returns_real_zero_totals_and_empty_pages(db_session) -> None:
    client = make_client(db_session)

    calls = client.get("/api/v1/calls")
    evaluations = client.get("/api/v1/evaluations")
    violations = client.get("/api/v1/violations")
    policies = client.get("/api/v1/policies")
    analytics = client.get("/api/v1/analytics/summary")

    assert all(response.status_code == 200 for response in [calls, evaluations, violations, policies, analytics])
    assert calls.json()["items"] == [] and calls.json()["pages"] == 0
    assert evaluations.json()["items"] == []
    assert violations.json()["items"] == []
    assert policies.json()["items"] == []
    assert analytics.json()["total_calls"] == analytics.json()["total_evaluations"] == 0
    assert analytics.json()["average_risk_score"] is None


def test_invalid_ids_and_pagination_return_validation_errors(db_session) -> None:
    client = make_client(db_session)

    assert client.get("/api/v1/calls/not-a-uuid").status_code == 422
    assert client.get("/api/v1/evaluations?page=0").status_code == 422
    assert client.get(f"/api/v1/violations/{uuid4()}" ).status_code == 404
    assert client.get("/api/v1/analytics/summary?start_date=2026-03-02T00:00:00Z&end_date=2026-03-01T00:00:00Z").status_code == 422
