"""Pydantic contracts for asynchronous evaluation requests and status."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvaluationTaskRequest(BaseModel):
    """Identifier-only request; transcripts are already stored in PostgreSQL."""

    model_config = ConfigDict(extra="forbid")
    call_id: UUID


class EvaluationTaskSubmission(BaseModel):
    """Accepted asynchronous evaluation task."""

    task_id: str
    call_id: UUID
    state: str
    duplicate: bool = False


class EvaluationTaskStatus(BaseModel):
    """Sanitized task status without traceback or transcript content."""

    task_id: str
    state: str
    progress: int | None = Field(default=None, ge=0, le=100)
    evaluation_id: UUID | None = None
    result: dict[str, Any] | None = None
    error: Literal[
        "evaluation_failed", "task_not_found", "task_unavailable", "task_failed"
    ] | None = None
