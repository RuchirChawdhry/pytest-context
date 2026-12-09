"""Use pytest's native configuration parsing, not a replacement parser."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# Verify typed native defaults and CLI precedence in both native TOML locations.
@pytest.mark.parametrize(
    "filename, header",
    [("pytest.toml", "[pytest]"), ("pyproject.toml", "[tool.pytest]")],
)
def test_native_configuration(tmp_path, filename, header):
    (tmp_path / filename).write_text(
        header + '\nminversion = "9.2"\nstrict_config = true\n'
        'context_enabled = true\ncontext_verbosity = "minimal"\n'
        'context_max_chars = 300\ncontext_exclude = ["stdout"]\n',
        encoding="utf-8",
    )
    (tmp_path / "test_example.py").write_text(
        "def test_fail():\n    print('hello')\n    assert 1 == 2\n", encoding="utf-8"
    )
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    command = [sys.executable, "-m", "pytest", "-p", "pytest_context.plugin", "-q"]
    result = subprocess.run(
        command,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    event = next(
        row
        for row in map(json.loads, result.stdout.splitlines())
        if row["event"] == "failure"
    )
    assert "source" not in event["error"]["frames"][-1]
    result = subprocess.run(
        command + ["--context-verbosity", "standard"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    event = next(
        row
        for row in map(json.loads, result.stdout.splitlines())
        if row["event"] == "failure"
    )
    assert "source" in event["error"]["frames"][-1]
    assert not any(
        "stdout" in section["section"] for section in event.get("streams", [])
    )
