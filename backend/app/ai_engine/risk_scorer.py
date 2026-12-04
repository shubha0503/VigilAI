"""Transparent, deterministic aggregate risk scoring."""

from collections.abc import Iterable
from decimal import Decimal, ROUND_HALF_UP

from app.schemas.evaluation import RiskContribution, RiskLevel, RiskScoreResult, SafetyFinding

SEVERITY_WEIGHTS: dict[str, Decimal] = {
    "info": Decimal("5"),
    "low": Decimal("15"),
    "medium": Decimal("30"),
    "high": Decimal("60"),
    "critical": Decimal("85"),
}


def risk_level_for(score: Decimal) -> RiskLevel:
    """Map a bounded score to stable, documented risk bands."""
    if not Decimal("0") <= score <= Decimal("100"):
        raise ValueError("Risk score must be between 0 and 100.")
    if score == 0:
        return "none"
    if score < 25:
        return "low"
    if score < 50:
        return "medium"
    if score < 75:
        return "high"
    return "critical"


def score_findings(findings: Iterable[SafetyFinding]) -> RiskScoreResult:
    """Score findings as ``min(100, sum(severity_weight * confidence))``.

    Severity weights are info=5, low=15, medium=30, high=60, critical=85.
    Each confidence is in [0, 1]. More findings add points; the result is
    rounded to two decimals and capped at 100. A zero score maps to ``none``.
    This function never consumes an LLM-provided aggregate risk score.
    """
    contributions: list[RiskContribution] = []
    total = Decimal("0")
    for finding in findings:
        weight = SEVERITY_WEIGHTS.get(finding.severity)
        if weight is None:
            raise ValueError(f"Unsupported severity: {finding.severity}")
        confidence = Decimal(str(finding.confidence_score))
        if not Decimal("0") <= confidence <= Decimal("1"):
            raise ValueError("Confidence must be between 0 and 1.")
        points = weight * confidence
        total += points
        contributions.append(
            RiskContribution(
                severity=finding.severity,
                severity_weight=weight,
                confidence=confidence,
                points=points.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            )
        )

    score = min(Decimal("100"), total).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return RiskScoreResult(score=score, level=risk_level_for(score), contributions=contributions)
