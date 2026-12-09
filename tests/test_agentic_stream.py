"""Black-box and protocol checks for independent agentic repair evidence."""

import json
import os
import subprocess
import sys
from pathlib import Path

from pytest_context.processors.budget import event_bytes
from pytest_context.processors.compact import compact_event, restore_sources
from pytest_context.protocol import scan, validator
from pytest_context.query import select

ROOT = Path(__file__).resolve().parents[1]


# Use the plugin in a fresh process, without third-party auto-loading.
def run_suite(tmp_path, *flags):
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "pytest_context.plugin",
            "-q",
            "--context",
            *flags,
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=45,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    return [json.loads(line) for line in result.stdout.splitlines()]


# Exercise actual arguments, returns, exceptional exits, mocks and dependencies.
def test_agentic_evidence(tmp_path):
    (tmp_path / "helper.py").write_text("OFFSET = 1\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(
        "from helper import OFFSET\n"
        "def compute(value):\n    return value + OFFSET\n"
        "def nothing():\n    return None\n"
        "def explode():\n    raise ValueError('bad')\n",
        encoding="utf-8",
    )
    (tmp_path / "test_app.py").write_text(
        "from unittest.mock import Mock\n"
        "from app import compute, explode, nothing\n"
        "def test_result():\n"
        "    assert nothing() is None\n"
        "    assert compute(4) == 8\n"
        "def test_exception():\n    explode()\n"
        "def test_mock():\n"
        "    mock = Mock()\n"
        "    mock(3, token='private')\n"
        "    mock.assert_called_once_with(4, token='private')\n",
        encoding="utf-8",
    )
    events = run_suite(
        tmp_path,
        "--context-args",
        "--context-returns",
        "--context-mocks",
        "--context-dependencies",
        "--context-metrics",
    )
    failures = {
        e["nodeid"].split("::")[-1]: e for e in events if e["event"] == "failure"
    }
    result = failures["test_result"]
    calls = {call["function"]: call for call in result["error"]["related_calls"]}
    assert calls["compute"]["arguments_at_entry"]["value"]["value"] == 4
    assert calls["compute"]["returned"]["value"] == 5
    assert calls["compute"]["return_status"] == "returned"
    assert calls["nothing"]["returned"]["type"] == "NoneType"
    assert calls["compute"]["caller"]["function"] == "test_result"
    assert result["error"]["assertion"]["expression"] == "compute(4) == 8"
    assert result["error"]["attribution"]["basis"] == "observed_direct_calls"
    assert any(
        edge["from"] == "app.py" and edge["to"] == "helper.py"
        for edge in result["error"]["dependencies"]
    )
    assert result["rerun"]["argv"][-1] == result["nodeid"]
    assert result["latency"]["controller_processing_ns"] >= 0
    exception = failures["test_exception"]["error"]
    assert exception["attribution"]["basis"] == "production_traceback"
    assert exception["attribution"]["function"] == "explode"
    call = next(c for c in exception["related_calls"] if c["function"] == "explode")
    assert call["return_status"] == "unwound_or_unknown" and "returned" not in call
    mock = failures["test_mock"]["error"]["mock"]
    assert mock["actual_count"] == mock["expected_count"] == 1
    assert mock["actual_calls"][0]["args"][0]["value"] == 3
    assert mock["expected"]["args"][0]["value"] == 4
    assert mock["actual_calls"][0]["kwargs"]["token"]["repr"] == "[redacted]"
    assert events[-1]["latency"]["failure_writes"] == 3
    assert (
        events[-1]["latency"]["write_total_ns"] >= events[-1]["latency"]["write_max_ns"]
    )
    check = validator()
    for event in events:
        check.validate(event)


# Compact payloads stay independently decodable after source filtering.
def test_compact_and_projection():
    source = "def example():\n    return " + "'long' * 20\n" * 12
    frame = {
        "file": "app.py",
        "function": "example",
        "line": 2,
        "source": source,
        "source_start": 1,
    }
    failure = {
        "schema": 1,
        "event": "failure",
        "run_id": "run",
        "seq": 2,
        "nodeid": "test_app.py::test_x",
        "phase": "call",
        "fingerprint": "group",
        "first_failure": True,
        "error": {
            "type": "AssertionError",
            "message": "assert 1 == 2",
            "frames": [frame],
            "related_calls": [dict(frame, line=1)],
            "assertion": {"explanation": "assert 1 == 2"},
        },
    }
    compact = compact_event(failure)
    assert compact["compact"]
    assert event_bytes(compact) < event_bytes(failure)
    assert (
        compact["error"]["related_calls"][0]["source_ref"]
        == compact["error"]["frames"][0]["source_id"]
    )
    assert restore_sources(compact)["error"]["related_calls"][0]["source"] == source
    projected = next(select([compact], "first", fields={"source", "related_calls"}))
    assert projected["error"]["related_calls"][0]["source"] == source
    validator().validate(compact)
    assert "source" in failure["error"]["related_calls"][0]


# Verify grouping emits immediately, keeping every group's first record.
def test_live_unique():
    # Generate events incrementally to exercise streaming selection.
    def records():
        for seq, group in enumerate(("a", "a", "b"), 1):
            yield {
                "event": "failure",
                "run_id": "run",
                "seq": seq,
                "fingerprint": group,
                "source_fingerprint": "same",
                "nodeid": str(seq),
                "phase": "call",
                "error": {"type": "AssertionError"},
            }

    iterator = select(records(), "unique")
    assert next(iterator)["seq"] == 1
    assert [event["seq"] for event in iterator] == [3]
    assert [
        event["seq"] for event in select(records(), "unique", group_by="source")
    ] == [1]


# Distinguish a truncated tail from malformed complete records and sequence gaps.
def test_stream_recovery(tmp_path):
    path = tmp_path / "events.jsonl"
    start = {"schema": 1, "run_id": "x", "seq": 1, "event": "run_start"}
    end = {
        "schema": 1,
        "run_id": "x",
        "seq": 2,
        "event": "run_end",
        "exit_code": 0,
        "failure_events": 0,
        "passed": 0,
        "failed": 0,
        "skipped": 0,
    }
    path.write_text(json.dumps(start) + "\n" + '{"schema":', encoding="utf-8")
    recovered = []
    status = scan(str(path), emit=recovered.append, check=validator())
    assert recovered == [start] and status["partial_line"]
    assert not status["complete"] and not status["errors"]
    path.write_text(json.dumps(start) + "\n" + json.dumps(end) + "\n", encoding="utf-8")
    assert scan(str(path), check=validator())["complete"]
    path.write_text(
        json.dumps(start) + "\n" + "not json\n" + json.dumps(dict(end, seq=3)) + "\n",
        encoding="utf-8",
    )
    status = scan(str(path))
    assert not status["complete"] and len(status["errors"]) == 2
