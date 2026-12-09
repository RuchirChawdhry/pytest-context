"""Validate benchmark calculations and repair scoring using real subprocesses."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# Invoke the same standalone entrypoints that users and CI run.
def invoke(script, *args, expected=0):
    run = subprocess.run(
        [sys.executable, str(ROOT / "benchmarks" / script), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert run.returncode == expected, run.stdout + run.stderr
    return run


# Verify real output, exact oracle counts, consumer timing and paired native baseline.
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux peak RSS")
def test_reporter_metrics(tmp_path):
    output = tmp_path / "metrics"
    invoke(
        "agentic_metrics.py",
        "--tests",
        10,
        "--repeats",
        1,
        "--mode",
        "fixer",
        "--scenario",
        "mixed",
        "--scenario",
        "passing",
        "--capture-raw",
        "--out",
        output,
    )
    data = json.loads((output / "metrics.json").read_text())
    rows = {(row["scenario"], row["mode"]): row for row in data["samples"]}
    assert set(rows) == {
        ("mixed", "native"),
        ("mixed", "fixer"),
        ("passing", "native"),
        ("passing", "fixer"),
    }
    mixed = rows["mixed", "fixer"]
    assert mixed["time_to_first_actionable_ms"] > 0
    assert mixed["first_actionable_before_exit_ms"] > 0
    assert mixed["tokens_per_failure"] is None
    assert len(mixed["failure_records"]) == 1
    evidence = mixed["failure_records"][0]["evidence"]
    assert all(evidence[k] for k in ("test_identity", "exception", "failure_location"))
    assert evidence["entry_argument"] and evidence["return_value"]
    assert mixed["completeness"] == sum(evidence.values()) / len(data["criteria"])
    passing = rows["passing", "fixer"]
    raw = (output / "raw" / "passing" / "fixer" / "0" / "stdout").read_bytes()
    assert passing["successful_output_bytes"] == len(raw)
    assert passing["failure_records"] == []
    assert passing["time_to_first_actionable_ms"] is None
    assert all(row["peak_rss_kib"] > 0 for row in rows.values())
    summary = next(
        r for r in data["summary"] if r["scenario"] == "mixed" and r["mode"] == "fixer"
    )
    assert summary["runtime_overhead_pct"] == pytest.approx(
        100 * (mixed["wall_ms"] / rows["mixed", "native"]["wall_ms"] - 1)
    )
    assert summary["peak_memory_overhead_kib"] == (
        mixed["peak_rss_kib"] - rows["mixed", "native"]["peak_rss_kib"]
    )
    assert data["agent_metrics"]["first_attempt_repair_rate"] is None


# Write artificial trace fixtures only for testing the evaluator, not as agent observations.
def trace(output, trial, status="submitted", duplicate=False):
    trial_id = trial["trial_id"]
    rows = [
        {
            "event": "attempt_start",
            "trial_id": trial_id,
            "agent": "test-fixture",
            "model": "test-fixture",
            "configuration": "fixture-only",
            "diagnostics_sha256": trial["diagnostics_sha256"],
        },
        {"event": "tool_call", "call_id": "1", "name": "read"},
        {"event": "tool_call", "call_id": "1" if duplicate else "2", "name": "edit"},
        {"event": "attempt_end", "trial_id": trial_id, "status": status},
    ]
    (output / "traces" / (trial_id + ".jsonl")).write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


# Exercise all cases and real report modes, then score correct/overfit/invalid/missing attempts.
def test_repair_trial_evaluator(tmp_path):
    output = tmp_path / "trials"
    invoke(
        "repair_trials.py",
        "prepare",
        "--out",
        output,
        "--mode",
        "native",
        "--mode",
        "fixer",
        "--mode",
        "ctrf",
    )
    plan = json.loads((output / "plan.json").read_text())
    trials = {(trial["case"], trial["mode"]): trial for trial in plan["trials"]}
    assert len(trials) == 12
    for trial in trials.values():
        workspace = output / "workspaces" / trial["trial_id"]
        assert not (workspace / "test_held_out.py").exists()
        assert trial["diagnostics_bytes"] > 0
        initial = json.loads(
            (output / "inputs" / (trial["trial_id"] + ".json")).read_text()
        )
        assert initial["diagnostics"]
    correct = trials["discount", "native"]
    overfit = trials["discount", "fixer"]
    edited = trials["boundary", "native"]
    abandoned = trials["notification", "fixer"]
    invalid = trials["missing_record", "ctrf"]
    (output / "workspaces" / correct["trial_id"] / "app.py").write_text(
        "def total(price, quantity, discount):\n    return price * quantity * (1 - discount)\n"
    )
    (output / "workspaces" / overfit["trial_id"] / "app.py").write_text(
        "def total(price, quantity, discount):\n    return 54 if discount else price * quantity\n"
    )
    (output / "workspaces" / edited["trial_id"] / "test_public.py").write_text(
        "def test_always_pass():\n    pass\n"
    )
    for trial in (correct, overfit, edited):
        trace(output, trial)
    trace(output, abandoned, status="timeout")
    trace(output, invalid, duplicate=True)
    invoke("repair_trials.py", "evaluate", "--out", output, expected=2)
    invoke("repair_trials.py", "evaluate", "--out", output, "--trust-candidates")
    result = json.loads((output / "repair-results.json").read_text())
    rows = {row["trial_id"]: row for row in result["trials"]}
    assert rows[correct["trial_id"]]["repair_success"] is True
    assert rows[correct["trial_id"]]["passed_tests"] == 5
    assert rows[overfit["trial_id"]]["repair_success"] is False
    assert rows[overfit["trial_id"]]["passed_tests"] == 2
    assert rows[edited["trial_id"]]["validation"] == "modified_public_test"
    assert rows[abandoned["trial_id"]]["validation"] == "timeout"
    assert rows[invalid["trial_id"]]["validation"] == "invalid_trace"
    assert rows[trials["discount", "ctrf"]["trial_id"]]["repair_success"] is None
    summary = {row["mode"]: row for row in result["summary"]}
    assert summary["native"]["first_attempt_repair_rate"] == 0.5
    assert summary["native"]["additional_agent_tool_calls_mean"] == 2
    assert summary["fixer"]["first_attempt_repair_rate"] == 0
    assert summary["ctrf"]["first_attempt_repair_rate"] is None
    invoke(
        "repair_trials.py",
        "evaluate",
        "--out",
        output,
        "--trust-candidates",
        expected=1,
    )
