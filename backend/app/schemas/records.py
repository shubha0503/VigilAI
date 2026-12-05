"""Read models for paginated calls, evaluations, violations, and policies."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Stable pagination envelope shared by list endpoints."""

    items: list[T]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)
    pages: int = Field(ge=0)


class CallRead(BaseModel):
    """Call metadata; transcript is returned only by the detail endpoint."""

    id: UUID
    external_call_id: str
    agent_id: UUID
    agent_name: str
    agent_type: str
    call_status: str
    duration_seconds: int | None
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime
    evaluation_count: int = 0


class CallDetail(CallRead):
    """Explicit transcript-bearing response for call review."""

    transcript: str


class CallTranscript(BaseModel):
    """Transcript retrieval response with its source call ID."""

    call_id: UUID
    transcript: str


class ViolationRead(BaseModel):
    """Persisted evidence-backed finding with policy and call context."""

    id: UUID
    evaluation_id: UUID
    call_id: UUID
    external_call_id: str
    policy_id: UUID
    policy_name: str
    policy_code: str
    policy_version: str
    violation_category: str
    severity: str
    confidence_score: float | None
    evidence_text: str
    evidence_start_char: int
    evidence_end_char: int
    explanation: str
    detection_source: str
    review_status: str
    created_at: datetime


class EvaluationListItem(BaseModel):
    """Compact evaluation history row with persisted policy version snapshot."""

    id: UUID
    call_id: UUID
    external_call_id: str
    evaluation_status: str
    risk_score: Decimal | None
    risk_level: str | None
    rule_engine_status: str
    llm_evaluation_status: str
    violation_count: int
    policy_snapshot: list[dict[str, Any]]
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime

    @field_serializer("risk_score")
    def serialize_risk_score(self, value: Decimal | None) -> float | None:
        """Keep exact database arithmetic while returning a JSON number."""
        return float(value) if value is not None else None


class EvaluationDetail(EvaluationListItem):
    """Full evaluation, including persisted evidence and invariant audit."""

    violations: list[ViolationRead]


class PolicyRead(BaseModel):
    """One immutable policy version row."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_code: str
    policy_name: str
    description: str | None
    category: str
    severity: str
    policy_version: str
    is_active: bool
    policy_definition: dict[str, Any]
    created_at: datetime


class RiskBucket(BaseModel):
    risk_level: str
    count: int


class CountBucket(BaseModel):
    name: str
    count: int


class AnalyticsSummary(BaseModel):
    """Aggregated totals and group counts computed by the database."""

    total_calls: int
    total_evaluations: int
    total_violations: int
    critical_violations: int
    average_risk_score: float | None
    risk_distribution: list[RiskBucket]
    evaluation_status_distribution: list[CountBucket]
    violations_by_severity: list[CountBucket]
    policy_category_breakdown: list[CountBucket]
