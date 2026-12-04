"""Configurable deterministic rule matching over active database policies."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.models.policy import Policy
from app.schemas.evaluation import SafetyFinding
from app.schemas.policy_rules import BaseRule, KeywordRule, PolicyRuleSet, RegexRule

RuleModel = TypeVar("RuleModel", bound=BaseRule)
Matcher = Callable[[str, BaseRule], Iterable[re.Match[str]]]


class PolicyDefinitionError(ValueError):
    """A stored active policy cannot be interpreted by the configured engine."""

    def __init__(self, policy_code: str, reason_code: str) -> None:
        super().__init__(f"Active policy {policy_code!r} has an invalid rule definition.")
        self.policy_code = policy_code
        self.reason_code = reason_code


@dataclass(frozen=True)
class MatcherRegistration:
    """Pydantic validator and matcher function for one rule type."""

    model: type[BaseRule]
    match: Matcher


def _keyword_matches(transcript: str, rule: BaseRule) -> Iterable[re.Match[str]]:
    if not isinstance(rule, KeywordRule):
        raise TypeError("keyword matcher received an incompatible rule model")
    flags = 0 if rule.case_sensitive else re.IGNORECASE
    for term in rule.terms:
        expression = re.escape(term)
        if rule.whole_word:
            expression = rf"(?<!\w){expression}(?!\w)"
        yield from re.finditer(expression, transcript, flags)


def _regex_matches(transcript: str, rule: BaseRule) -> Iterable[re.Match[str]]:
    if not isinstance(rule, RegexRule):
        raise TypeError("regex matcher received an incompatible rule model")
    allowed_flags = {
        "IGNORECASE": re.IGNORECASE,
        "MULTILINE": re.MULTILINE,
        "DOTALL": re.DOTALL,
    }
    flags = 0
    for name in rule.flags:
        flags |= allowed_flags[name]
    return re.finditer(rule.pattern, transcript, flags)


class RuleEngine:
    """Evaluates versioned JSON policy rules without embedding policy content."""

    def __init__(self) -> None:
        self._matchers: dict[str, MatcherRegistration] = {}
        self.register_matcher("keyword", KeywordRule, _keyword_matches)
        self.register_matcher("regex", RegexRule, _regex_matches)

    def register_matcher(
        self,
        rule_type: str,
        model: type[RuleModel],
        matcher: Callable[[str, RuleModel], Iterable[re.Match[str]]],
    ) -> None:
        """Register a new validated rule type without changing engine flow."""
        if not rule_type or rule_type in self._matchers:
            raise ValueError("rule type must be nonempty and not already registered")
        self._matchers[rule_type] = MatcherRegistration(
            model=model,
            match=matcher,  # type: ignore[arg-type]
        )

    def evaluate(self, transcript: str, policies: Iterable[Policy]) -> list[SafetyFinding]:
        """Return deduplicated findings for active policies only."""
        findings_by_evidence: dict[tuple[object, int, int], SafetyFinding] = {}
        for policy in policies:
            if not policy.is_active:
                continue
            if policy.id is None:
                raise ValueError("Policies must be persisted before rule evaluation.")
            try:
                rule_set = PolicyRuleSet.model_validate(policy.policy_definition)
            except ValidationError as exc:
                raise PolicyDefinitionError(policy.policy_code, "invalid_policy_rule_set") from exc

            for raw_rule in rule_set.rules:
                rule_type = raw_rule["type"]
                registration = self._matchers.get(rule_type)
                if registration is None:
                    raise PolicyDefinitionError(policy.policy_code, "unsupported_rule_type")
                try:
                    rule = registration.model.model_validate(raw_rule)
                    matches = registration.match(transcript, rule)
                    for match in matches:
                        evidence = match.group(0)
                        if not evidence:
                            continue
                        key = (policy.id, match.start(), match.end())
                        existing = findings_by_evidence.get(key)
                        if existing is not None:
                            findings_by_evidence[key] = existing.model_copy(
                                update={
                                    "confidence_score": max(
                                        existing.confidence_score, rule.confidence
                                    ),
                                    "rule_ids": sorted(set(existing.rule_ids + [rule.id])),
                                }
                            )
                            continue
                        findings_by_evidence[key] = SafetyFinding(
                            policy_id=policy.id,
                            policy_code=policy.policy_code,
                            policy_version=policy.policy_version,
                            violation_category=policy.category,
                            severity=policy.severity,
                            confidence_score=rule.confidence,
                            evidence_text=evidence,
                            evidence_start_char=match.start(),
                            evidence_end_char=match.end(),
                            explanation=(
                                rule.explanation or policy.description or policy.policy_name
                            ),
                            detection_source="rule_engine",
                            rule_ids=[rule.id],
                        )
                except (ValidationError, re.error, TypeError, ValueError) as exc:
                    if isinstance(exc, PolicyDefinitionError):
                        raise
                    raise PolicyDefinitionError(policy.policy_code, "invalid_rule") from exc

        return list(findings_by_evidence.values())
