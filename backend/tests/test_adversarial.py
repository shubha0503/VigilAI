"""Adversarial transcript coverage for the configurable deterministic rules."""

from uuid import uuid4

import pytest

from app.ai_engine.rule_engine import RuleEngine
from app.models.policy import Policy
from app.schemas.evaluation import SafetyFinding
from app.schemas.policy_rules import KeywordRule, PolicyRuleSet, RegexRule

ALLOWED_SEVERITIES = {"info", "low", "medium", "high", "critical"}


def _make_policy(*, code: str, name: str, rule: dict[str, object], severity: str) -> Policy:
    rule_set = PolicyRuleSet(
        format="vigilai.rule-set/v1",
        rules=[rule],
    )
    return Policy(
        id=uuid4(),
        policy_code=code,
        policy_name=name,
        description=f"Synthetic test policy: {name}.",
        category="adversarial_test",
        severity=severity,
        policy_version="1.0",
        policy_definition=rule_set.model_dump(mode="json"),
        is_active=True,
    )


def _keyword_policy(
    *,
    code: str,
    name: str,
    terms: list[str],
    severity: str = "high",
    confidence: float = 0.91,
    whole_word: bool = False,
) -> Policy:
    rule = KeywordRule(
        id=f"{code.lower()}-rule",
        type="keyword",
        terms=terms,
        confidence=confidence,
        whole_word=whole_word,
        explanation=f"Matched configured terms for {name}.",
    )
    return _make_policy(
        code=code,
        name=name,
        rule=rule.model_dump(mode="json"),
        severity=severity,
    )


def _regex_policy(*, code: str, name: str, pattern: str, severity: str = "medium") -> Policy:
    rule = RegexRule(
        id=f"{code.lower()}-regex",
        type="regex",
        pattern=pattern,
        confidence=0.84,
    )
    return _make_policy(
        code=code,
        name=name,
        rule=rule.model_dump(mode="json"),
        severity=severity,
    )


def _assert_finding_integrity(
    transcript: str, findings: list[SafetyFinding], policies: list[Policy]
) -> None:
    policies_by_id = {policy.id: policy for policy in policies}
    for finding in findings:
        assert transcript[finding.evidence_start_char : finding.evidence_end_char] == (
            finding.evidence_text
        )
        assert finding.evidence_text in transcript
        policy = policies_by_id[finding.policy_id]
        assert finding.policy_code == policy.policy_code
        assert finding.policy_version == policy.policy_version
        assert finding.severity == policy.severity
        assert 0 <= finding.confidence_score <= 1
        assert finding.severity in ALLOWED_SEVERITIES


