"""Coordinate rule and optional LLM evaluation with invariant-checked persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai_engine.evidence_extractor import extract_evidence
from app.ai_engine.invariant_checker import check_evaluation_invariants
from app.ai_engine.llm_evaluator import LLMEvaluator
from app.ai_engine.risk_scorer import score_findings
from app.ai_engine.rule_engine import PolicyDefinitionError, RuleEngine
from app.models.call import Call
from app.models.evaluation import Evaluation
from app.models.policy import Policy
from app.models.violation import Violation
from app.repositories.call_repository import get_call
from app.repositories.evaluation_repository import create_evaluation
from app.repositories.policy_repository import list_policies
from app.repositories.violation_repository import create_violation
from app.schemas.evaluation import (
    EngineIssue,
    EvaluationRunResult,
    LLMResult,
    PolicyVersionRef,
    SafetyFinding,
)


class LLMEvaluatorInterface(Protocol):
    """Provider-independent contract for an optional LLM evaluator."""

    def evaluate(self, transcript: str, policies: list[Policy]) -> LLMResult:
        """Return validated findings or an explicit skipped/failed status."""


class EvaluationOrchestrator:
    """Run policy checks, validate evidence, score, check invariants, and persist.

    The caller owns the outer SQLAlchemy transaction. This service uses a
    savepoint so an evaluation and its findings are persisted atomically.
    """

    def __init__(
        self,
        *,
        rule_engine: RuleEngine | None = None,
        llm_evaluator: LLMEvaluatorInterface | None = None,
    ) -> None:
        self.rule_engine = rule_engine or RuleEngine()
        self.llm_evaluator = llm_evaluator or LLMEvaluator()

    def evaluate_call(self, session: Session, call_id: UUID) -> EvaluationRunResult:
        """Evaluate a persisted call; failed component states remain explicit."""
        started_at = datetime.now(timezone.utc)
        call = get_call(session, call_id)
        if call is None:
            raise LookupError("Call does not exist.")

        all_policies = list_policies(session)
        active_policies = [policy for policy in all_policies if policy.is_active]
        policy_versions = [self._policy_ref(policy) for policy in active_policies]
        policy_snapshot = [item.model_dump(mode="json") for item in policy_versions]
        issues: list[EngineIssue] = []

        try:
            rule_findings = self.rule_engine.evaluate(call.transcript, active_policies)
            rule_status = "completed"
        except PolicyDefinitionError as exc:
            rule_findings = []
            rule_status = "failed"
            issues.append(
                EngineIssue(
                    code=exc.reason_code,
                    message=str(exc),
                    policy_code=exc.policy_code,
                )
            )

        if rule_status == "failed":
            llm_result = LLMResult(
                status="skipped",
                issues=[
                    EngineIssue(
                        code="rule_engine_incomplete",
                        message="LLM evaluation was skipped because policy rules were invalid.",
                    )
                ],
            )
        elif not active_policies:
            llm_result = LLMResult(
                status="skipped",
                issues=[
                    EngineIssue(
                        code="no_active_policies",
                        message="LLM evaluation was skipped because no active policies exist.",
                    )
                ],
            )
        else:
            llm_result = self.llm_evaluator.evaluate(call.transcript, active_policies)

        issues.extend(llm_result.issues)
        llm_findings, llm_status, llm_issue = self._validated_llm_findings(
            call, active_policies, llm_result
        )
        if llm_issue is not None:
            issues.append(llm_issue)

        # Keep deterministic results first and unchanged. A duplicate LLM
        # suggestion is suppressed rather than merged over a rule finding.
        rule_keys = {self._finding_key(item) for item in rule_findings}
        llm_findings = [item for item in llm_findings if self._finding_key(item) not in rule_keys]
        findings = [*rule_findings, *llm_findings]

        risk = None
        try:
            if rule_status == "completed":
                risk = score_findings(findings)
        except (ValueError, ArithmeticError):
            issues.append(
                EngineIssue(
                    code="risk_scoring_failed",
                    message="Risk score could not be calculated from validated findings.",
                )
            )

        invariants = check_evaluation_invariants(
            transcript=call.transcript,
            all_policies=all_policies,
            active_policies=active_policies,
            rule_findings=rule_findings,
            llm_findings=llm_findings,
            findings=findings,
            policy_versions=policy_versions,
            risk_score=risk.score if risk is not None else None,
        )
        run_status = (
            "completed"
            if rule_status == "completed" and risk is not None and invariants.passed
            else "failed"
        )
        persisted = self._persist_result(
            session=session,
            call=call,
            status=run_status,
            rule_status=rule_status,
            llm_status=llm_status,
            risk_score=risk.score if run_status == "completed" and risk else None,
            risk_level=risk.level if run_status == "completed" and risk else None,
            policy_snapshot=policy_snapshot,
            findings=findings if run_status == "completed" else [],
            started_at=started_at,
        )
        if isinstance(persisted, EngineIssue):
            issues.append(persisted)
            run_status = "failed"
            evaluation_id = None
        else:
            evaluation_id = persisted.id

        return EvaluationRunResult(
            status=run_status,
            call_id=call.id,
            evaluation_id=evaluation_id,
            rule_engine_status=rule_status,
            llm_evaluation_status=llm_status,
            risk=risk,
            findings=findings,
            policy_versions=policy_versions,
            invariants=invariants,
            issues=issues,
        )

    def _validated_llm_findings(
        self,
        call: Call,
        active_policies: list[Policy],
        result: LLMResult,
    ) -> tuple[list[SafetyFinding], str, EngineIssue | None]:
        if result.status != "completed":
            return [], result.status, None

        policies_by_version = {
            (policy.policy_code, policy.policy_version): policy for policy in active_policies
        }
        findings: list[SafetyFinding] = []
        seen: set[tuple[UUID, int, int]] = set()
        try:
            for suggestion in result.findings:
                policy = policies_by_version.get(
                    (suggestion.policy_code, suggestion.policy_version)
                )
                if policy is None or policy.id is None:
                    raise ValueError("LLM suggestion references an unknown or inactive policy version.")
                evidence = extract_evidence(call.transcript, suggestion.evidence_text)
                finding = SafetyFinding(
                    policy_id=policy.id,
                    policy_code=policy.policy_code,
                    policy_version=policy.policy_version,
                    violation_category=policy.category,
                    severity=policy.severity,
                    confidence_score=suggestion.confidence_score,
                    evidence_text=evidence.text,
                    evidence_start_char=evidence.start_char,
                    evidence_end_char=evidence.end_char,
                    explanation=suggestion.explanation,
                    detection_source="llm",
                    review_status="pending",
                )
                key = self._finding_key(finding)
                if key not in seen:
                    findings.append(finding)
                    seen.add(key)
        except ValueError:
            return (
                [],
                "failed",
                EngineIssue(
                    code="llm_evidence_rejected",
                    message="LLM output was rejected because a policy or evidence span was unsupported.",
                ),
            )

        return findings, "completed", None

    @staticmethod
    def _finding_key(finding: SafetyFinding) -> tuple[UUID, int, int]:
        return (finding.policy_id, finding.evidence_start_char, finding.evidence_end_char)

    @staticmethod
    def _policy_ref(policy: Policy) -> PolicyVersionRef:
        if policy.id is None:
            raise ValueError("Policies must be persisted before orchestration.")
        return PolicyVersionRef(
            policy_id=policy.id,
            policy_code=policy.policy_code,
            policy_version=policy.policy_version,
        )

    @staticmethod
    def _persist_result(
        *,
        session: Session,
        call: Call,
        status: str,
        rule_status: str,
        llm_status: str,
        risk_score: Decimal | None,
        risk_level: str | None,
        policy_snapshot: list[dict[str, str]],
        findings: list[SafetyFinding],
        started_at: datetime,
    ) -> Evaluation | EngineIssue:
        """Save one evaluation and its findings atomically inside a savepoint."""
        try:
            with session.begin_nested():
                evaluation = create_evaluation(
                    session,
                    Evaluation(
                        call_id=call.id,
                        evaluation_status=status,
                        risk_score=risk_score,
                        risk_level=risk_level,
                        rule_engine_status=rule_status,
                        llm_evaluation_status=llm_status,
                        policy_snapshot=policy_snapshot,
                        started_at=started_at,
                        completed_at=datetime.now(timezone.utc),
                    ),
                )
                for finding in findings:
                    create_violation(
                        session,
                        Violation(
                            evaluation_id=evaluation.id,
                            policy_id=finding.policy_id,
                            violation_category=finding.violation_category,
                            severity=finding.severity,
                            confidence_score=Decimal(str(finding.confidence_score)),
                            evidence_text=finding.evidence_text,
                            evidence_start_char=finding.evidence_start_char,
                            evidence_end_char=finding.evidence_end_char,
                            explanation=finding.explanation,
                            detection_source=finding.detection_source,
                            review_status="pending",
                        ),
                    )
            return evaluation
        except (SQLAlchemyError, ValueError, LookupError):
            return EngineIssue(
                code="persistence_failed",
                message="Evaluation could not be persisted; no successful result was recorded.",
            )
