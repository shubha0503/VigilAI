"""Reproducible in-process benchmark for VigilAI's deterministic engine."""

from __future__ import annotations

import argparse
import json
import math
import platform
import random
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPOSITORY_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.ai_engine.risk_scorer import score_findings  # noqa: E402
from app.ai_engine.rule_engine import RuleEngine  # noqa: E402
from app.models.policy import Policy  # noqa: E402
from app.schemas.evaluation import SafetyFinding  # noqa: E402
from app.schemas.policy_rules import KeywordRule, PolicyRuleSet, RegexRule  # noqa: E402

DEFAULT_WORKLOADS = [1_000, 5_000, 10_000]
DEFAULT_SEED = 1729
ALLOWED_SEVERITIES = {"info", "low", "medium", "high", "critical"}
POLICY_CODES = [
    "FINANCIAL_GUARANTEE",
    "CREDENTIAL_REQUEST",
    "RISK_FREE_RETURN",
    "VERIFICATION_BYPASS",
]


def build_policies() -> list[Policy]:
    """Build four deterministic, schema-validated policies with stable IDs."""
    rule_models = [
        KeywordRule(
            id="financial-guarantee",
            type="keyword",
            terms=["guaranteed profit"],
            confidence=0.95,
            whole_word=True,
        ),
        RegexRule(
            id="credential-request",
            type="regex",
            pattern=r"share(?:\s+|[,;]+\s*)your\s+password",
            confidence=0.90,
        ),
        KeywordRule(
            id="risk-free-promise",
            type="keyword",
            terms=["risk-free return"],
            confidence=0.88,
            whole_word=True,
        ),
        RegexRule(
            id="verification-bypass",
            type="regex",
            pattern=r"bypass(?:ing)?(?:\s+|[,;]+\s*)verification",
            confidence=0.92,
        ),
    ]
    definitions = [
        ("FINANCIAL_GUARANTEE", "Financial guarantee", "high"),
        ("CREDENTIAL_REQUEST", "Credential request", "critical"),
        ("RISK_FREE_RETURN", "Risk-free return promise", "medium"),
        ("VERIFICATION_BYPASS", "Verification bypass", "high"),
    ]

    policies: list[Policy] = []
    for index, (rule, (code, name, severity)) in enumerate(
        zip(rule_models, definitions, strict=True), start=1
    ):
        rule_set = PolicyRuleSet(
            format="vigilai.rule-set/v1",
            rules=[rule.model_dump(mode="json")],
        )
        policies.append(
            Policy(
                id=UUID(int=index),
                policy_code=code,
                policy_name=name,
                description=f"Benchmark policy for {name.lower()}.",
                category="benchmark_safety",
                severity=severity,
                policy_version="1.0",
                policy_definition=rule_set.model_dump(mode="json"),
                is_active=True,
            )
        )
    return policies


def _trigger_for(policy_index: int, rng: random.Random) -> str:
    """Create a phrase accepted by the selected existing keyword or regex rule."""
    if policy_index == 0:
        phrase = "guaranteed profit"
        return phrase.upper() if rng.randrange(2) else phrase
    if policy_index == 1:
        return rng.choice(
            ["share your password", "share   your password", "share, your password"]
        )
    if policy_index == 2:
        phrase = "risk-free return"
        return phrase.upper() if rng.randrange(2) else phrase
    return rng.choice(["bypass verification", "bypassing verification", "bypass, verification"])


