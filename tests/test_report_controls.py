"""Exercise report-only controls via real pytest invocations."""

from test_context_v02 import run_suite


# Explicit projection retains the identity and location and removes unwanted evidence.
def test_field_selection(tmp_path):
    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    print('visible')\n    assert 1 == 2\n"
    )
    code, records = run_suite(
        tmp_path, "--context-include", "assertion,stdout", "--context-exclude", "stdout"
    )
    assert code == 1
    failure = records[1]
    assert failure["nodeid"].endswith("::test_bad")
    assert failure["error"]["type"] == "AssertionError"
    assert failure["error"]["frames"][-1]["line"] == 3
    assert "source" not in failure["error"]["frames"][-1]
    assert "assertion" in failure["error"]
    assert "related_calls" not in failure["error"]
    assert "streams" not in failure


# Named profiles configure exports; explicit CLI selection wins.
def test_profiles(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest-context.profiles.agent]\ninclude = ["assertion"]\nverbosity = "minimal"\n'
    )
    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    print('visible')\n    assert 1 == 2\n"
    )
    _, records = run_suite(
        tmp_path,
        "--context-profile",
        "agent",
        "--context-include",
        "stdout",
        "--context-verbosity",
        "full",
    )
    assert "assertion" not in records[1]["error"]
    assert any("visible" in s["text"] for s in records[1]["streams"])


# Query a persisted report in another process, without executing tests again.
def test_query(tmp_path):
    import json

    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    raise TypeError('bad')\n"
    )
    _, records = run_suite(tmp_path)
    report = tmp_path / "report.jsonl"
    report.write_text("".join(json.dumps(r) + "\n" for r in records))
    from pytest_context.query import events, select

    matches = list(
        select(
            events(report),
            "failures",
            exception="TypeError",
            path="test_fields.py",
            phase="call",
            fields={"traceback"},
            limit=1,
        )
    )
    assert len(matches) == 1
    assert "streams" not in matches[0]
    assert next(iter(select(events(report), "groups")))["groups"]
    assert not list(select(events(report), "failures", exception="ValueError"))


# Count serialized bytes exactly, while preserving all failure identities.
def test_event_budget(tmp_path):
    from pytest_context.processors.budget import event_bytes

    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    print('x' * 5000)\n    raise ValueError('é' * 5000)\n"
    )
    code, records = run_suite(tmp_path, "--context-max-event-bytes", "800")
    assert code == 1
    failure = records[1]
    assert event_bytes(failure) <= 800
    assert failure["nodeid"].endswith("::test_bad")
    assert failure["error"]["frames"][-1]["line"] == 3
    assert failure["truncation"]["removed"]


# Redaction happens before report output and covers native capture plus exception text.
def test_redaction(tmp_path):
    import json

    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    print('Bearer abc123')\n    raise ValueError('private-42')\n"
    )
    code, records = run_suite(
        tmp_path, "--context-redact", "--context-redact-pattern", "private-[0-9]+"
    )
    assert code == 1
    serialized = json.dumps(records[1])
    assert "abc123" not in serialized
    assert "private-42" not in serialized
    assert "[redacted]" in serialized


# Preserve the existing stdin workflow and drain limited streaming queries.
def test_query_stdin(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    (tmp_path / "test_fields.py").write_text(
        "def test_bad():\n    raise TypeError('bad')\n"
    )
    _, records = run_suite(tmp_path)
    command = [
        sys.executable,
        "-c",
        "from pytest_context.cli import main; raise SystemExit(main())",
        "failures",
        "--limit",
        "1",
    ]
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    result = subprocess.run(
        command,
        input="".join(json.dumps(r) + "\n" for r in records),
        capture_output=True,
        check=False,
        text=True,
        env=env,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["error"]["type"] == "TypeError"
