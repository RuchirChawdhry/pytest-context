"""Repeatable Linux overhead benchmark against unmodified native pytest."""

import argparse
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MODES = {
    "native": [],
    "loaded_disabled": ["-p", "pytest_context.plugin"],
    "minimal": ["-p", "pytest_context.plugin", "--context-verbosity", "minimal"],
    "standard": ["-p", "pytest_context.plugin"],
    "full": ["-p", "pytest_context.plugin", "--context-verbosity", "full"],
    "arguments": ["-p", "pytest_context.plugin", "--context-args"],
}
SCENARIOS = {"passing": 0.0, "mixed": 0.1, "failure_heavy": 1.0}
WORKER = r"""
import json, resource, sys, time
from pathlib import Path
path = Path(sys.argv[1])
start = time.perf_counter_ns()
import pytest
code = int(pytest.main(sys.argv[2:]))
duration = time.perf_counter_ns() - start
path.write_text(json.dumps({"exit_code": code, "pytest_ms": duration / 1e6,
    "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "pytest": pytest.__version__}), encoding="utf-8")
raise SystemExit(code)
"""


# Generate identical real function calls and deterministic failure counts per mode.
def suite(path, count, failures):
    path.mkdir(parents=True, exist_ok=True)
    (path / "app.py").write_text(
        "def step(value):\n    return (value * 3 + 1) % 1009\n"
        "def compute(value):\n"
        "    for _ in range(25):\n        value = step(value)\n"
        "    return value\n",
        encoding="utf-8",
    )
    (path / "test_workload.py").write_text(
        "import pytest\nfrom app import compute\n"
        f"@pytest.mark.parametrize('n', range({count}))\n"
        "def test_workload(n):\n"
        "    expected = n\n"
        "    for _ in range(25):\n        expected = (expected * 3 + 1) % 1009\n"
        f"    assert compute(n) == expected + int(n < {failures})\n",
        encoding="utf-8",
    )


# Isolate each measurement in a fresh process; keep terminal settings identical.
def measure(path, mode, count, failures, env):
    result = path / "measurement.json"
    report = path / "report.jsonl"
    result.unlink(missing_ok=True)
    report.unlink(missing_ok=True)
    flags = list(MODES[mode])
    active = mode not in ("native", "loaded_disabled")
    if active:
        flags += ["--context-output", f"jsonl={report}"]
    command = [
        sys.executable,
        "-c",
        WORKER,
        str(result),
        "-q",
        "--tb=short",
        "--color=no",
        "-p",
        "no:cacheprovider",
        *flags,
        "test_workload.py",
    ]
    start = time.perf_counter_ns()
    proc = subprocess.run(
        command, cwd=path, env=env, capture_output=True, check=False, timeout=180
    )
    elapsed = (time.perf_counter_ns() - start) / 1e6
    expected = int(failures > 0)
    if proc.returncode != expected or not result.exists():
        raise RuntimeError(
            f"{mode} exit {proc.returncode}: {(proc.stdout + proc.stderr).decode(errors='replace')[-4000:]}"
        )
    row = json.loads(result.read_text(encoding="utf-8"))
    row.update(
        wall_ms=elapsed,
        stdout_bytes=len(proc.stdout),
        stderr_bytes=len(proc.stderr),
        report_bytes=report.stat().st_size if active else 0,
    )
    if active:
        events = [
            json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
        ]
        summary = events[-1]
        if (
            summary["event"] != "run_end"
            or summary["failed"] != failures
            or summary["passed"] != count - failures
            or sum(e["event"] == "failure" for e in events) != failures
        ):
            raise RuntimeError(f"incorrect report counts for {mode}")
    return row


# Report medians and paired overhead, not a single noisy timing.
def summarize(rows):
    summary = []
    for scenario in SCENARIOS:
        native = {
            r["repeat"]: r
            for r in rows
            if r["scenario"] == scenario and r["mode"] == "native"
        }
        for mode in MODES:
            group = [r for r in rows if r["scenario"] == scenario and r["mode"] == mode]
            if not group:
                continue
            summary.append(
                {
                    "scenario": scenario,
                    "mode": mode,
                    "wall_ms": round(statistics.median(r["wall_ms"] for r in group), 2),
                    "wall_overhead_ms": round(
                        statistics.median(
                            r["wall_ms"] - native[r["repeat"]]["wall_ms"] for r in group
                        ),
                        2,
                    ),
                    "wall_overhead_pct": round(
                        statistics.median(
                            100 * (r["wall_ms"] / native[r["repeat"]]["wall_ms"] - 1)
                            for r in group
                        ),
                        2,
                    ),
                    "pytest_ms": round(
                        statistics.median(r["pytest_ms"] for r in group), 2
                    ),
                    "peak_rss_kib": round(
                        statistics.median(r["peak_rss_kib"] for r in group)
                    ),
                    "rss_overhead_kib": round(
                        statistics.median(
                            r["peak_rss_kib"] - native[r["repeat"]]["peak_rss_kib"]
                            for r in group
                        )
                    ),
                    "report_bytes": round(
                        statistics.median(r["report_bytes"] for r in group)
                    ),
                }
            )
    return summary


# Warm up each mode, then interleave seeded randomized mode order per round.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tests", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("benchmarks/results/overhead"))
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("peak RSS measurement is supported on Linux")
    if args.tests < 10 or args.repeats < 2:
        parser.error("use at least 10 tests and two measured repeats")
    import pytest

    import pytest_context

    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"):
        env.pop(name, None)
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8")
    rng = random.Random(42)
    rows = []
    with tempfile.TemporaryDirectory(prefix="pytest-context-bench-") as folder:
        for scenario, fraction in SCENARIOS.items():
            failures = int(args.tests * fraction)
            path = Path(folder) / scenario
            suite(path, args.tests, failures)
            for mode in MODES:
                measure(path, mode, args.tests, failures, env)
            for repeat in range(args.repeats):
                modes = list(MODES)
                rng.shuffle(modes)
                for mode in modes:
                    row = measure(path, mode, args.tests, failures, env)
                    rows.append(
                        dict(
                            row,
                            scenario=scenario,
                            mode=mode,
                            repeat=repeat,
                            tests=args.tests,
                            failures=failures,
                        )
                    )
    data = {
        "python": sys.version,
        "pytest": pytest.__version__,
        "plugin": pytest_context.__version__,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "tests_per_run": args.tests,
        "repeats": args.repeats,
        "seed": 42,
        "samples": rows,
        "summary": summarize(rows),
    }
    (args.out / "overhead.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        f"# pytest-context overhead — pytest {pytest.__version__}",
        "",
        f"{args.tests} tests/run; {args.repeats} measured repeats; one warmup per mode/scenario.",
        "",
        "| Scenario | Mode | Median wall ms | Paired overhead ms | Paired overhead % | Peak RSS KiB | RSS delta KiB | Report bytes |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in data["summary"]:
        lines.append(
            "| {scenario} | {mode} | {wall_ms:.2f} | {wall_overhead_ms:+.2f} | {wall_overhead_pct:+.2f}% | {peak_rss_kib} | {rss_overhead_kib:+d} | {report_bytes} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "Wall time includes subprocess startup; peak RSS includes the full benchmark subprocess. Negative differences can reflect runner noise. Native pytest uses the same workload, terminal and capture settings. This is a synthetic serial benchmark, not a production SLA.",
            "",
        ]
    )
    markdown = "\n".join(lines)
    (args.out / "overhead.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
