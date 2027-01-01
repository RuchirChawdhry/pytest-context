"""Verify the query CLI consumes independent JSONL records."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVENTS = [
    {"event": "run_start"},
    {"event": "failure", "nodeid": "a"},
    {"event": "failure", "nodeid": "b"},
    {"event": "run_end", "failed": 2},
]
PAYLOAD = "".join(json.dumps(event) + "\n" for event in EVENTS)


# Invoke the actual CLI entry function in a fresh process.
def query(command, *args, data=""):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from pytest_context.cli import main; raise SystemExit(main())",
            command,
            *args,
        ],
        input=data,
        text=True,
        capture_output=True,
        check=False,
        env=env,
        timeout=15,
    )


# Stdin and explicit files have identical selection behavior.
@pytest.mark.parametrize(
    "command,expected",
    [
        ("first", EVENTS[1:2]),
        ("failures", EVENTS[1:3]),
        ("summary", EVENTS[3:]),
    ],
)
def test_query_destinations(tmp_path, command, expected):
    path = tmp_path / "events.jsonl"
    path.write_text(PAYLOAD, encoding="utf-8")
    for result in (
        query(command, data=PAYLOAD),
        query(command, "--file", str(path)),
        query(command, "--file", "-", data=PAYLOAD),
    ):
        assert result.returncode == 0, result.stderr
        assert [json.loads(line) for line in result.stdout.splitlines()] == expected


# A partial final line from an interrupted producer is ignored.
def test_interrupted_input():
    result = query("failures", data=PAYLOAD + '{"event":')
    assert result.returncode == 0, result.stderr
    assert [json.loads(line) for line in result.stdout.splitlines()] == EVENTS[1:3]


# Reject corrupt complete records without echoing sensitive input or a traceback.
@pytest.mark.parametrize("bad", ["[]", "null", '{"value":NaN}', "{"])
def test_invalid_record(bad):
    result = query("first", data='{"event":"run_start"}\n' + bad + "\n")
    assert result.returncode == 2
    assert "line 2:" in result.stderr
    assert "Traceback" not in result.stderr
    assert not result.stdout
