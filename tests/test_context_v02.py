"""One focused integration scenario for the v0.2 diagnostic capabilities."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# Drive the installed-style pytest plugin through its native CLI and hooks.
def run_suite(path, *flags, fixed=False):
    env = dict(
        os.environ,
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONPATH=str(ROOT / "src"),
        FIXED="1" if fixed else "0",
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
            "-p",
            "no:cacheprovider",
            "--context-output",
            "jsonl=stdout",
            *flags,
        ],
        cwd=path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=45,
    )
    assert result.returncode in (0, 1), result.stdout + result.stderr
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


# Observe returned calls, arguments, hidden frames, shared origins and partial-run history.
def test_context_capabilities(tmp_path):
    (tmp_path / "app.py").write_text(
        "import os\n"
        "def compute(n, password):\n    print('compute', n)\n    return n * 2\n"
        "def explode(n):\n    if os.environ['FIXED'] == '0':\n        raise ValueError('boom')\n"
        "def hidden(n):\n    __tracebackhide__ = True\n    return explode(n)\n",
        encoding="utf-8",
    )
    (tmp_path / "test_sample.py").write_text(
        "from app import compute, explode, hidden\n"
        "def test_returned():\n    assert compute(2, 'private') == 7\n"
        "def test_shared_a():\n    hidden(1)\n"
        "def test_shared_b():\n    explode(2)\n",
        encoding="utf-8",
    )
    history = tmp_path / ".pytest-context" / "history.json"
    code, events = run_suite(
        tmp_path, "--context-args", "--context-history", str(history)
    )
    assert code == 1
    failures = {
        e["nodeid"].split("::")[-1]: e for e in events if e["event"] == "failure"
    }
    assert len(failures) == 3
    error = failures["test_returned"]["error"]
    assert any(c["function"] == "compute" for c in error["related_calls"]), error
    call = next(c for c in error["related_calls"] if c["function"] == "compute")
    assert "def compute(" in call["source"]
    assert call["arguments_at_entry"]["n"]["value"] == 2
    assert call["arguments_at_entry"]["password"]["repr"] == "[redacted]"
    a, b = failures["test_shared_a"], failures["test_shared_b"]
    assert a["source_fingerprint"] == b["source_fingerprint"]
    assert a["fingerprint"] != b["fingerprint"]
    assert "hidden" not in [f["function"] for f in a["error"]["frames"]]
    assert a["error"]["frames"][-1]["arguments_at_failure"]["n"]["value"] == 1
    assert len(events[-1]["delta"]["new"]) == 3
    code, events = run_suite(
        tmp_path, "--context-history", str(history), "-k", "test_shared_a", fixed=True
    )
    assert code == 0
    assert len(events[-1]["delta"]["resolved"]) == 1
    assert len(events[-1]["delta"]["not_run"]) == 2
    code, events = run_suite(
        tmp_path, "--context-verbosity", "minimal", "-k", "test_returned"
    )
    assert code == 1
    failure = events[1]
    assert "streams" not in failure
    assert len(failure["error"]["frames"]) == 1
    assert "source" not in failure["error"]["frames"][0]
    assert not failure["error"]["related_calls"]


# Interpreter pseudo-files and repeated nested calls must not evict real direct calls.
def test_returned_call_retention(tmp_path):
    app = "def target(n):\n    return n + 1\n"
    for n in range(24):
        app += f"def helper_{n}():\n    return {n}\n"
    app += "def noisy():\n" + "".join(f"    helper_{n}()\n" for n in range(24))
    (tmp_path / "app.py").write_text(app, encoding="utf-8")
    (tmp_path / "test_sample.py").write_text(
        "from app import target, noisy\n"
        "from pathlib import Path\n"
        "def test_result():\n"
        "    actual = target(4)\n"
        "    noisy()\n"
        "    for _ in range(30):\n"
        "        Path('.').resolve()\n"
        "    assert actual == 6\n",
        encoding="utf-8",
    )
    code, events = run_suite(tmp_path, "--context-args")
    assert code == 1
    calls = events[1]["error"]["related_calls"]
    assert all(not c["file"].startswith("<") for c in calls)
    target = next(c for c in calls if c["function"] == "target")
    assert target["direct_test_call"] is True
    assert target["arguments_at_entry"]["n"]["value"] == 4
