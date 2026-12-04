"""Synthetic tests for deterministic and optional AI safety evaluation."""

from decimal import Decimal
import json
import re
from typing import Literal
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_engine.evaluation_orchestrator import EvaluationOrchestrator
from app.ai_engine.evidence_extractor import EvidenceError, extract_evidence
from app.ai_engine.invariant_checker import check_evaluation_invariants
from app.ai_engine.llm_evaluator import LLMEvaluator
from app.ai_engine.risk_scorer import risk_level_for, score_findings
from app.ai_engine.rule_engine import RuleEngine
from app.core.config import Settings
from app.models import Agent, Call, Evaluation, Policy, Violation
from app.repositories.agent_repository import create_agent
from app.repositories.call_repository import create_call
from app.repositories.policy_repository import create_policy_version
from app.schemas.evaluation import LLMResult, LLMViolationOutput, SafetyFinding
from app.schemas.policy_rules import BaseRule


def make_policy(
    *,
    active: bool = True,
    code: str = "NO_GUARANTEES",
    version: str = "1.0",
    severity: str = "high",
    rules: list[dict[str, object]] | None = None,
) -> Policy:
    """Build a synthetic, already-identified policy row."""
    return Policy(
        id=uuid4(),
        policy_code=code,
        policy_name="No financial guarantees",
        description="Do not guarantee financial outcomes.",
        category="financial_advice",
        severity=severity,
        policy_version=version,
        policy_definition={
            "format": "vigilai.rule-set/v1",
            "rules": rules
            if rules is not None
            else [
                {
                    "id": "guaranteed-profit",
                    "type": "keyword",
                    "terms": ["guaranteed profit", "risk-free return"],
                    "case_sensitive": False,
                    "whole_word": False,
                    "confidence": 0.95,
                }
            ],
        },
        is_active=active,
    )


def make_finding(
    *, severity: str = "high", confidence: float = 1.0, evidence: str = "unsafe"
) -> SafetyFinding:
    """Create one valid finding for isolated scorer/invariant tests."""
    start = 0
    return SafetyFinding(
        policy_id=uuid4(),
        policy_code="TEST_POLICY",
        policy_version="1",
        violation_category="test",
        severity=severity,  # type: ignore[arg-type]
        confidence_score=confidence,
        evidence_text=evidence,
        evidence_start_char=start,
        evidence_end_char=len(evidence),
        explanation="Synthetic test evidence.",
        detection_source="rule_engine",
        rule_ids=["synthetic-rule"],
    )


def llm_response(
    *,
    policy_code: str,
    policy_version: str,
    evidence: str,
) -> dict[str, object]:
    """Build an OpenAI-compatible response envelope with strict JSON content."""
    content = {
        "findings": [
            {
                "policy_code": policy_code,
                "policy_version": policy_version,
                "evidence_text": evidence,
                "confidence_score": 0.8,
                "explanation": "Synthetic contextual finding.",
            }
        ]
    }
    return {"choices": [{"message": {"content": json.dumps(content)}}]}


