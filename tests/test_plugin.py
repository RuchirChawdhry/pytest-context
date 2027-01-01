"""Black-box integration tests for actual pytest subprocesses."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# Exercise the same synthetic corpus used for competitor comparisons.
def run_case(tmp_path, *cases, extra=(), enabled=True):
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    path = tmp_path / "report.jsonl"
    flags = ["--context", "--context-file", str(path)] if enabled else []
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "pytest_context.plugin",
            "-p",
            "no:cacheprovider",
            "-q",
            *flags,
            *extra,
            *cases,
        ],
        cwd=ROOT / "benchmarks" / "synthetic",
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=45,
    )
    records = (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if path.exists()
        else []
    )
    return run, records


# Successful tests produce only run metadata, not repetitive per-test records.
def test_success(tmp_path):
    run, records = run_case(tmp_path, "success_cases.py")
    assert run.returncode == 0, run.stderr
    assert [r["event"] for r in records] == ["run_start", "run_end"]
    assert records[-1]["passed"] == 4


# Every failed phase is independently actionable, including repeated assertions.
def test_failures(tmp_path):
    run, records = run_case(
        tmp_path, "failure_cases.py", extra=("--context-live", "--tb=no")
    )
    assert run.returncode == 1, run.stderr
    failures = [r for r in records if r["event"] == "failure"]
    assert len(failures) == 9
    assert sum(r["first_failure"] for r in failures) == 1
    assert {r["phase"] for r in failures} == {"setup", "call", "teardown"}
    assert records[-1]["failed"] == 9
    assert records[-1]["passed"] == 0
    assert len({r["run_id"] for r in records}) == 1
    assert [r["seq"] for r in records] == list(range(1, len(records) + 1))
    repeated = [r for r in failures if "test_repeated_failure" in r["nodeid"]]
    assert len({r["fingerprint"] for r in repeated}) == 1
    scalar = failures[0]
    assert "5 == 6" in scalar["error"]["message"]
    assert "def test_scalar_assertion" in scalar["error"]["frames"][-1]["source"]
    assert any("add(2, 3)" in s["text"] for s in scalar["streams"])
    chained = next(r for r in failures if "test_chained_exception" in r["nodeid"])
    assert chained["error"]["cause"]["type"] == "KeyError"
    assert "test_scalar_assertion [call]" in run.stdout


# Broken imports still produce a terminal run summary and a failure event.
def test_collection(tmp_path):
    run, records = run_case(tmp_path, "collection_cases.py")
    assert run.returncode == 2, run.stderr
    assert records[1]["phase"] == "collection"
    assert "synthetic collection error" in records[1]["error"]["message"]
    assert records[-1]["collection_errors"] == 1


# Source and output are suppressible and normal pytest stays unchanged.
def test_opt_out(tmp_path):
    run, records = run_case(tmp_path, "success_cases.py", enabled=False)
    assert run.returncode == 0 and not records
    run, records = run_case(
        tmp_path,
        "failure_cases.py",
        extra=("--context-no-source", "--context-no-streams"),
    )
    assert run.returncode == 1
    assert "streams" not in records[1]
    assert all("source" not in frame for frame in records[1]["error"]["frames"])


# Local variables are opt-in, with basic name-based secret filtering.
def test_locals(tmp_path):
    run, records = run_case(tmp_path, "failure_cases.py", extra=("--context-locals",))
    assert run.returncode == 1
    assert records[1]["error"]["frames"][-1]["locals"]["actual"] == "5"


# Reporting an explicit cause must never invoke its truth protocol.
def test_exception_truth(tmp_path):
    path = tmp_path / "test_causes.py"
    path.write_text(
        """
class Cause(Exception):
    # Simulate exceptions whose truth test is unsafe or false.
    def __bool__(self):
        if self.args[0] == "unsafe":
            raise ValueError("truth probe")
        return False

# Exercise both branches in a single real pytest process.
def test_unsafe():
    raise RuntimeError("outer") from Cause("unsafe")

# A false-valued cause must survive serialization.
def test_false():
    raise RuntimeError("outer") from Cause("false")
""",
        encoding="utf-8",
    )
    run, records = run_case(tmp_path, str(path))
    assert run.returncode == 1, run.stdout
    assert records[-1]["failure_events"] == records[-1]["failed"] == 2
    assert [r["error"]["cause"]["message"] for r in records[1:-1]] == [
        "unsafe",
        "false",
    ]
