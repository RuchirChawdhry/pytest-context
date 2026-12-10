"""Verify scheduling history, fixture placement, and native worker telemetry."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pytest_context.scheduling import (
    CACHE_KEY,
    clean_history,
    priority,
    recommended_workers,
)

ROOT = Path(__file__).resolve().parents[1]


# Exercise the real command-line plugin with no ambient third-party plugins.
def run(path, *args, expected=0):
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_XDIST_AUTO_NUM_WORKERS"):
        env.pop(key, None)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "pytest_context.plugin", "-q", *args],
        cwd=path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )
    assert proc.returncode == expected, proc.stdout + proc.stderr
    return proc.stdout


# Test history sanitization and deterministic cold/warm worker selection.
def test_scheduling_policy():
    history = clean_history(
        {
            "slow": {"seconds": 5, "failed": False},
            "failed": {"seconds": 1, "failed": True},
            "bad": {"seconds": -1},
        }
    )
    assert set(history) == {"slow", "failed"}
    assert sorted(history, key=lambda n: priority(n, history, "duration")) == [
        "slow",
        "failed",
    ]
    assert sorted(history, key=lambda n: priority(n, history, "failure")) == [
        "failed",
        "slow",
    ]
    assert recommended_workers({}, ["tests"], 8, 4) == 2
    assert (
        recommended_workers(
            {"last": {"selection": ["tests"], "seconds": 100, "count": 10}},
            ["tests"],
            8,
            4,
        )
        == 4
    )
    assert (
        recommended_workers(
            {"last": {"selection": ["tests"], "seconds": 0.1, "count": 10}},
            ["tests"],
            8,
            4,
        )
        == 1
    )


# Learn real passing/failing phase timings and use them in a second collection.
def test_history_and_order(tmp_path):
    (tmp_path / "test_order.py").write_text(
        "import time\n"
        "def test_fast_failure():\n    assert False\n"
        "def test_slow():\n    time.sleep(0.06)\n"
        "def test_fast():\n    pass\n",
        encoding="utf-8",
    )
    run(tmp_path, "--context-schedule", "duration", expected=1)
    path = tmp_path / ".pytest_cache" / "v" / CACHE_KEY
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["history"]) == 3
    assert data["history"]["test_order.py::test_fast_failure"]["failed"]
    assert data["history"]["test_order.py::test_slow"]["seconds"] >= 0.05
    assert data["last"]["count"] == 3
    output = run(tmp_path, "--context-schedule", "duration", "--collect-only")
    assert output.index("::test_slow") < output.index("::test_fast_failure")
    output = run(tmp_path, "--context-schedule", "failure", "--collect-only")
    assert output.index("::test_fast_failure") < output.index("::test_slow")
    assert path.exists()


# Native loadgroup must keep tests sharing a reusable module fixture in one worker.
def test_fixture_affinity_and_stats(tmp_path):
    pytest.importorskip("xdist")
    (tmp_path / "conftest.py").write_text(
        "import pytest\n@pytest.fixture(scope='module')\ndef shared():\n    return 1\n",
        encoding="utf-8",
    )
    for name in ("a", "b"):
        (tmp_path / f"test_{name}.py").write_text(
            "import os\nfrom pathlib import Path\nimport pytest\n"
            "@pytest.mark.parametrize('n', range(4))\n"
            "def test_shared(shared, n):\n"
            f"    Path('{name}-' + str(n)).write_text(os.environ['PYTEST_XDIST_WORKER'])\n"
            "    assert shared == 1\n",
            encoding="utf-8",
        )
    run(
        tmp_path,
        "-p",
        "xdist.plugin",
        "-n",
        "2",
        "--dist",
        "loadgroup",
        "--context-schedule",
        "fixture",
        "--context-affinity",
        "shared",
        "--context-worker-stats",
        "workers.json",
    )
    for name in ("a", "b"):
        assert len({(tmp_path / f"{name}-{n}").read_text() for n in range(4)}) == 1
    stats = json.loads((tmp_path / "workers.json").read_text())
    assert stats["exit_code"] == 0
    assert len(stats["workers"]) == 2
    assert sum(row["tests"] for row in stats["workers"].values()) == 8
    for row in stats["workers"].values():
        assert 0 <= row["utilization"] <= 1
        if sys.platform.startswith("linux") or sys.platform in ("darwin", "win32"):
            assert row["peak_rss_bytes"] > 0
    history = json.loads((tmp_path / ".pytest_cache" / "v" / CACHE_KEY).read_text())
    assert len(history["history"]) == 8
    assert all("@pc-" not in key for key in history["history"])


# Exercise adaptive xdist selection and consumer-safe JSONL telemetry together.
def test_adaptive_failure_stream(tmp_path):
    pytest.importorskip("xdist")
    (tmp_path / "test_fail.py").write_text(
        "def test_fail():\n    assert False\ndef test_pass():\n    assert True\n",
        encoding="utf-8",
    )
    output = run(
        tmp_path,
        "-p",
        "xdist.plugin",
        "-n",
        "auto",
        "--dist",
        "load",
        "--context-adaptive-workers",
        "--context-max-workers",
        "2",
        "--context-schedule",
        "failure",
        "--context-worker-stats",
        "workers.json",
        "--context",
        expected=1,
    )
    events = [json.loads(line) for line in output.splitlines()]
    assert [e["event"] for e in events] == ["run_start", "failure", "run_end"]
    assert events[-1]["failed"] == events[-1]["passed"] == 1
    stats = json.loads((tmp_path / "workers.json").read_text())
    assert 1 <= len(stats["workers"]) <= 2
    assert sum(row["tests"] for row in stats["workers"].values()) == 2