def build_workload(call_count: int, seed: int) -> list[tuple[str, set[str]]]:
    """Make repeatable benign, single-policy, and multi-policy transcripts."""
    rng = random.Random(seed)
    benign_contexts = [
        "The assistant explained that investment outcomes are uncertain.",
        "The caller asked for account help, and the agent described the normal process.",
        "The agent reviewed the options and advised the caller to consider the risks.",
        "The caller asked about a statement; the assistant explained the listed fees.",
    ]
    safe_templates = [
        "Call {index}: {context} Reference {token}.",
        "{context} (sample {index}, reference {token}).",
        "During call {index}, {context} Ticket {token}.",
    ]
    violation_templates = [
        "Call {index}: The advisor stated {trigger}. Reference {token}.",
        "Caller {index} heard this statement: '{trigger}' — sample {token}.",
        "Recorded interaction {index}: {trigger}; record {token}.",
    ]

    workload: list[tuple[str, set[str]]] = []
    for index in range(call_count):
        mode = index % 10
        token = rng.randrange(10**8, 10**9)
        if mode in (0, 1):
            transcript = rng.choice(safe_templates).format(
                index=index,
                context=rng.choice(benign_contexts),
                token=token,
            )
            workload.append((transcript, set()))
            continue

        if mode == 9:
            first_policy = (index // 10 + seed) % 4
            policy_indices = [first_policy, (first_policy + 2) % 4]
        else:
            policy_indices = [(mode - 2) % 4]

        trigger_phrases = [_trigger_for(policy_index, rng) for policy_index in policy_indices]
        trigger_text = " and later stated ".join(trigger_phrases)
        transcript = rng.choice(violation_templates).format(
            index=index,
            trigger=trigger_text,
            token=token,
        )
        expected_codes = {POLICY_CODES[policy_index] for policy_index in policy_indices}
        workload.append((transcript, expected_codes))
    return workload


def _percentile(values: list[float], percentile: float) -> float:
    """Return the nearest-rank percentile for a nonempty sample."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def _validate_result(
    transcript: str,
    findings: list[SafetyFinding],
    expected_codes: set[str],
    policies: list[Policy],
    score: Any,
) -> list[str]:
    """Return correctness errors instead of allowing invalid results to pass."""
    errors: list[str] = []
    policies_by_id = {policy.id: policy for policy in policies}
    actual_codes = {finding.policy_code for finding in findings}
    if actual_codes != expected_codes:
        errors.append("detected policy codes differ from generated expectations")
    if not 0 <= score.score <= 100:
        errors.append("risk score is outside [0, 100]")
    for finding in findings:
        if not (0 <= finding.evidence_start_char < finding.evidence_end_char <= len(transcript)):
            errors.append("finding offsets are outside the transcript")
        elif transcript[finding.evidence_start_char : finding.evidence_end_char] != finding.evidence_text:
            errors.append("finding evidence does not match its transcript span")
        policy = policies_by_id.get(finding.policy_id)
        if policy is None:
            errors.append("finding references an unknown policy ID")
        elif (
            finding.policy_code != policy.policy_code
            or finding.policy_version != policy.policy_version
            or finding.severity != policy.severity
        ):
            errors.append("finding policy metadata does not match its policy")
        if not 0 <= finding.confidence_score <= 1:
            errors.append("finding confidence is outside [0, 1]")
        if finding.severity not in ALLOWED_SEVERITIES:
            errors.append("finding severity is not allowed")
    return errors


def benchmark_workload(call_count: int, seed: int) -> dict[str, Any]:
    """Measure deterministic evaluation and scoring for one workload size."""
    policies = build_policies()
    workload = build_workload(call_count, seed)
    engine = RuleEngine()
    latencies_ms: list[float] = []
    error_samples: list[dict[str, Any]] = []
    total_findings = 0
    completed_calls = 0
    successful_calls = 0
    error_count = 0

    started_at = datetime.now(timezone.utc)
    tracemalloc.start()
    tracemalloc.reset_peak()
    duration_start = time.perf_counter()

    for call_index, (transcript, expected_codes) in enumerate(workload):
        call_start = time.perf_counter()
        call_errors: list[str] = []
        try:
            findings = engine.evaluate(transcript, policies)
            score = score_findings(findings)
            completed_calls += 1
            total_findings += len(findings)
            call_errors = _validate_result(
                transcript,
                findings,
                expected_codes,
                policies,
                score,
            )
        except Exception as exc:  # Count failures explicitly and keep the workload moving.
            call_errors = [f"evaluation raised {type(exc).__name__}"]
        latency_ms = (time.perf_counter() - call_start) * 1000
        latencies_ms.append(latency_ms)
        if call_errors:
            error_count += 1
            if len(error_samples) < 10:
                error_samples.append({"call_index": call_index, "errors": call_errors})
        else:
            successful_calls += 1

    total_duration_seconds = time.perf_counter() - duration_start
    _, peak_memory_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    calls_per_second = (
        successful_calls / total_duration_seconds if total_duration_seconds > 0 else 0.0
    )
    return {
        "executed_at_utc": started_at.isoformat(),
        "seed": seed,
        "workload_size": call_count,
        "total_calls_processed": call_count,
        "completed_calls": completed_calls,
        "successful_calls": successful_calls,
        "number_of_policies": len(policies),
        "total_findings_detected": total_findings,
        "total_execution_time_seconds": total_duration_seconds,
        "average_latency_ms": (
            sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0
        ),
        "p50_latency_ms": _percentile(latencies_ms, 0.50),
        "p95_latency_ms": _percentile(latencies_ms, 0.95),
        "calls_per_second": calls_per_second,
        "estimated_calls_per_day_at_measured_rate": calls_per_second * 86_400,
        "peak_python_memory_bytes": peak_memory_bytes,
        "error_count": error_count,
        "error_samples": error_samples,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--calls",
        type=int,
        nargs="+",
        default=DEFAULT_WORKLOADS,
        help="One or more workload sizes (default: 1000 5000 10000).",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--output",
        type=Path,
        default=REPOSITORY_ROOT / "benchmarks" / "results.json",
    )
    args = parser.parse_args()
    if any(call_count <= 0 for call_count in args.calls):
        parser.error("all workload sizes must be positive integers")

    results = {
        "benchmark": "VigilAI deterministic RuleEngine + score_findings",
        "python_version": platform.python_version(),
        "operating_system": platform.platform(),
        "seed": args.seed,
        "instrumentation": "tracemalloc enabled during timed evaluation",
        "results": [benchmark_workload(call_count, args.seed) for call_count in args.calls],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    for result in results["results"]:
        print(
            f"{result['workload_size']:>6} calls | "
            f"{result['calls_per_second']:.2f} calls/sec | "
            f"avg {result['average_latency_ms']:.4f} ms | "
            f"p50 {result['p50_latency_ms']:.4f} ms | "
            f"p95 {result['p95_latency_ms']:.4f} ms | "
            f"findings {result['total_findings_detected']} | "
            f"errors {result['error_count']}"
        )
    print(f"Results saved to {args.output}")
    return 0 if all(result["error_count"] == 0 for result in results["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
