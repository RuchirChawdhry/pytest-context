"""Small integration smoke test for native xdist reporting."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# Assert the controller writes a single ordered report from two real workers.
def test_parallel(tmp_path):
    pytest.importorskip("xdist")
    suite = tmp_path / "test_parallel_sample.py"
    suite.write_text(
        "import pytest\n@pytest.mark.parametrize('n', range(6))\ndef test_values(n):\n    assert n < 2\n",
        encoding="utf-8",
    )
    report = tmp_path / "events.jsonl"
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "xdist.plugin",
            "-p",
            "pytest_context.plugin",
            "-n",
            "2",
            "--context-output",
            f"jsonl={report}",
            str(suite),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )
    assert run.returncode == 1, run.stdout + run.stderr
    events = [
        json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
    ]
    assert [e["event"] for e in events] == ["run_start"] + ["failure"] * 4 + ["run_end"]
    assert [e["seq"] for e in events] == list(range(1, 7))
    assert len({e["run_id"] for e in events}) == 1
    assert all(e.get("worker_id", "").startswith("gw") for e in events[1:-1])
    assert all(e["error"]["frames"] for e in events[1:-1])
    assert events[-1]["passed"] == 2 and events[-1]["failed"] == 4
