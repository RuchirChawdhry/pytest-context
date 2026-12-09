"""Exercise all seven formats through each output destination."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

try:
    import tomllib
except ImportError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ("json", "json-ctrf", "yaml", "jsonl", "toml", "text", "markdown")


# Launch an isolated real pytest process with the existing synthetic suite.
def run(*args, scenario="failure_cases.py"):
    env = dict(
        os.environ,
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONPATH=str(ROOT / "src"),
        PYTHONIOENCODING="utf-8",
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "pytest_context.plugin",
            "-p",
            "no:cacheprovider",
            "-q",
            *args,
            scenario,
        ],
        cwd=ROOT / "benchmarks" / "synthetic",
        env=env,
        capture_output=True,
        check=False,
        text=True,
        encoding="utf-8",
        timeout=45,
    )


# Parse structured formats with independent readers and check semantic counts.
def validate(fmt, payload, failures=9):
    if fmt == "json-ctrf":
        doc = json.loads(payload)
        assert doc["reportFormat"] == "CTRF"
        assert doc["specVersion"] == "1.0.0"
        summary = doc["results"]["summary"]
        assert summary["failed"] == failures
        assert summary["tests"] == len(doc["results"]["tests"])
        if failures:
            assert "add(2, 3)" in payload
        return
    if fmt == "jsonl":
        events = [json.loads(line) for line in payload.splitlines()]
    elif fmt in ("json", "yaml", "toml"):
        reader = {"json": json.loads, "yaml": yaml.safe_load, "toml": tomllib.loads}[
            fmt
        ]
        events = reader(payload)["events"]
    else:
        if fmt == "text" and failures == 0:
            assert re.fullmatch(r"PASS 4/4 tests · [0-9]+\.[0-9]{2}s\n", payload)
            return
        assert f"{failures} failure events" in payload
        if failures:
            assert "add(2, 3)" in payload
        return
    assert events[0]["event"] == "run_start"
    assert events[-1]["event"] == "run_end"
    assert sum(e["event"] == "failure" for e in events) == failures
    if failures:
        assert any("add(2, 3)" in s["text"] for s in events[1]["streams"])


# Every format is independently usable as a real file or a clean stream.
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("destination", ("file", "stdout", "stderr"))
def test_format(tmp_path, fmt, destination):
    target = tmp_path / "result" if destination == "file" else destination
    result = run("--context-format", fmt, "--context-file", str(target))
    assert result.returncode == 1, result.stdout + result.stderr
    payload = (
        target.read_text(encoding="utf-8")
        if destination == "file"
        else getattr(result, destination)
    )
    validate(fmt, payload)


# A successful run is valid in each format, without fake failure entries.
@pytest.mark.parametrize("fmt", FORMATS)
def test_success(fmt):
    result = run("--context-output", f"{fmt}=stdout", scenario="success_cases.py")
    assert result.returncode == 0, result.stderr
    validate(fmt, result.stdout, failures=0)
    if fmt == "json-ctrf":
        assert json.loads(result.stdout)["results"]["summary"]["passed"] == 4


# One invocation can write multiple files and both streams.
def test_multiple(tmp_path):
    path = tmp_path / "events.jsonl"
    result = run(
        "--context-output",
        f"jsonl={path}",
        "--context-output",
        "json=stdout",
        "--context-output",
        "yaml=stderr",
    )
    assert result.returncode == 1, result.stderr
    validate("json", result.stdout)
    validate("yaml", result.stderr)
    validate("jsonl", path.read_text(encoding="utf-8"))


# A document must not be corrupted by overlapping output options.
@pytest.mark.parametrize(
    "args",
    [
        ("--context-output", "json=stdout", "--context-output", "yaml=stdout"),
        ("--context-format", "bogus"),
        ("--context-output", "json=stdout", "-s"),
    ],
)
def test_invalid(args):
    assert run(*args).returncode == 4


# A format without a destination writes only to stdout.
@pytest.mark.parametrize("fmt", FORMATS)
def test_default_destination(fmt):
    result = run("--context-format", fmt)
    assert result.returncode == 1, result.stderr
    validate(fmt, result.stdout)


# The conventional dash is an alias for stdout.
def test_stdout_dash():
    result = run("--context-file", "-")
    assert result.returncode == 1, result.stderr
    validate("jsonl", result.stdout)


# A stream cannot be mixed with human-readable live output or duplicate aliases.
@pytest.mark.parametrize(
    "args",
    [
        ("--context", "--context-live"),
        ("--context-output", "jsonl=-", "--context-output", "json=stdout"),
        ("--context-file", ""),
    ],
)
def test_default_conflicts(args):
    assert run(*args).returncode == 4
