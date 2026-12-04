"""Validated, versioned rule definitions stored in ``policies.policy_definition``."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RegexFlag = Literal["IGNORECASE", "MULTILINE", "DOTALL"]


class BaseRule(BaseModel):
    """Common validated metadata required by every registered rule matcher."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    type: str = Field(min_length=1, max_length=50)
    confidence: float = Field(default=0.95, ge=0, le=1)
    explanation: str | None = None


class KeywordRule(BaseRule):
    """Match one of several literal terms in the transcript."""

    type: Literal["keyword"]
    terms: list[str] = Field(min_length=1)
    case_sensitive: bool = False
    whole_word: bool = False

    @field_validator("terms")
    @classmethod
    def terms_must_not_be_blank(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("terms must not be blank")
        return values


class RegexRule(BaseRule):
    """Match a regular expression with an explicitly allowed flag set."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["regex"]
    pattern: str = Field(min_length=1, max_length=500)
    flags: list[RegexFlag] = Field(default_factory=lambda: ["IGNORECASE"])

    @field_validator("pattern")
    @classmethod
    def pattern_must_compile(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as exc:
            raise ValueError("pattern is not a valid regular expression") from exc
        return value


class PolicyRuleSet(BaseModel):
    """Policy definition format accepted by VigilAI rule engine, version 1."""

    model_config = ConfigDict(extra="forbid")

    format: Literal["vigilai.rule-set/v1"]
    rules: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def rule_ids_must_be_unique(self) -> PolicyRuleSet:
        for rule in self.rules:
            if not isinstance(rule.get("id"), str) or not isinstance(rule.get("type"), str):
                raise ValueError("every rule must include string id and type fields")
        rule_ids = [rule["id"] for rule in self.rules]
        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("rule ids must be unique within a policy")
        return self
