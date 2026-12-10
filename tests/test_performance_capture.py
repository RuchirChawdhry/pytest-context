"""Regression checks for selective monitoring and bounded revision-aware caches."""

import json
import os
import subprocess
import sys
from pathlib import Path

from pytest_context.collectors.source import function_source

ROOT = Path(__file__).resolve().parents[1]


# Run the actual plugin and ensure repeated mutable values, recursion and unwind survive.
def test_monitoring_evidence(tmp_path):
    (tmp_path / "app.py").write_text(
        "def target(n):\n    return n + 1\n"
        "def mutable(value):\n    return len(value)\n"
        "def rec(n):\n    return rec(n - 1) + 1 if n else 0\n"
        "def explode():\n    raise ValueError('bad')\n"
        "def gen():\n    yield 1\n    yield 2\n",
        encoding="utf-8",
    )
    (tmp_path / "test_app.py").write_text(
        "import sys\nfrom app import target, mutable, rec, explode, gen\n"
        "def test_values():\n"
        "    target(1)\n    target(7)\n"
        "    value = [1]\n    mutable(value)\n    value.append(2)\n"
        "    mutable(value)\n    value.append(3)\n"
        "    rec(3)\n    list(gen())\n    assert False\n"
        "def test_unwind():\n    explode()\n"
        "def test_cleanup():\n"
        "    if hasattr(sys, 'monitoring'):\n"
        "        assert sys.monitoring.get_tool(3) is None\n"
        "        assert sys.monitoring.get_tool(4) is None\n",
        encoding="utf-8",
    )
    # Check cleanup at teardown, outside the observed call phase.
    (tmp_path / "conftest.py").write_text(
        "import sys, pytest\n"
        "@pytest.fixture(autouse=True)\ndef clean_monitor():\n"
        "    yield\n"
        "    if hasattr(sys, 'monitoring'):\n"
        "        assert sys.monitoring.get_tool(3) is None\n"
        "        assert sys.monitoring.get_tool(4) is None\n",
        encoding="utf-8",
    )
    # A test function itself runs under the monitor; remove the cleanup assertion there.
    sample = tmp_path / "test_app.py"
    sample.write_text(sample.read_text(encoding="utf-8").split("def test_cleanup")[0],
                      encoding="utf-8")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src"))
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "pytest_context.plugin", "-q",
         "--context", "--context-args", "--context-returns"],
        cwd=tmp_path, env=env, capture_output=True, text=True, check=False, timeout=60,
    )
    assert run.returncode == 1, run.stdout + run.stderr
    events = [json.loads(line) for line in run.stdout.splitlines()]
    errors = {e["nodeid"].split("::")[-1]: e["error"] for e in events if e["event"] == "failure"}
    assert set(errors) == {"test_values", "test_unwind"}
    calls = {c["function"]: c for c in errors["test_values"]["related_calls"]}
    assert calls["target"]["arguments_at_entry"]["n"]["value"] == 7
    assert calls["target"]["returned"]["value"] == 8
    assert calls["mutable"]["arguments_at_entry"]["value"]["repr"] == "[1, 2]"
    assert calls["mutable"]["returned"]["value"] == 2
    assert calls["rec"]["returned"]["value"] == 3
    assert calls["gen"]["return_status"] == "suspending_function"
    unwind = next(c for c in errors["test_unwind"]["related_calls"] if c["function"] == "explode")
    assert unwind["return_status"] == "unwound_or_unknown"
    assert "returned" not in unwind
    assert events[-1]["failed"] == 2


# A same-length edit with restored mtime must invalidate cached source and linecache.
def test_source_revision(tmp_path):
    path = tmp_path / "app.py"
    original = "def sample():\n    return 1\n"
    path.write_text(original, encoding="utf-8")
    ns = {}
    exec(compile(original, str(path), "exec"), ns)
    code = ns["sample"].__code__
    first = function_source(code, 300)
    assert "return 1" in first["source"]
    first["source"] = "changed by consumer"
    assert "return 1" in function_source(code, 300)["source"]
    stat = path.stat()
    path.write_text(original.replace("1", "2"), encoding="utf-8")
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert "return 2" in function_source(code, 300)["source"]


# Disabled entry points should not load reporter internals or optional serializers.
def test_lazy_imports():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    run = subprocess.run(
        [sys.executable, "-c",
         "import sys; import pytest_context.plugin; import pytest_context.renderers; "
         "assert 'pytest_context.hooks' not in sys.modules; "
         "assert 'pytest_context.renderers.yaml' not in sys.modules; "
         "assert 'pytest_context.renderers.toml' not in sys.modules"],
        env=env, capture_output=True, text=True, check=False, timeout=30,
    )
    assert run.returncode == 0, run.stdout + run.stderr
