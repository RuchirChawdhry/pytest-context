"""Verify native subtests remain separate without double-counting parent tests."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# Run real pytest and unittest subtests through the same reporting hooks.
@pytest.mark.parametrize("parallel", [False, True])
def test_native_subtests(tmp_path, parallel):
    if parallel:
        pytest.importorskip("xdist")
    (tmp_path / "test_sample.py").write_text(
        "import unittest\n"
        "def test_native(subtests):\n"
        "    for n in range(3):\n"
        "        with subtests.test('number', n=n):\n"
        "            assert n == 0\n"
        "class TestLegacy(unittest.TestCase):\n"
        "    def test_unittest(self):\n"
        "        for n in range(2):\n"
        "            with self.subTest(n=n):\n"
        "                self.assertEqual(n, 0)\n",
        encoding="utf-8",
    )
    report = tmp_path / "events.jsonl"
    env = dict(
        os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT / "src")
    )
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(name, None)
    flags = ["-p", "xdist.plugin", "-n", "2"] if parallel else []
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "pytest_context.plugin",
            *flags,
            "--context-output",
            f"jsonl={report}",
            "-q",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )
    assert run.returncode == 1, run.stdout + run.stderr
    records = [
        json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
    ]
    failures = [record for record in records if record["event"] == "failure"]
    assert len(failures) == 3, records
    assert all("subtest" in record for record in failures)
    assert (
        len({(record["nodeid"], record["subtest"]["id"]) for record in failures}) == 3
    )
    assert records[-1]["failed"] == 2
    assert records[-1]["subtests"] == {"passed": 2, "failed": 3, "skipped": 0}
