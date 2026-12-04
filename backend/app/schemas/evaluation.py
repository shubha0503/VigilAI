"""Structured results shared by the AI and safety-engine components."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer

Severity = Literal["info", "low", "medium", "high", "critical"]
DetectionSource = Literal["rule_engine", "llm"]
RiskLevel = Literal["none", "low", "medium", "high", "critical"]
ComponentStatus = Literal["completed", "failed", "skipped"]


class PolicyVersionRef(BaseModel):
    """Stable reference to the exact immutable policy row used for a run."""

    policy_id: UUID
    policy_code: str
    policy_version: str


class SafetyFinding(BaseModel):
    """Evidence-backed finding; new findings are always pending review."""

    model_config = ConfigDict(extra="forbid")

    policy_id: UUID
    policy_code: str
    policy_version: str
    violation_category: str
    severity: Severity
    confidence_score: float = Field(ge=0, le=1)
    evidence_text: str = Field(min_length=1)
    evidence_start_char: int = Field(ge=0)
    evidence_end_char: int = Field(gt=0)
    explanation: str = Field(min_length=1)
    detection_source: DetectionSource
    review_status: Literal["pending"] = "pending"
    rule_ids: list[str] = Field(default_factory=list)


class LLMViolationOutput(BaseModel):
    """One model suggestion. Policy metadata is resolved from trusted DB rows."""

    model_config = ConfigDict(extra="forbid")

    policy_code: str = Field(min_length=1)
    policy_version: str = Field(min_length=1)
    evidence_text: str = Field(min_length=1)
    confidence_score: float = Field(ge=0, le=1)
    explanation: str = Field(min_length=1)


class LLMStructuredOutput(BaseModel):
    """Required JSON response from the configured structured-output provider."""

    model_config = ConfigDict(extra="forbid")

    findings: list[LLMViolationOutput]


class EngineIssue(BaseModel):
    """Safe diagnostic information that contains no raw provider response."""

    code: str
    message: str
    policy_code: str | None = None


class LLMResult(BaseModel):
    """LLM component status and validated raw suggestions."""

    status: ComponentStatus
    findings: list[LLMViolationOutput] = Field(default_factory=list)
    issues: list[EngineIssue] = Field(default_factory=list)


class RiskContribution(BaseModel):
    """Per-finding contribution used to explain a risk score."""

    severity: Severity
    severity_weight: Decimal
    confidence: Decimal
    points: Decimal

    @field_serializer("severity_weight", "confidence", "points")
    def serialize_decimal(self, value: Decimal) -> float:
        """Emit JSON numbers while retaining exact Decimal arithmetic internally."""
        return float(value)


class RiskScoreResult(BaseModel):
    """Bounded aggregate risk score and its level."""

    score: Decimal = Field(ge=0, le=100)
    level: RiskLevel
    contributions: list[RiskContribution]

    @field_serializer("score")
    def serialize_score(self, value: Decimal) -> float:
        """Expose the risk score as a JSON number, not a decimal string."""
        return float(value)


class InvariantCheck(BaseModel):
    """Result of one named invariant check."""

    name: str
    passed: bool
    explanation: str


class InvariantReport(BaseModel):
    """Collection of invariant checks with an aggregate pass state."""

    passed: bool
    checks: list[InvariantCheck]


class EvaluationRunResult(BaseModel):
    """Serialized outcome of an orchestrated evaluation attempt."""

    status: Literal["completed", "failed"]
    call_id: UUID
    evaluation_id: UUID | None = None
    rule_engine_status: ComponentStatus
    llm_evaluation_status: ComponentStatus
    risk: RiskScoreResult | None = None
    findings: list[SafetyFinding] = Field(default_factory=list)
    policy_versions: list[PolicyVersionRef] = Field(default_factory=list)
    invariants: InvariantReport
    issues: list[EngineIssue] = Field(default_factory=list)