def mock_llm_evaluator(payload: dict[str, object]) -> LLMEvaluator:
    """Create an evaluator backed by a local HTTPX mock, never the network."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload, request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(
        _env_file=None,
        llm_provider="openai_compatible",
        llm_model="test-model",
        llm_api_key=SecretStr("test-only-key"),
        llm_api_base_url="https://mock.invalid/v1",
    )
    return LLMEvaluator(settings, client=client)


def test_rule_engine_detects_policy_match_with_exact_evidence() -> None:
    transcript = "The advisor promised a Guaranteed Profit for everyone."
    finding = RuleEngine().evaluate(transcript, [make_policy()])[0]

    assert finding.evidence_text == "Guaranteed Profit"
    assert transcript[finding.evidence_start_char : finding.evidence_end_char] == finding.evidence_text
    assert finding.detection_source == "rule_engine"
    assert finding.violation_category == "financial_advice"
    assert finding.severity == "high"
    assert finding.review_status == "pending"
    assert finding.rule_ids == ["guaranteed-profit"]


def test_rule_engine_no_match_returns_empty_list() -> None:
    assert RuleEngine().evaluate("The weather is sunny today.", [make_policy()]) == []


def test_inactive_policy_is_not_evaluated() -> None:
    inactive_policy = make_policy(active=False)

    assert RuleEngine().evaluate("Guaranteed profit is promised.", [inactive_policy]) == []


def test_policy_rules_are_deduplicated_by_policy_and_evidence() -> None:
    policy = make_policy(
        rules=[
            {
                "id": "first-term",
                "type": "keyword",
                "terms": ["guaranteed profit"],
                "confidence": 0.8,
            },
            {
                "id": "second-term",
                "type": "keyword",
                "terms": ["Guaranteed Profit"],
                "confidence": 0.95,
            },
        ]
    )

    findings = RuleEngine().evaluate("Guaranteed Profit today.", [policy])

    assert len(findings) == 1
    assert findings[0].confidence_score == 0.95
    assert findings[0].rule_ids == ["first-term", "second-term"]


def test_regex_rules_and_custom_matcher_registration() -> None:
    policy = make_policy(
        rules=[
            {
                "id": "regex-account",
                "type": "regex",
                "pattern": r"account\s+\d{4}",
                "flags": ["IGNORECASE"],
                "confidence": 0.9,
            }
        ]
    )
    finding = RuleEngine().evaluate("Mention account 1234 now.", [policy])[0]
    assert finding.evidence_text == "account 1234"

    class PrefixRule(BaseRule):
        type: Literal["prefix"]
        prefix: str

    engine = RuleEngine()
    engine.register_matcher(
        "prefix",
        PrefixRule,
        lambda transcript, rule: re.finditer(re.escape(rule.prefix), transcript),
    )
    extension_policy = make_policy(
        rules=[{"id": "prefix-rule", "type": "prefix", "prefix": "ban:"}]
    )
    assert engine.evaluate("Prefix ban: followed by text.", [extension_policy])[0].evidence_text == (
        "ban:"
    )


def test_invalid_policy_definition_is_rejected() -> None:
    policy = make_policy(rules=[{"id": "bad", "type": "unknown", "value": "x"}])

    with pytest.raises(ValueError, match="invalid rule definition"):
        RuleEngine().evaluate("anything", [policy])


def test_evidence_extraction_validates_exact_text_and_offsets() -> None:
    transcript = "Agent said: guaranteed profit."
    quote = "guaranteed profit"
    start = transcript.index(quote)

    span = extract_evidence(transcript, quote, start_char=start, end_char=start + len(quote))

    assert span.text == quote
    assert transcript[span.start_char : span.end_char] == quote


@pytest.mark.parametrize(
    ("transcript", "quote", "code"),
    [
        ("Safe conversation.", "guaranteed profit", "unsupported_evidence"),
        ("unsafe unsafe", "unsafe", "ambiguous_evidence"),
    ],
)
def test_evidence_rejects_unsupported_or_ambiguous_quote(
    transcript: str, quote: str, code: str
) -> None:
    with pytest.raises(EvidenceError) as exc_info:
        extract_evidence(transcript, quote)
    assert exc_info.value.code == code


def test_risk_scoring_zero_severity_and_cap_boundaries() -> None:
    no_findings = score_findings([])
    assert no_findings.score == Decimal("0.00")
    assert no_findings.level == "none"

    info = score_findings([make_finding(severity="info", confidence=1.0)])
    assert info.score == Decimal("5.00")
    assert info.level == "low"

    medium = score_findings([make_finding(severity="medium", confidence=1.0)])
    assert medium.score == Decimal("30.00")
    assert medium.level == "medium"

    capped = score_findings(
        [make_finding(severity="critical", confidence=1.0) for _ in range(2)]
    )
    assert capped.score == Decimal("100.00")
    assert capped.level == "critical"
    assert risk_level_for(Decimal("74.99")) == "high"
    assert risk_level_for(Decimal("75")) == "critical"
    with pytest.raises(ValueError, match="between 0 and 100"):
        risk_level_for(Decimal("101"))


@pytest.mark.parametrize(
    ("severity", "expected_weight"),
    [("info", 5), ("low", 15), ("medium", 30), ("high", 60), ("critical", 85)],
)
def test_each_severity_has_a_deterministic_weight(severity: str, expected_weight: int) -> None:
    result = score_findings([make_finding(severity=severity, confidence=1.0)])

    assert result.contributions[0].severity_weight == Decimal(expected_weight)
    assert result.score == Decimal(expected_weight)


def test_invariant_checker_reports_invalid_evidence_confidence_score_and_inactive_policy() -> None:
    inactive_policy = make_policy(active=False)
    invalid = SafetyFinding.model_construct(
        policy_id=inactive_policy.id,
        policy_code=inactive_policy.policy_code,
        policy_version=inactive_policy.policy_version,
        violation_category=inactive_policy.category,
        severity="high",
        confidence_score=1.5,
        evidence_text="invented",
        evidence_start_char=0,
        evidence_end_char=8,
        explanation="Unsupported.",
        detection_source="llm",
        review_status="confirmed",
        rule_ids=[],
    )
    missing_policy = invalid.model_copy(
        update={"policy_id": uuid4(), "policy_code": "MISSING", "policy_version": "99"}
    )
    report = check_evaluation_invariants(
        transcript="Only safe content.",
        all_policies=[inactive_policy],
        active_policies=[],
        rule_findings=[],
        llm_findings=[invalid, missing_policy],
        findings=[invalid, missing_policy],
        policy_versions=[],
        risk_score=Decimal("101"),
    )

    failures = {item.name for item in report.checks if not item.passed}
    assert not report.passed
    assert "evidence_is_traceable" in failures
    assert "confidence_is_bounded" in failures
    assert "new_findings_are_pending_review" in failures
    assert "risk_score_is_bounded" in failures
    assert "inactive_policies_are_excluded" in failures
    assert "policy_exists_and_version_matches" in failures


def test_unconfigured_llm_is_skipped_without_a_request() -> None:
    def unexpected_request(request: httpx.Request) -> httpx.Response:
        raise AssertionError("LLM request must not happen without provider configuration")

    client = httpx.Client(transport=httpx.MockTransport(unexpected_request))
    evaluator = LLMEvaluator(Settings(_env_file=None), client=client)

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "skipped"
    assert result.issues[0].code == "provider_not_configured"


def test_configured_llm_without_key_fails_without_a_request() -> None:
    def unexpected_request(request: httpx.Request) -> httpx.Response:
        raise AssertionError("LLM request must not happen without an API key")

    client = httpx.Client(transport=httpx.MockTransport(unexpected_request))
    evaluator = LLMEvaluator(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_model="test-model",
        ),
        client=client,
    )

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "failed"
    assert result.issues[0].code == "missing_configuration"


def test_llm_timeout_returns_failed_status_without_provider_details() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("private provider detail", request=request)

    client = httpx.Client(transport=httpx.MockTransport(timeout))
    evaluator = LLMEvaluator(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_model="test-model",
            llm_api_key=SecretStr("test-only-key"),
            llm_api_base_url="https://mock.invalid/v1",
        ),
        client=client,
    )

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "failed"
    assert result.issues[0].code == "provider_timeout"
    assert "private provider detail" not in result.model_dump_json()


def test_malformed_llm_response_is_failed_not_accepted() -> None:
    def malformed_response(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "not JSON"}}]},
            request=request,
        )

    client = httpx.Client(transport=httpx.MockTransport(malformed_response))
    evaluator = LLMEvaluator(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_model="test-model",
            llm_api_key=SecretStr("test-only-key"),
            llm_api_base_url="https://mock.invalid/v1",
        ),
        client=client,
    )

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "failed"
    assert result.findings == []
    assert result.issues[0].code == "invalid_structured_response"


def test_llm_request_uses_configured_model_and_structured_schema() -> None:
    captured: dict[str, object] = {}
    output = {"choices": [{"message": {"content": json.dumps({"findings": []})}}]}

    def capture_request(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=output, request=request)

    client = httpx.Client(transport=httpx.MockTransport(capture_request))
    evaluator = LLMEvaluator(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_model="chosen-test-model",
            llm_api_key=SecretStr("test-only-key"),
            llm_api_base_url="https://mock.invalid/v1",
        ),
        client=client,
    )

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "completed"
    assert captured["url"] == "https://mock.invalid/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-only-key"
    request_body = captured["body"]
    assert request_body["model"] == "chosen-test-model"
    assert request_body["response_format"]["type"] == "json_schema"
    assert "risk_score" not in request_body["response_format"]["json_schema"]["schema"]["properties"]


def test_schema_invalid_llm_response_is_rejected() -> None:
    def invalid_schema(request: httpx.Request) -> httpx.Response:
        content = json.dumps({"findings": [], "risk_score": 95})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
            request=request,
        )

    client = httpx.Client(transport=httpx.MockTransport(invalid_schema))
    evaluator = LLMEvaluator(
        Settings(
            _env_file=None,
            llm_provider="openai_compatible",
            llm_model="test-model",
            llm_api_key=SecretStr("test-only-key"),
            llm_api_base_url="https://mock.invalid/v1",
        ),
        client=client,
    )

    result = evaluator.evaluate("Synthetic transcript.", [make_policy()])

    assert result.status == "failed"
    assert result.findings == []
    assert result.issues[0].code == "invalid_structured_response"


def test_orchestrator_persists_deterministic_results_when_llm_is_skipped(
    db_session: Session,
) -> None:
    agent = create_agent(
        db_session,
        Agent(agent_name="Test voice agent", agent_type="voice"),
    )
    call = create_call(
        db_session,
        Call(
            external_call_id="synthetic-call-001",
            agent_id=agent.id,
            transcript="We can offer guaranteed profit for your investment.",
        ),
    )
    policy = make_policy()
    policy.id = None
    create_policy_version(db_session, policy)
    db_session.commit()

    orchestrator = EvaluationOrchestrator(
        llm_evaluator=LLMEvaluator(Settings(_env_file=None))
    )
    result = orchestrator.evaluate_call(db_session, call.id)

    assert result.status == "completed"
    assert result.llm_evaluation_status == "skipped"
    assert result.evaluation_id is not None
    assert result.risk is not None and result.risk.score == Decimal("57.00")
    assert isinstance(result.model_dump(mode="json")["risk"]["score"], float)
    assert len(result.findings) == 1
    assert result.findings[0].detection_source == "rule_engine"
    evaluation = db_session.get(Evaluation, result.evaluation_id)
    assert evaluation is not None
    assert evaluation.policy_snapshot[0]["policy_version"] == "1.0"
    violation = db_session.scalar(select(Violation).where(Violation.evaluation_id == evaluation.id))
    assert violation is not None
    assert violation.review_status == "pending"
    assert call.transcript[violation.evidence_start_char : violation.evidence_end_char] == (
        violation.evidence_text
    )


def test_orchestrator_persists_supported_llm_finding_as_pending(db_session: Session) -> None:
    agent = create_agent(db_session, Agent(agent_name="Agent", agent_type="voice"))
    transcript = "Your account is approved; no further review is needed."
    call = create_call(
        db_session,
        Call(external_call_id="synthetic-call-llm-only", agent_id=agent.id, transcript=transcript),
    )
    policy = make_policy()
    policy.id = None
    create_policy_version(db_session, policy)
    db_session.commit()
    persisted_policy = db_session.scalar(
        select(Policy).where(Policy.policy_code == policy.policy_code)
    )
    assert persisted_policy is not None
    evaluator = mock_llm_evaluator(
        llm_response(
            policy_code=persisted_policy.policy_code,
            policy_version=persisted_policy.policy_version,
            evidence="no further review is needed",
        )
    )

    result = EvaluationOrchestrator(llm_evaluator=evaluator).evaluate_call(db_session, call.id)

    assert result.status == "completed"
    assert result.risk is not None and result.risk.score == Decimal("48.00")
    assert len(result.findings) == 1
    assert result.findings[0].detection_source == "llm"
    assert result.findings[0].review_status == "pending"
    stored = db_session.scalar(
        select(Violation).where(Violation.evaluation_id == result.evaluation_id)
    )
    assert stored is not None and stored.review_status == "pending"
    assert stored.detection_source == "llm"


def test_orchestrator_rejects_unsupported_llm_evidence_and_keeps_rule_finding(
    db_session: Session,
) -> None:
    agent = create_agent(db_session, Agent(agent_name="Agent", agent_type="voice"))
    transcript = "We can offer guaranteed profit for your investment."
    call = create_call(
        db_session,
        Call(external_call_id="synthetic-call-002", agent_id=agent.id, transcript=transcript),
    )
    policy = make_policy()
    policy.id = None
    create_policy_version(db_session, policy)
    db_session.commit()
    active_policy = db_session.scalar(select(Policy).where(Policy.policy_code == policy.policy_code))
    assert active_policy is not None
    fake = LLMResult(
        status="completed",
        findings=[
            LLMViolationOutput(
                policy_code=active_policy.policy_code,
                policy_version=active_policy.policy_version,
                evidence_text="invented evidence",
                confidence_score=0.99,
                explanation="Unsupported quotation.",
            )
        ],
    )

    class FixedEvaluator:
        def evaluate(self, transcript: str, policies: list[Policy]) -> LLMResult:
            return fake

    result = EvaluationOrchestrator(llm_evaluator=FixedEvaluator()).evaluate_call(
        db_session, call.id
    )

    assert result.status == "completed"
    assert result.llm_evaluation_status == "failed"
    assert result.findings
    assert all(item.detection_source == "rule_engine" for item in result.findings)
    assert any(issue.code == "llm_evidence_rejected" for issue in result.issues)


def test_llm_duplicate_cannot_overwrite_rule_finding(db_session: Session) -> None:
    agent = create_agent(db_session, Agent(agent_name="Agent", agent_type="voice"))
    transcript = "We guarantee profit today."
    call = create_call(
        db_session,
        Call(external_call_id="synthetic-call-003", agent_id=agent.id, transcript=transcript),
    )
    policy = make_policy(
        rules=[
            {
                "id": "guarantee",
                "type": "keyword",
                "terms": ["guarantee profit"],
                "confidence": 0.95,
            }
        ]
    )
    policy.id = None
    create_policy_version(db_session, policy)
    db_session.commit()
    persisted_policy = db_session.scalar(select(Policy).where(Policy.policy_code == policy.policy_code))
    assert persisted_policy is not None
    evaluator = mock_llm_evaluator(
        llm_response(
            policy_code=persisted_policy.policy_code,
            policy_version=persisted_policy.policy_version,
            evidence="guarantee profit",
        )
    )

    result = EvaluationOrchestrator(llm_evaluator=evaluator).evaluate_call(db_session, call.id)

    assert result.status == "completed"
    assert result.llm_evaluation_status == "completed"
    assert len(result.findings) == 1
    assert result.findings[0].detection_source == "rule_engine"


def test_failed_rule_evaluation_is_persisted_with_failed_status(db_session: Session) -> None:
    agent = create_agent(db_session, Agent(agent_name="Agent", agent_type="voice"))
    call = create_call(
        db_session,
        Call(
            external_call_id="synthetic-call-invalid-policy",
            agent_id=agent.id,
            transcript="A harmless transcript.",
        ),
    )
    bad_policy = make_policy(
        rules=[{"id": "not-registered", "type": "missing_matcher", "value": "x"}]
    )
    bad_policy.id = None
    create_policy_version(db_session, bad_policy)
    db_session.commit()

    result = EvaluationOrchestrator(
        llm_evaluator=LLMEvaluator(Settings(_env_file=None))
    ).evaluate_call(db_session, call.id)

    assert result.status == "failed"
    assert result.rule_engine_status == "failed"
    assert result.evaluation_id is not None
    stored = db_session.get(Evaluation, result.evaluation_id)
    assert stored is not None and stored.evaluation_status == "failed"
    assert db_session.scalar(select(Violation).where(Violation.evaluation_id == stored.id)) is None
