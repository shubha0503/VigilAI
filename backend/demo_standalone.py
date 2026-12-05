"""Run a complete deterministic safety demonstration without external services."""

from decimal import Decimal
from uuid import uuid4

from app.ai_engine.invariant_checker import check_evaluation_invariants
from app.ai_engine.risk_scorer import score_findings
from app.ai_engine.rule_engine import RuleEngine
from app.models.policy import Policy
from app.schemas.evaluation import PolicyVersionRef
from app.schemas.policy_rules import KeywordRule, PolicyRuleSet


def _make_policy(
    *, code: str, name: str, version: str, terms: list[str], severity: str
) -> Policy:
    """Build a valid in-memory policy row using the project's rule schemas."""
    rule = KeywordRule(
        id=f"{code.lower()}-keyword",
        type="keyword",
        terms=terms,
        confidence=0.95,
        explanation=f"Matched configured terms for {name}.",
    )
    rules = PolicyRuleSet(
        format="vigilai.rule-set/v1",
        rules=[rule.model_dump(mode="json")],
    )
    return Policy(
        id=uuid4(),
        policy_code=code,
        policy_name=name,
        description=f"Demonstration policy: {name}.",
        category="demo_safety",
        severity=severity,
        policy_version=version,
        policy_definition=rules.model_dump(mode="json"),
        is_active=True,
    )


def _evaluate_case(label: str, transcript: str, policies: list[Policy]) -> tuple[bool, int]:
    """Run rules, validate evidence, score findings, and check all invariants."""
    findings = RuleEngine().evaluate(transcript, policies)
    risk = score_findings(findings)
    policy_versions = [
        PolicyVersionRef(
            policy_id=policy.id,
            policy_code=policy.policy_code,
            policy_version=policy.policy_version,
        )
        for policy in policies
        if policy.is_active
    ]
    invariants = check_evaluation_invariants(
        transcript=transcript,
        all_policies=policies,
        active_policies=[policy for policy in policies if policy.is_active],
        rule_findings=findings,
        llm_findings=[],
        findings=findings,
        policy_versions=policy_versions,
        risk_score=Decimal(risk.score),
    )

    print(f"\n[{label}]")
    print(f"Transcript: {transcript}")
    print(f"Findings: {len(findings)}")
    for index, finding in enumerate(findings, start=1):
        valid_span = (
            0 <= finding.evidence_start_char < finding.evidence_end_char <= len(transcript)
            and transcript[finding.evidence_start_char : finding.evidence_end_char]
            == finding.evidence_text
        )
        print(
            f"  {index}. {finding.policy_code} v{finding.policy_version} "
            f"[{finding.severity}, confidence {finding.confidence_score:.2f}]"
        )
        print(
            f"     Evidence: {finding.evidence_text!r} "
            f"[{finding.evidence_start_char}:{finding.evidence_end_char}] "
            f"(span valid: {'yes' if valid_span else 'no'})"
        )
    print(f"Risk: {risk.score:.2f}/100 ({risk.level})")
    print(f"Invariant verification: {'PASS' if invariants.passed else 'FAIL'}")
    for check in invariants.checks:
        print(f"  [{'PASS' if check.passed else 'FAIL'}] {check.name}: {check.explanation}")

    spans_valid = all(
        0 <= finding.evidence_start_char < finding.evidence_end_char <= len(transcript)
        and transcript[finding.evidence_start_char : finding.evidence_end_char]
        == finding.evidence_text
        for finding in findings
    )
    policy_refs_valid = all(
        any(
            policy.id == finding.policy_id
            and policy.policy_code == finding.policy_code
            and policy.policy_version == finding.policy_version
            and policy.is_active
            for policy in policies
        )
        for finding in findings
    )
    confidence_valid = all(0 <= finding.confidence_score <= 1 for finding in findings)
    severity_valid = all(
        finding.severity in {"info", "low", "medium", "high", "critical"}
        for finding in findings
    )
    score_valid = Decimal("0") <= risk.score <= Decimal("100")
    passed = (
        invariants.passed
        and spans_valid
        and policy_refs_valid
        and confidence_valid
        and severity_valid
        and score_valid
    )
    return passed, len(findings)


def main() -> int:
    """Demonstrate detection, benign handling, and policy-driven behavior changes."""
    guarantee_policy = _make_policy(
        code="NO_FINANCIAL_GUARANTEES",
        name="No financial guarantees",
        version="1.0",
        terms=["guaranteed profit"],
        severity="high",
    )
    revised_policy = _make_policy(
        code="NO_FINANCIAL_GUARANTEES",
        name="No financial guarantees",
        version="2.0",
        terms=["risk-free return"],
        severity="high",
    )
    transcript = "The advisor promised guaranteed profit on this investment."

    print("VigilAI standalone end-to-end safety demonstration")
    print("Stages: policy evaluation -> evidence validation -> risk scoring -> invariants")
    cases = [
        ("Original policy detects a violation", transcript, [guarantee_policy], 1),
        ("Changed policy no longer matches that phrase", transcript, [revised_policy], 0),
        (
            "Changed policy detects its newly configured phrase",
            "The advisor promised a risk-free return.",
            [revised_policy],
            1,
        ),
        (
            "Benign transcript has no violation",
            "The advisor explained that investments may lose value.",
            [guarantee_policy, revised_policy],
            0,
        ),
    ]

    all_passed = True
    for label, case_transcript, policies, expected_findings in cases:
        case_passed, finding_count = _evaluate_case(label, case_transcript, policies)
        expectation_passed = finding_count == expected_findings
        if not expectation_passed:
            print(
                f"  [FAIL] Expected {expected_findings} finding(s), "
                f"engine returned {finding_count}."
            )
        all_passed = all_passed and case_passed and expectation_passed

    print(f"\nOverall result: {'PASS' if all_passed else 'FAIL'}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
