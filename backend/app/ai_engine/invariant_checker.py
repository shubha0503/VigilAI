"""Independent correctness checks for candidate evaluation results."""

from decimal import Decimal
from collections.abc import Iterable

from app.ai_engine.evidence_extractor import is_evidence_traceable
from app.models.policy import Policy
from app.schemas.evaluation import (
    InvariantCheck,
    InvariantReport,
    PolicyVersionRef,
    SafetyFinding,
)


def _finding_key(finding: SafetyFinding) -> tuple[object, int, int]:
    return (finding.policy_id, finding.evidence_start_char, finding.evidence_end_char)


def check_evaluation_invariants(
    *,
    transcript: str,
    all_policies: Iterable[Policy],
    active_policies: Iterable[Policy],
    rule_findings: list[SafetyFinding],
    llm_findings: list[SafetyFinding],
    findings: list[SafetyFinding],
    policy_versions: list[PolicyVersionRef],
    risk_score: Decimal | None,
) -> InvariantReport:
    """Check policy references, evidence, scores, snapshots, and source isolation."""
    policies = list(all_policies)
    active = list(active_policies)
    policies_by_id = {policy.id: policy for policy in policies if policy.id is not None}
    active_ids = {policy.id for policy in active}
    finding_policies_exist = all(item.policy_id in policies_by_id for item in findings)
    versions_match = all(
        item.policy_id in policies_by_id
        and policies_by_id[item.policy_id].policy_code == item.policy_code
        and policies_by_id[item.policy_id].policy_version == item.policy_version
        for item in findings
    )
    evidence_ok = all(
        is_evidence_traceable(
            transcript,
            item.evidence_text,
            item.evidence_start_char,
            item.evidence_end_char,
        )
        for item in findings
    )
    confidence_ok = all(0 <= item.confidence_score <= 1 for item in findings)
    pending_review = all(item.review_status == "pending" for item in findings)
    score_ok = risk_score is None or Decimal("0") <= risk_score <= Decimal("100")
    active_only = all(item.policy_id in active_ids for item in findings)

    combined_rules = [
        item
        for item in findings
        if item.detection_source == "rule_engine"
    ]
    deterministic_preserved = all(
        item in combined_rules for item in rule_findings
    ) and not any(
        _finding_key(rule_item) == _finding_key(llm_item)
        for rule_item in rule_findings
        for llm_item in llm_findings
    )

    expected_versions = {
        (policy.id, policy.policy_code, policy.policy_version) for policy in active
    }
    recorded_versions = {
        (item.policy_id, item.policy_code, item.policy_version) for item in policy_versions
    }
    snapshot_ok = expected_versions == recorded_versions

    checks = [
        InvariantCheck(
            name="policy_exists_and_version_matches",
            passed=finding_policies_exist and versions_match,
            explanation=(
                "Every finding references an existing policy row at the recorded version."
                if finding_policies_exist and versions_match
                else "A finding references a missing policy or mismatched policy version."
            ),
        ),
        InvariantCheck(
            name="evidence_is_traceable",
            passed=evidence_ok,
            explanation=(
                "Every evidence span exactly matches the original transcript."
                if evidence_ok
                else "At least one evidence span does not match the original transcript."
            ),
        ),
        InvariantCheck(
            name="confidence_is_bounded",
            passed=confidence_ok,
            explanation=(
                "Every confidence score is between 0 and 1."
                if confidence_ok
                else "At least one confidence score is outside [0, 1]."
            ),
        ),
        InvariantCheck(
            name="new_findings_are_pending_review",
            passed=pending_review,
            explanation=(
                "New rule and LLM findings are pending review."
                if pending_review
                else "A new finding was incorrectly marked as already reviewed."
            ),
        ),
        InvariantCheck(
            name="risk_score_is_bounded",
            passed=score_ok,
            explanation=(
                "Risk score is within [0, 100], or was not produced for a failed run."
                if score_ok
                else "Risk score is outside [0, 100]."
            ),
        ),
        InvariantCheck(
            name="inactive_policies_are_excluded",
            passed=active_only,
            explanation=(
                "Findings reference active policies only."
                if active_only
                else "A finding references a policy that was inactive for this run."
            ),
        ),
        InvariantCheck(
            name="deterministic_findings_are_preserved",
            passed=deterministic_preserved,
            explanation=(
                "Every deterministic finding remains intact and cannot be replaced by an LLM finding."
                if deterministic_preserved
                else "A deterministic finding was lost, changed, or collided with an LLM finding."
            ),
        ),
        InvariantCheck(
            name="policy_versions_are_snapshotted",
            passed=snapshot_ok,
            explanation=(
                "The evaluation snapshot records every active policy ID and version."
                if snapshot_ok
                else "The evaluation snapshot does not match the active policy versions."
            ),
        ),
    ]
    return InvariantReport(passed=all(check.passed for check in checks), checks=checks)
