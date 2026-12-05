"""Smoke test for the dependency-free complete standalone demonstration."""

from demo_standalone import main


def test_standalone_demo_runs_all_cases_and_checks_invariants(capsys) -> None:
    result = main()

    output = capsys.readouterr().out
    assert result == 0
    assert "Original policy detects a violation" in output
    assert "Changed policy no longer matches that phrase" in output
    assert "Changed policy detects its newly configured phrase" in output
    assert "Benign transcript has no violation" in output
    assert "evidence_is_traceable: Every evidence span exactly matches" in output
    assert "policy_versions_are_snapshotted" in output
    assert "Overall result: PASS" in output
