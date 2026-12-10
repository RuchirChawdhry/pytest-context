"""Validate benchmark calculations and repair scoring with isolated real subprocesses."""

import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODES = ("native", "fixer", "ctrf")
CASES = ("discount", "boundary", "notification", "missing_record")


# Invoke the standalone entrypoint when verifying its CLI contract.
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


# Import the repair library without changing production import behavior.
@pytest.fixture
def repair(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "benchmarks"))
    return importlib.import_module("repair_trials")


# Separate scenarios so xdist can balance them; skip unneeded benchmark warmups.
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux peak RSS")
@pytest.mark.parametrize("scenario", ("mixed", "passing"))
def test_reporter_metrics(tmp_path, scenario):
    output = tmp_path / "metrics"
    invoke(
        "agentic_metrics.py",
        "--tests",
        10,
        "--repeats",
        1,
        "--warmups",
        0,
        "--mode",
        "fixer",
        "--scenario",
        scenario,
        "--capture-raw",
        "--out",
        output,
    )
    data = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert data["warmups"] == 0
    rows = {row["mode"]: row for row in data["samples"]}
    assert set(rows) == {"native", "fixer"}
    assert len(data["samples"]) == 2
    assert all(row["scenario"] == scenario for row in rows.values())
    observed = rows["fixer"]
    if scenario == "mixed":
        assert observed["time_to_first_actionable_ms"] > 0
        assert observed["first_actionable_before_exit_ms"] > 0
        assert observed["tokens_per_failure"] is None
        assert len(observed["failure_records"]) == 1
        evidence = observed["failure_records"][0]["evidence"]
        assert all(
            evidence[k] for k in ("test_identity", "exception", "failure_location")
        )
        assert evidence["entry_argument"] and evidence["return_value"]
        assert observed["completeness"] == sum(evidence.values()) / len(
            data["criteria"]
        )
    else:
        raw = (output / "raw" / scenario / "fixer" / "0" / "stdout").read_bytes()
        assert observed["successful_output_bytes"] == len(raw)
        assert observed["failure_records"] == []
        assert observed["time_to_first_actionable_ms"] is None
    assert all(row["peak_rss_kib"] > 0 for row in rows.values())
    summary = next(r for r in data["summary"] if r["mode"] == "fixer")
    assert summary["runtime_overhead_pct"] == pytest.approx(
        100 * (observed["wall_ms"] / rows["native"]["wall_ms"] - 1)
    )
    assert summary["peak_memory_overhead_kib"] == (
        observed["peak_rss_kib"] - rows["native"]["peak_rss_kib"]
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


# Verify all twelve real baseline reports in four independent xdist scheduling units.
@pytest.mark.parametrize("case", CASES)
def test_repair_trial_evaluator(tmp_path, repair, case):
    output = tmp_path / "trials"
    if case == "discount":
        # Retain a full CLI roundtrip and both CLI rejection paths.
        invoke(
            "repair_trials.py",
            "prepare",
            "--out",
            output,
            "--case",
            case,
            "--mode",
            "native",
            "--mode",
            "fixer",
            "--mode",
            "ctrf",
        )
    else:
        repair.prepare(output, MODES, [case], 1)
    plan = json.loads((output / "plan.json").read_text(encoding="utf-8"))
    trials = {trial["mode"]: trial for trial in plan["trials"]}
    assert set(trials) == set(MODES)
    assert len(plan["trials"]) == len(MODES)
    for mode, trial in trials.items():
        assert trial["case"] == case
        workspace = output / "workspaces" / trial["trial_id"]
        assert not (workspace / "test_held_out.py").exists()
        initial = json.loads(
            (output / "inputs" / (trial["trial_id"] + ".json")).read_text(
                encoding="utf-8"
            )
        )
        raw = initial["diagnostics"].encode("utf-8")
        assert raw and trial["diagnostics_bytes"] == len(raw)
        assert trial["diagnostics_sha256"] == hashlib.sha256(raw).hexdigest()
        assert trial["diagnostics_tokens"] is None
        assert mode in MODES

    if case == "discount":
        correct, overfit = trials["native"], trials["fixer"]
        (output / "workspaces" / correct["trial_id"] / "app.py").write_text(
            "def total(price, quantity, discount):\n    return price * quantity * (1 - discount)\n",
            encoding="utf-8",
        )
        (output / "workspaces" / overfit["trial_id"] / "app.py").write_text(
            "def total(price, quantity, discount):\n    return 54 if discount else price * quantity\n",
            encoding="utf-8",
        )
        trace(output, correct)
        trace(output, overfit)
        invoke("repair_trials.py", "evaluate", "--out", output, expected=2)
        assert not (output / "repair-results.json").exists()
        invoke("repair_trials.py", "evaluate", "--out", output, "--trust-candidates")
        result = json.loads(
            (output / "repair-results.json").read_text(encoding="utf-8")
        )
    else:
        if case == "boundary":
            edited = trials["native"]
            (output / "workspaces" / edited["trial_id"] / "test_public.py").write_text(
                "def test_always_pass():\n    pass\n", encoding="utf-8"
            )
            trace(output, edited)
        elif case == "notification":
            trace(output, trials["fixer"], status="timeout")
        else:
            trace(output, trials["ctrf"], duplicate=True)
        result = repair.evaluate(output)
        assert (
            json.loads((output / "repair-results.json").read_text(encoding="utf-8"))
            == result
        )

    rows = {row["mode"]: row for row in result["trials"]}
    summary = {row["mode"]: row for row in result["summary"]}
    assert set(rows) == set(MODES)
    if case == "discount":
        assert rows["native"]["repair_success"] is True
        assert rows["native"]["passed_tests"] == 5
        assert rows["fixer"]["repair_success"] is False
        assert rows["fixer"]["passed_tests"] == 2
        assert summary["native"]["first_attempt_repair_rate"] == 1
        assert summary["native"]["additional_agent_tool_calls_mean"] == 2
        assert summary["fixer"]["first_attempt_repair_rate"] == 0
        invoke(
            "repair_trials.py",
            "evaluate",
            "--out",
            output,
            "--trust-candidates",
            expected=1,
        )
    elif case == "boundary":
        assert rows["native"]["validation"] == "modified_public_test"
        assert rows["native"]["repair_success"] is False
        assert summary["native"]["first_attempt_repair_rate"] == 0
    elif case == "notification":
        assert rows["fixer"]["validation"] == "timeout"
        assert rows["fixer"]["repair_success"] is False
    else:
        assert rows["ctrf"]["validation"] == "invalid_trace"
        assert rows["ctrf"]["repair_success"] is None
        assert summary["ctrf"]["first_attempt_repair_rate"] is None
    if case != "missing_record":
        assert rows["ctrf"]["validation"] == "missing_trace"
    with pytest.raises(ValueError, match="already finalized"):
        repair.evaluate(output)


# Test cross-case denominators directly, without rerunning the twelve baseline reports.
def test_repair_summary(repair):
    rows = []
    outcomes = {
        ("discount", "native"): (True, "passed"),
        ("discount", "fixer"): (False, "failed"),
        ("boundary", "native"): (False, "modified_public_test"),
        ("notification", "fixer"): (False, "timeout"),
        ("missing_record", "ctrf"): (None, "invalid_trace"),
    }
    for case in CASES:
        for mode in MODES:
            success, validation = outcomes.get((case, mode), (None, "missing_trace"))
            row = {
                "case": case,
                "mode": mode,
                "repair_success": success,
                "validation": validation,
            }
            if success is not None:
                row.update(
                    agent="test-fixture",
                    model="test-fixture",
                    configuration="fixture-only",
                    additional_agent_tool_calls=2,
                )
            rows.append(row)
    summary = {row["mode"]: row for row in repair.summarize(rows)}
    assert summary["native"]["first_attempt_repair_rate"] == 0.5
    assert summary["native"]["additional_agent_tool_calls_mean"] == 2
    assert summary["fixer"]["first_attempt_repair_rate"] == 0
    assert summary["ctrf"]["first_attempt_repair_rate"] is None
    assert all(row["planned_for_mode"] == 4 for row in summary.values())
    assert summary["native"]["scored_for_mode"] == 2
    assert summary["native"]["missing_for_mode"] == 2
    assert summary["fixer"]["scored_for_mode"] == 2
    assert summary["ctrf"]["invalid_for_mode"] == 1
    assert summary["ctrf"]["missing_for_mode"] == 3
