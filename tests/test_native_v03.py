"""Focused real-pytest smoke tests for v0.3 native extensions."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SUITE = """
import os
import warnings
import pytest

try:
    from builtins import ExceptionGroup
except ImportError:
    from exceptiongroup import ExceptionGroup

@pytest.mark.parametrize("actual", [3.0], ids=["measurement"])
def test_measure(actual):
    warnings.warn("calibration", UserWarning)
    assert actual == pytest.approx(3.0 if os.environ.get("FIXED") else 1.0, abs=0.1)

@pytest.fixture
def broken():
    raise RuntimeError("fixture broken")

def test_fixture(broken):
    pass

def test_group():
    error = ValueError("first")
    if hasattr(error, "add_note"):
        error.add_note("note")
    else:
        error.__notes__ = ["note"]
    raise ExceptionGroup("batch", [error, TypeError("second")])

@pytest.mark.xfail(reason="expected")
def test_expected():
    assert False

@pytest.mark.xfail(reason="unexpected pass")
def test_unexpected():
    pass

@pytest.mark.xfail(strict=True, reason="strict pass")
def test_strict():
    pass

@pytest.mark.skip(reason="skip")
def test_skip():
    pass

def test_ok():
    pass
"""


# Keep pytest itself responsible for execution, capture and exit status.
def run_suite(path, *flags, fixed=False):
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "FIXED"):
        env.pop(key, None)
    if fixed:
        env["FIXED"] = "1"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "pytest_context.plugin",
            "--context",
            "--context-args",
            "--context-cache-history",
            "--context-warnings",
            "--context-inventory",
            "--context-verbosity",
            "minimal",
            *flags,
        ],
        cwd=path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=90,
    )
    assert result.returncode in (0, 1), result.stdout + result.stderr
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


# One mixed workload exercises native exception, fixture, parameter, warning and cache APIs.
@pytest.mark.parametrize("parallel", [False, True])
def test_native_diagnostics(tmp_path, parallel):
    if parallel:
        pytest.importorskip("xdist")
    (tmp_path / "test_native.py").write_text(SUITE, encoding="utf-8")
    flags = ["-p", "xdist.plugin", "-n", "2"] if parallel else []
    code, events = run_suite(tmp_path, *flags)
    assert code == 1
    failures = {
        e["nodeid"].split("::")[-1]: e for e in events if e["event"] == "failure"
    }
    assert len(failures) == 4, events
    measurement = failures["test_measure[measurement]"]["error"]
    assert measurement["parameters"]["values"]["actual"]["value"] == 3.0
    comparisons = measurement["assertion"]["comparisons"]
    approx = next(c["approx"] for c in comparisons if "approx" in c)
    assert approx["expected"]["value"] == 1.0
    assert approx["absolute_difference"] == 2.0
    fixture = failures["test_fixture"]["error"]["fixtures"]
    assert fixture["setup_failures"][0]["name"] == "broken"
    group = failures["test_group"]["error"]
    assert [child["type"] for child in group["exceptions"]] == [
        "ValueError",
        "TypeError",
    ]
    assert group["exceptions"][0]["notes"] == ["note"]
    end = events[-1]
    assert end["outcomes"]["xfailed"] == 1
    assert end["outcomes"]["xpassed"] == 1
    assert end["outcomes"]["xpassed_strict"] == 1
    assert end["outcomes"]["error"] == 1
    assert any(warning["message"] == "calibration" for warning in end["warnings"])
    inventory = [e for e in events if e["event"] == "inventory"]
    assert inventory[0]["selected_count"] == 8
    assert len(end["delta"]["new"]) == 4
    if parallel:
        assert all(e.get("worker_id") for e in failures.values())
    code, events = run_suite(tmp_path, *flags, "-k", "test_measure", fixed=True)
    assert code == 0
    assert len(events[-1]["delta"]["resolved"]) == 1
    assert len(events[-1]["delta"]["not_run"]) == 3
