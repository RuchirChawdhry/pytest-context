"""Compare native serial and xdist runs, plus reporter overhead, with phase timings."""

import argparse
import json
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from overhead import suite

ROOT = Path(__file__).resolve().parents[1]


# Treat wall time as authoritative and preserve native pytest phase timings verbatim.
def measure(cwd, target, workers, scheduler, reporter, env, log, expected, count=None):
    flags = ["-n", str(workers)]
    if workers:
        flags += ["--dist", scheduler]
    report = log.with_suffix(".jsonl")
    report.unlink(missing_ok=True)
    if reporter:
        flags += ["-p", "pytest_context.plugin", "--context-output", f"jsonl={report}"]
    elif cwd == ROOT:
        flags += ["-p", "no:context"]
    start = time.perf_counter()
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--color=no",
            "--tb=short",
            "--durations=20",
            "--durations-min=0",
            *flags,
            str(target),
        ],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=300,
        check=False,
    )
    elapsed = time.perf_counter() - start
    output = run.stdout + "\n" + run.stderr
    log.write_text(output, encoding="utf-8")
    if run.returncode != expected:
        raise RuntimeError(f"{log}: exit {run.returncode}\n{output[-6000:]}")
    outcomes = {
        label: sum(map(int, re.findall(rf"\b(\d+) {label}\b", line)))
        for line in [run.stdout.splitlines()[-1]]
        for label in ("passed", "failed", "skipped", "xfailed", "xpassed")
    }
    if count is not None and (
        outcomes["passed"] != count - expected or outcomes["failed"] != expected
    ):
        raise RuntimeError(f"Unexpected workload outcomes: {outcomes}")
    if reporter:
        events = [
            json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()
        ]
        if (
            events[0]["event"] != "run_start"
            or events[-1]["event"] != "run_end"
            or events[-1]["passed"] != count - expected
            or events[-1]["failed"] != expected
            or sum(e["event"] == "failure" for e in events) != expected
            or [e["seq"] for e in events] != list(range(1, len(events) + 1))
        ):
            raise RuntimeError(f"Incorrect context stream: {report}")
    durations = [
        line.strip()
        for line in run.stdout.splitlines()
        if re.match(r"^\s*\d+\.\d+s\s+(setup|call|teardown)\s+", line)
    ]
    return {
        "workers": workers,
        "scheduler": scheduler,
        "reporter": reporter,
        "wall_seconds": elapsed,
        "outcomes": outcomes,
        "durations": durations,
        "log": log.name,
    }


# Compare identical workload outcomes and interleave execution order across repeats.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--workers", nargs="+", type=int, default=[0, 2, 4])
    parser.add_argument(
        "--out", type=Path, default=ROOT / "benchmarks/results/agentic/parallel"
    )
    args = parser.parse_args()
    if args.repeats < 2 or 0 not in args.workers or any(n < 0 for n in args.workers):
        parser.error(
            "use at least two repeats, include serial 0, and nonnegative workers"
        )
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    import pytest
    import xdist

    env = os.environ.copy()
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    clean = dict(env, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    # Explicit xdist loading is needed when disabling third-party autoload.
    clean["PYTEST_PLUGINS"] = "xdist.plugin"
    configs = [(0, "serial")] + [
        (n, dist)
        for n in sorted(set(args.workers) - {0})
        for dist in ("load", "worksteal")
    ]
    rng = random.Random(42)
    rows = []
    with tempfile.TemporaryDirectory(prefix="pytest-context-parallel-") as tmp:
        tmp = Path(tmp)
        # A controlled workload with one real failure; do not use -x here.
        suite(tmp, 100, 1)
        cases = [("suite", ROOT, ROOT / "tests", False, env, 0, None)]
        cases += [
            ("synthetic", tmp, tmp / "test_workload.py", active, clean, 1, 100)
            for active in (False, True)
        ]
        for name, cwd, target, active, run_env, expected, count in cases:
            for repeat in range(args.repeats):
                order = configs.copy()
                rng.shuffle(order)
                for n, dist in order:
                    log = out / f"{name}-{active}-{n}-{dist}-{repeat}.log"
                    row = measure(
                        cwd, target, n, dist, active, run_env, log, expected, count
                    )
                    row.update(workload=name, repeat=repeat)
                    rows.append(row)
                    print(
                        f"{name} context={active} {n}/{dist}: {row['wall_seconds']:.3f}s",
                        flush=True,
                    )
    lines = [
        "# Serial vs xdist: pytest-context",
        "",
        (
            f"Python {platform.python_version()}, pytest {pytest.__version__}, "
            f"xdist {xdist.__version__}; {args.repeats} repeats, randomized order."
        ),
        "",
        "| Workload | Context | Workers | Scheduler | Median wall s | Speedup | Context overhead |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: |",
    ]
    for name, _, _, active, _, _, _ in cases:
        group = [r for r in rows if r["workload"] == name and r["reporter"] == active]
        if any(r["outcomes"] != group[0]["outcomes"] for r in group):
            raise RuntimeError(f"Outcome mismatch across {name} configurations")
        baseline = statistics.median(
            r["wall_seconds"] for r in group if not r["workers"]
        )
        for n, dist in configs:
            selected = [r for r in group if (r["workers"], r["scheduler"]) == (n, dist)]
            median = statistics.median(r["wall_seconds"] for r in selected)
            overhead = "—"
            if active:
                native = statistics.median(
                    r["wall_seconds"]
                    for r in rows
                    if r["workload"] == name
                    and not r["reporter"]
                    and (r["workers"], r["scheduler"]) == (n, dist)
                )
                overhead = f"{100 * (median / native - 1):+.1f}%"
            lines.append(
                f"| {name} | {active} | {n} | {dist} | {median:.3f} | "
                f"{baseline / median:.2f}x | {overhead} |"
            )
    lines += ["", "## Slowest phases in the serial plugin development suite", ""]
    for row in rows:
        if row["workload"] == "suite" and row["workers"] == 0 and row["repeat"] == 0:
            lines += ["    " + line for line in row["durations"]]
    lines += [
        "",
        (
            "Raw logs contain all native --durations=20 reports. Wall time includes worker "
            "startup, collection and IPC. The synthetic workload uses explicit file reporting "
            "to keep the native terminal duration report available; it is not the stdout default. "
            "Serial remains available as an explicit control. Development defaults to two workers."
        ),
        "",
    ]
    (out / "parallel.json").write_text(
        json.dumps(
            {
                "python": sys.version,
                "pytest": pytest.__version__,
                "xdist": xdist.__version__,
                "platform": platform.platform(),
                "cpu_count": os.cpu_count(),
                "samples": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    markdown = "\n".join(lines)
    (out / "parallel.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    # Existing CI publishes the agentic summary; append this separate experiment.
    summary = out.parent / "metrics.md"
    if os.environ.get("CI") and summary.exists():
        with summary.open("a", encoding="utf-8") as stream:
            stream.write("\n" + markdown)


if __name__ == "__main__":
    main()
