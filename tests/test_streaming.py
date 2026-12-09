"""Prove a real consumer sees the first failure before pytest exits."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# Ignore an incomplete last line while a producer is still writing.
def read_events(path):
    if not path.exists():
        return []
    text = path.read_bytes()
    return [json.loads(line) for line in text.split(b"\n")[:-1] if line]


# Block the second test until the parent observes a flushed failure.
@pytest.mark.parametrize("destination", ["default", "file", "stdout", "stderr"])
def test_first_failure_is_available_while_running(tmp_path, destination):
    suite = tmp_path / "test_live.py"
    suite.write_text(
        "from pathlib import Path\nimport time\n"
        "def test_first():\n    assert 1 == 2\n"
        "def test_second():\n"
        "    Path('waiting').touch()\n"
        "    deadline = time.monotonic() + 30\n"
        "    while not Path('release').exists():\n"
        "        assert time.monotonic() < deadline\n"
        "        time.sleep(0.02)\n",
        encoding="utf-8",
    )
    report = tmp_path / "report.jsonl"
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    target = str(report) if destination == "file" else destination
    observed = {"default": stdout, "file": report, "stdout": stdout, "stderr": stderr}[
        destination
    ]
    env = dict(
        os.environ,
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONPATH=str(ROOT / "src"),
        PYTHONIOENCODING="utf-8",
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    flags = (
        ["--context"]
        if destination == "default"
        else ["--context-output", f"jsonl={target}"]
    )
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "pytest_context.plugin",
        "-p",
        "no:cacheprovider",
        "-q",
        *flags,
        str(suite),
    ]
    with stdout.open("wb") as out, stderr.open("wb") as err:
        process = subprocess.Popen(
            command, cwd=tmp_path, env=env, stdout=out, stderr=err
        )
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and process.poll() is None:
                records = read_events(observed)
                if (tmp_path / "waiting").exists() and any(
                    r["event"] == "failure" for r in records
                ):
                    break
                time.sleep(0.02)
            else:
                pytest.fail("first failure was not observable during the run")
            assert process.poll() is None
            assert [r["event"] for r in records] == ["run_start", "failure"]
            assert records[1]["first_failure"] is True
            assert records[1]["nodeid"].endswith("::test_first")
        finally:
            (tmp_path / "release").touch()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    assert process.returncode == 1, stderr.read_text(encoding="utf-8")
    records = read_events(observed)
    assert [r["event"] for r in records] == ["run_start", "failure", "run_end"]
    assert records[-1]["passed"] == records[-1]["failed"] == 1
    if destination == "default":
        assert not (tmp_path / ".pytest-context").exists()
        assert not report.exists()
