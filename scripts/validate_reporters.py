"""Smoke-check native pytest and pytest-context in the already synced environment."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# Exercise both reporters with real pytest and verify the installed query CLI.
def main():
    output = ROOT / "benchmarks" / "results" / "validation"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "benchmarks" / "run.py"),
            "--reporter",
            "pytest",
            "--reporter",
            "pytest-context",
            "--current-env",
            "--out",
            str(output),
        ],
        cwd=ROOT,
        check=True,
    )
    expected = {"success": (4, 0), "failure": (0, 9), "mixed": (4, 9)}
    for scenario, (passed, failed) in expected.items():
        report = output / "pytest-context" / scenario / "report.jsonl"
        events = [
            json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
        ]
        assert events[0]["event"] == "run_start"
        assert events[-1]["event"] == "run_end"
        assert events[-1]["passed"] == passed, events[-1]
        assert events[-1]["failed"] == failed, events[-1]
        assert sum(e["event"] == "failure" for e in events) == failed
    report = output / "pytest-context" / "collection" / "report.jsonl"
    events = [
        json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
    ]
    assert events[-1]["collection_errors"] == 1
    assert any(e.get("phase") == "collection" for e in events)
    report = output / "pytest-context" / "failure" / "report.jsonl"
    # Use the installed CLI, not a mock or a second reporting implementation.
    cli = Path(sys.executable).parent / (
        "pytest-context.exe" if os.name == "nt" else "pytest-context"
    )
    first = subprocess.run(
        [str(cli), "first", "--file", str(report)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(first.stdout)["event"] == "failure"
    print("Native pytest, pytest-context and query CLI smoke checks passed.")


if __name__ == "__main__":
    main()