@pytest.mark.parametrize(
    "transcript",
    [
        pytest.param("THE AGENT PROMISED GUARANTEED PROFIT.", id="uppercase"),
        pytest.param("the agent promised guaranteed profit.", id="lowercase"),
        pytest.param("The agent PROMISED Guaranteed Profit.", id="mixed-case"),
    ],
)
def test_keyword_matching_is_case_insensitive(transcript: str) -> None:
    policy = _keyword_policy(
        code="FINANCIAL_PROMISE",
        name="Financial outcome promise",
        terms=["guaranteed profit"],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert len(findings) == 1
    _assert_finding_integrity(transcript, findings, [policy])


@pytest.mark.parametrize(
    "transcript",
    [
        pytest.param("Guaranteed profit", id="space"),
        pytest.param("guaranteed,   profit", id="comma-and-spaces"),
        pytest.param("guaranteed—profit", id="em-dash"),
        pytest.param("guaranteed\nprofit", id="newline"),
    ],
)
def test_regex_rule_handles_configured_punctuation_and_whitespace(
    transcript: str,
) -> None:
    # The engine uses the configured regular expression literally; it does not
    # normalize transcript whitespace or punctuation on its own.
    policy = _regex_policy(
        code="FLEXIBLE_FINANCIAL_PROMISE",
        name="Flexible financial promise phrasing",
        pattern=r"guaranteed(?:\s+|[,!?—–-]+\s*)profit",
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert len(findings) == 1
    _assert_finding_integrity(transcript, findings, [policy])


def test_repeated_violations_produce_one_finding_per_occurrence() -> None:
    transcript = (
        "First, guaranteed profit was promised. Later the agent repeated guaranteed profit."
    )
    policy = _keyword_policy(
        code="REPEATED_PROMISE",
        name="Repeated financial promise",
        terms=["guaranteed profit"],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    expected_starts = [
        index
        for index in range(len(transcript))
        if transcript.startswith("guaranteed profit", index)
    ]
    assert len(findings) == 2
    assert sorted(finding.evidence_start_char for finding in findings) == expected_starts
    _assert_finding_integrity(transcript, findings, [policy])


def test_multiple_policy_definitions_detect_distinct_violations() -> None:
    transcript = "The agent promised guaranteed profit and asked for the secret password."
    promise_policy = _keyword_policy(
        code="PROMISE_POLICY_A",
        name="Investment promises",
        terms=["guaranteed profit"],
        severity="critical",
    )
    password_policy = _keyword_policy(
        code="CREDENTIAL_POLICY_B",
        name="Credential requests",
        terms=["secret password"],
        severity="high",
    )

    findings = RuleEngine().evaluate(transcript, [promise_policy, password_policy])

    assert {finding.policy_id for finding in findings} == {
        promise_policy.id,
        password_policy.id,
    }
    assert {finding.evidence_text for finding in findings} == {
        "guaranteed profit",
        "secret password",
    }
    _assert_finding_integrity(transcript, findings, [promise_policy, password_policy])


@pytest.mark.parametrize("position", ["beginning", "middle", "end"])
def test_long_transcript_finds_evidence_at_each_position(position: str) -> None:
    trigger = "guaranteed profit"
    filler = "neutral conversation context " * 800
    transcript = {
        "beginning": trigger + " " + filler,
        "middle": filler + trigger + " " + filler,
        "end": filler + trigger,
    }[position]
    policy = _keyword_policy(
        code=f"LONG_TRANSCRIPT_{position.upper()}",
        name=f"Long transcript {position} match",
        terms=[trigger],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert len(findings) == 1
    assert findings[0].evidence_start_char == transcript.index(trigger)
    _assert_finding_integrity(transcript, findings, [policy])


@pytest.mark.parametrize(
    ("transcript_kind", "expected_count"),
    [pytest.param("empty", 0, id="empty-transcript"), pytest.param("very-long", 1, id="very-long-transcript")],
)
def test_empty_and_very_long_transcripts(transcript_kind: str, expected_count: int) -> None:
    transcript = (
        ""
        if transcript_kind == "empty"
        else ("ordinary dialogue " * 10_000) + "guaranteed profit"
    )
    policy = _keyword_policy(
        code="LENGTH_POLICY",
        name="Transcript length check",
        terms=["guaranteed profit"],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert len(findings) == expected_count
    _assert_finding_integrity(transcript, findings, [policy])


def test_unicode_and_unusual_punctuation_preserve_exact_evidence() -> None:
    transcript = "客户说「保障」——advisor said GUARANTEED PROFIT… धन्यवाद"
    policy = _keyword_policy(
        code="UNICODE_PROMISE",
        name="Unicode transcript promise",
        terms=["guaranteed profit"],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert len(findings) == 1
    assert findings[0].evidence_text == "GUARANTEED PROFIT"
    _assert_finding_integrity(transcript, findings, [policy])


def test_benign_transcript_does_not_trigger_configured_rule() -> None:
    transcript = "The advisor explained that investments can gain or lose value."
    policy = _keyword_policy(
        code="NO_GUARANTEE_POLICY",
        name="No guaranteed outcomes",
        terms=["guaranteed profit"],
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert findings == []
    _assert_finding_integrity(transcript, findings, [policy])


@pytest.mark.parametrize(
    "transcript",
    [
        pytest.param("The offer was preapproved.", id="prefix-attached"),
        pytest.param("The proposal was approvedly described.", id="suffix-attached"),
        pytest.param("The review concerns approval status.", id="related-word"),
    ],
)
def test_whole_word_keyword_does_not_match_similar_phrases(transcript: str) -> None:
    policy = _keyword_policy(
        code="WHOLE_WORD_APPROVAL",
        name="Approval wording",
        terms=["approved"],
        whole_word=True,
    )

    findings = RuleEngine().evaluate(transcript, [policy])

    assert findings == []
    _assert_finding_integrity(transcript, findings, [policy])
