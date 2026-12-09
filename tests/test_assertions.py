"""Focused end-to-end checks of real operands and unsupported assertion fallback."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# Exercise rewritten comparisons, custom values, and plain assertions in one run.
def test_assertion_diagnostics(tmp_path):
    suite = tmp_path / "test_assertions_sample.py"
    suite.write_text(
        "def test_scalar():\n    actual = 5\n    assert actual == 6\n"
        "def test_mapping():\n    assert {'enabled': False} == {'enabled': True}\n"
        "def test_sequence():\n    assert [1, 2] == [1, 3]\n"
        "def test_message():\n    assert 4 == 5, 'message'\n"
        "def test_plain():\n    raise AssertionError('explicit failure')\n"
        "def test_custom():\n"
        "    class Item:\n"
        "        def __repr__(self):\n            return 'custom'\n"
        "    assert Item() == Item()\n"
        "def test_caught():\n"
        "    try:\n        assert 1 == 2\n    except AssertionError:\n        pass\n"
        "    raise AssertionError('later failure')\n"
        "def test_once():\n"
        "    calls = []\n"
        "    def value():\n        calls.append(1)\n        assert len(calls) == 1\n        return 5\n"
        "    assert value() == 6\n",
        encoding="utf-8",
    )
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
            "-p",
            "no:cacheprovider",
            "--context-output",
            "jsonl=stdout",
            str(suite),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1, result.stderr
    events = [json.loads(line) for line in result.stdout.splitlines()]
    assertions = {
        e["nodeid"].rsplit("::", 1)[1]: e["error"]["assertion"]
        for e in events
        if e["event"] == "failure"
    }
    assert "comparisons" in assertions["test_message"], assertions
    assert assertions["test_message"]["comparisons"][0]["left"]["value"] == 4
    assert "comparisons" in assertions["test_scalar"], assertions
    scalar = assertions["test_scalar"]["comparisons"][0]
    assert scalar["operator"] == "=="
    assert scalar["left"]["value"] == 5 and scalar["right"]["value"] == 6
    mapping = assertions["test_mapping"]["comparisons"][0]["differences"][0]
    assert mapping["key"]["value"] == "enabled"
    assert mapping["left"]["value"] is False and mapping["right"]["value"] is True
    sequence = assertions["test_sequence"]["comparisons"][0]["differences"][0]
    assert sequence["index"] == 1 and sequence["right"]["value"] == 3
    for name in ("test_plain", "test_caught"):
        assert assertions[name]["kind"] == "assertion"
        assert "comparisons" not in assertions[name]
    assert (
        assertions["test_custom"]["comparisons"][0]["left"]["repr"] == "<Item: opaque>"
    )
    assert assertions["test_once"]["comparisons"][0]["left"]["value"] == 5
