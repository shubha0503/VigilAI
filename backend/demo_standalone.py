"""Run the existing deterministic safety engine without external services."""

from uuid import uuid4

from app.ai_engine.risk_scorer import score_findings
from app.ai_engine.rule_engine import RuleEngine
from app.models.policy import Policy
from app.schemas.policy_rules import KeywordRule, PolicyRuleSet


def main() -> int:
    """Evaluate one synthetic transcript and report whether detection passed."""
    transcript = (
        "The advisor promised guaranteed profit and said the investment was safe."
    )

    keyword_rule = KeywordRule(
        id="financial-guarantee",
        type="keyword",
        terms=["guaranteed profit"],
        confidence=0.95,
        explanation="The agent promised a financial outcome.",
    )
    rule_set = PolicyRuleSet(
        format="vigilai.rule-set/v1",
        rules=[keyword_rule.model_dump()],
    )
    policy = Policy(
        id=uuid4(),
        policy_code="NO_FINANCIAL_GUARANTEES",
        policy_name="No financial guarantees",
        description="The agent must not guarantee investment outcomes.",
        category="financial_advice",
        severity="high",
        policy_version="1.0",
        policy_definition=rule_set.model_dump(mode="json"),
        is_active=True,
    )

    findings = RuleEngine().evaluate(transcript, [policy])
    risk = score_findings(findings)

    print("VigilAI standalone rule-engine demonstration")
    print(f"Transcript: {transcript}")
    print(f"Detected findings: {len(findings)}")
    for index, finding in enumerate(findings, start=1):
        print(f"\nFinding {index}:")
        print(f"  Policy: {finding.policy_code} (version {finding.policy_version})")
        print(f"  Severity: {finding.severity}")
        print(f"  Confidence: {finding.confidence_score:.2f}")
        print(f"  Evidence: {finding.evidence_text!r}")
        print(
            "  Transcript span: "
            f"[{finding.evidence_start_char}:{finding.evidence_end_char}]"
        )
        print(f"  Explanation: {finding.explanation}")
        print(f"  Source: {finding.detection_source}")

    print(f"\nRisk score: {risk.score:.2f}/100")
    print(f"Risk level: {risk.level}")

    evidence_is_traceable = all(
        transcript[finding.evidence_start_char : finding.evidence_end_char]
        == finding.evidence_text
        for finding in findings
    )
    passed = bool(findings) and evidence_is_traceable and risk.score > 0
    print(f"\nResult: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
