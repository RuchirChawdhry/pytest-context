"""Measure reporter-side agentic metrics using real, incrementally read stdout."""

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
import threading
import time
from pathlib import Path

from overhead import MODES as BASE_MODES
from overhead import SCENARIOS, WORKER, suite

from pytest_context.processors.compact import restore_sources

MODES = {
    **BASE_MODES,
    "compact": ["-p", "pytest_context.plugin", "--context-compact"],
    "fixer": [
        "-p",
        "pytest_context.plugin",
        "--context-compact",
        "--context-args",
        "--context-returns",
        "--context-dependencies",
    ],
}
NATIVE = {"native", "loaded_disabled"}
CRITERIA = (
    "test_identity",
    "exception",
    "failure_location",
    "assertion_operands",
    "test_source",
    "production_location",
    "production_source",
    "entry_argument",
    "return_value",
    "production_attribution",
    "rerun",
)


# Compute ground truth independently from the implementation under observation.
def expected(n):
    value = n
    for _ in range(25):
        value = (value * 3 + 1) % 1009
    return value


# Score exact expected evidence, not merely the presence of field names.
def rubric(event):
    event = restore_sources(event)
    error = event.get("error", {})
    node = event.get("nodeid", "")
    match = re.fullmatch(r"test_workload\.py::test_workload\[(\d+)\]", node)
    n = int(match.group(1)) if match else None
    actual = expected(n) if n is not None else None
    frames = error.get("frames", [])
    calls = error.get("related_calls", [])
    test = next((f for f in frames if f.get("file") == "test_workload.py"), {})
    production = next(
        (
            c
            for c in calls
            if c.get("file") == "app.py" and c.get("function") == "compute"
        ),
        {},
    )
    candidates = error.get("attribution", {}).get("candidates", [])
    operands = error.get("assertion", {}).get("comparisons", [])
    return {
        "test_identity": match is not None and event.get("phase") == "call",
        "exception": error.get("type") == "AssertionError"
        and actual is not None
        and str(actual) in error.get("message", ""),
        "failure_location": test.get("line") == 8
        and test.get("function") == "test_workload",
        "assertion_operands": actual is not None
        and any(
            c.get("operator") == "=="
            and c.get("left", {}).get("value") == actual
            and c.get("right", {}).get("value") == actual + 1
            for c in operands
        ),
        "test_source": "assert compute(n) == expected" in test.get("source", ""),
        "production_location": production.get("line") == 3,
        "production_source": "def compute(value):" in production.get("source", "")
        and "return value" in production.get("source", ""),
        "entry_argument": n is not None
        and production.get("arguments_at_entry", {}).get("value", {}).get("value") == n,
        "return_value": actual is not None
        and production.get("return_status") == "returned"
        and production.get("returned", {}).get("value") == actual,
        "production_attribution": any(
            c.get("file") == "app.py" and c.get("function") == "compute"
            for c in candidates
        ),
        "rerun": bool(match) and event.get("rerun", {}).get("argv", [])[-1:] == [node],
    }


# Define actionable evidence before collecting timing observations.
def actionable(checks):
    return all(
        checks[key] for key in ("test_identity", "exception", "failure_location")
    )


# Keep the reader lightweight; parse and tokenize only after the child has exited.
def collect(command, cwd, env, timeout=180):
    lines = []
    start = time.perf_counter_ns()
    with tempfile.TemporaryFile() as stderr:
        with subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=stderr,
        ) as child:

            def reader():
                # Timestamp completed physical lines at the consumer boundary.
                for line in child.stdout:
                    lines.append((time.perf_counter_ns() - start, line))

            thread = threading.Thread(target=reader, daemon=True)
            thread.start()
            try:
                code = child.wait(timeout=timeout)
                elapsed = time.perf_counter_ns() - start
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                thread.join(timeout=5)
                raise
            thread.join(timeout=5)
            if thread.is_alive():
                raise RuntimeError("stdout reader did not reach EOF")
        stderr.seek(0)
        return code, elapsed, lines, stderr.read()


# Measure exact tokens of the actual delivered records with an explicit encoding.
def token_count(raw, encoding):
    if encoding is None:
        return None
    return len(encoding.encode(raw.decode("utf-8"), disallowed_special=()))


# Evaluate native traceback arrival separately from the JSONL actionability rubric.
def native_traceback_ns(lines):
    located = False
    for elapsed, raw in lines:
        line = raw.decode("utf-8", errors="replace").strip()
        if re.match(r"test_workload\.py:8: in test_workload\b", line):
            located = True
        if located and re.match(r"E\s+(?:assert\b|AssertionError\b)", line):
            return elapsed
    return None


# Validate every output record and retain per-failure evidence and timestamps.
def analyze(lines, failures, count, encoding):
    observed = []
    for elapsed, raw in lines:
        if not raw.endswith(b"\n"):
            raise ValueError("incomplete JSONL line")
        event = json.loads(raw)
        observed.append((elapsed, raw, event))
    events = [event for _, _, event in observed]
    if (
        not events
        or events[0].get("event") != "run_start"
        or events[-1].get("event") != "run_end"
        or len({event.get("run_id") for event in events}) != 1
        or [event.get("seq") for event in events] != list(range(1, len(events) + 1))
        or events[-1].get("failed") != failures
        or events[-1].get("passed") != count - failures
    ):
        raise ValueError("invalid stream identity, sequence or summary")
    rows = []
    first = None
    for elapsed, raw, event in observed:
        if event.get("event") != "failure":
            continue
        checks = rubric(event)
        if first is None and actionable(checks):
            first = elapsed
        rows.append(
            {
                "nodeid": event["nodeid"],
                "observed_ns": elapsed,
                "bytes": len(raw),
                "tokens": token_count(raw, encoding),
                "evidence": checks,
            }
        )
    expected_nodes = {f"test_workload.py::test_workload[{n}]" for n in range(failures)}
    if len(rows) != failures or {row["nodeid"] for row in rows} != expected_nodes:
        raise ValueError("missing or duplicate failure records")
    return {
        "time_to_first_actionable_ms": first / 1e6 if first is not None else None,
        "failure_records": rows,
        "completeness": (
            sum(sum(row["evidence"].values()) for row in rows)
            / (len(rows) * len(CRITERIA))
            if rows
            else None
        ),
        "bytes_per_failure": statistics.mean(row["bytes"] for row in rows)
        if rows
        else None,
        "tokens_per_failure": (
            statistics.mean(row["tokens"] for row in rows)
            if rows and encoding
            else None
        ),
    }


# Run the same generated workload and resource worker for every reporter mode.
def measure(
    path,
    mode,
    count,
    failures,
    env,
    encoding,
    capture=None,
    workers=0,
    scheduler="load",
):
    result = path / "measurement.json"
    result.unlink(missing_ok=True)
    flags = list(MODES[mode])
    stats = path / "worker-stats.json"
    stats.unlink(missing_ok=True)
    if workers:
        flags += ["-p", "xdist.plugin", "-n", str(workers), "--dist", scheduler]
        if mode not in NATIVE:
            flags += ["--context-worker-stats", str(stats)]
    if mode not in NATIVE:
        flags += ["--context"]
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
    code, elapsed, lines, stderr = collect(command, path, env)
    if code != int(failures > 0) or not result.exists():
        raise RuntimeError(f"{mode}: unexpected exit {code}; {stderr[-2000:]!r}")
    raw = b"".join(line for _, line in lines)
    if capture is not None:
        capture.mkdir(parents=True, exist_ok=True)
        (capture / "stdout").write_bytes(raw)
        (capture / "stderr").write_bytes(stderr)
    row = json.loads(result.read_text(encoding="utf-8"))
    row.update(
        wall_ms=elapsed / 1e6,
        stdout_bytes=len(raw),
        stderr_bytes=len(stderr),
        output_tokens=token_count(raw, encoding),
        successful_output_bytes=len(raw) if failures == 0 else None,
    )
    if mode in NATIVE:
        # Native output has no independently identified JSONL failure records.
        timing = native_traceback_ns(lines)
        row["native_traceback_ms"] = timing / 1e6 if timing is not None else None
    else:
        if stderr:
            raise ValueError(f"unexpected stderr in {mode}: {stderr[-2000:]!r}")
        row.update(analyze(lines, failures, count, encoding))
        first = row["time_to_first_actionable_ms"]
        row["first_actionable_before_exit_ms"] = (
            elapsed / 1e6 - first if first is not None else None
        )
    if stats.exists():
        row["worker_stats"] = json.loads(stats.read_text(encoding="utf-8"))
    return row


# Use paired native runs for overhead and keep unavailable metrics explicitly null.
def summarize(samples):
    result = []
    for scenario in SCENARIOS:
        native = {
            row["repeat"]: row
            for row in samples
            if row["scenario"] == scenario and row["mode"] == "native"
        }
        for mode in MODES:
            rows = [
                r for r in samples if r["scenario"] == scenario and r["mode"] == mode
            ]
            if not rows:
                continue
            summary = {"scenario": scenario, "mode": mode, "samples": len(rows)}
            for field in (
                "wall_ms",
                "peak_rss_kib",
                "time_to_first_actionable_ms",
                "native_traceback_ms",
                "first_actionable_before_exit_ms",
                "tokens_per_failure",
                "bytes_per_failure",
                "completeness",
                "successful_output_bytes",
                "output_tokens",
            ):
                values = [r[field] for r in rows if r.get(field) is not None]
                summary[field] = statistics.median(values) if values else None
                if field == "time_to_first_actionable_ms":
                    summary["actionable_samples"] = len(values)
            if native:
                summary["runtime_overhead_pct"] = statistics.median(
                    100 * (r["wall_ms"] / native[r["repeat"]]["wall_ms"] - 1)
                    for r in rows
                )
                summary["peak_memory_overhead_kib"] = statistics.median(
                    r["peak_rss_kib"] - native[r["repeat"]]["peak_rss_kib"]
                    for r in rows
                )
            else:
                summary["runtime_overhead_pct"] = summary[
                    "peak_memory_overhead_kib"
                ] = None
            result.append(summary)
    return result


# Render unavailable or inapplicable measurements as n/a, never as zero.
def markdown(data):
    columns = (
        ("time_to_first_actionable_ms", "First actionable ms"),
        ("native_traceback_ms", "Native traceback ms"),
        ("tokens_per_failure", "Tokens/failure"),
        ("bytes_per_failure", "Bytes/failure"),
        ("completeness", "Evidence (0–1)"),
        ("runtime_overhead_pct", "Wall delta %"),
        ("peak_memory_overhead_kib", "RSS delta KiB"),
        ("successful_output_bytes", "Success stdout B"),
    )
    lines = [
        "# Agentic reporter metrics",
        "",
        f"Tokenizer: {data['tokenizer'] or 'not requested'}; measured rounds: {data['repeats']}; warmups per mode: {data.get('warmups', 1)}.",
        f"Workers: {data.get('workers', 0)}; scheduler: {data.get('scheduler', 'serial')}; RSS scope: {data.get('rss_scope', 'pytest process')}.",
        "First actionable = complete JSONL failure with correct test identity, exception and location, observed at consumer stdout.",
        "Native traceback arrival uses a different criterion and is shown separately.",
        "Tool calls and repair rate require external repair trials; see repair_trials.py.",
        "",
        "| Scenario | Mode | " + " | ".join(label for _, label in columns) + " |",
        "| --- | --- | " + " | ".join("---:" for _ in columns) + " |",
    ]
    for row in data["summary"]:
        cells = [
            "n/a" if row.get(key) is None else f"{row[key]:.2f}" for key, _ in columns
        ]
        lines.append("| " + " | ".join([row["scenario"], row["mode"], *cells]) + " |")
    return "\n".join(lines) + "\n"


# Run reproducible warmups and paired randomized rounds; preserve raw observations.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tests", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument(
        "--warmups",
        type=int,
        default=1,
        help="Unmeasured runs per scenario and mode; use zero for correctness smoke tests",
    )
    parser.add_argument(
        "--workers", type=int, default=0, help="Use N local xdist workers; 0 is serial"
    )
    parser.add_argument("--dist", choices=("load", "worksteal"), default="load")
    parser.add_argument("--mode", action="append", choices=MODES)
    parser.add_argument("--scenario", action="append", choices=SCENARIOS)
    parser.add_argument("--encoding")
    parser.add_argument("--capture-raw", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("benchmarks/results/agentic"))
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("peak RSS measurement requires Linux")
    if args.tests < 10 or args.repeats < 1 or args.warmups < 0 or args.workers < 0:
        parser.error(
            "use at least ten tests, one measured round and nonnegative warmups"
        )
    encoding = None
    if args.encoding:
        import tiktoken

        encoding = tiktoken.get_encoding(args.encoding)
    env = os.environ.copy()
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"):
        env.pop(key, None)
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8")
    modes = list(dict.fromkeys(["native", *(args.mode or MODES)]))
    rng = random.Random(42)
    samples = []
    with tempfile.TemporaryDirectory(prefix="context-metrics-") as folder:
        for scenario in dict.fromkeys(args.scenario or SCENARIOS):
            failures = int(args.tests * SCENARIOS[scenario])
            path = Path(folder) / scenario
            suite(path, args.tests, failures)
            for _ in range(args.warmups):
                for mode in modes:
                    measure(
                        path,
                        mode,
                        args.tests,
                        failures,
                        env,
                        encoding,
                        workers=args.workers,
                        scheduler=args.dist,
                    )
            for repeat in range(args.repeats):
                order = list(modes)
                rng.shuffle(order)
                for mode in order:
                    capture = (
                        args.out / "raw" / scenario / mode / str(repeat)
                        if args.capture_raw
                        else None
                    )
                    row = measure(
                        path,
                        mode,
                        args.tests,
                        failures,
                        env,
                        encoding,
                        capture,
                        workers=args.workers,
                        scheduler=args.dist,
                    )
                    samples.append(
                        dict(row, scenario=scenario, mode=mode, repeat=repeat)
                    )
    import pytest

    import pytest_context

    data = {
        "python": sys.version,
        "pytest": pytest.__version__,
        "plugin": pytest_context.__version__,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "tests": args.tests,
        "repeats": args.repeats,
        "warmups": args.warmups,
        "workers": args.workers,
        "scheduler": args.dist if args.workers else "serial",
        "rss_scope": "controller process only" if args.workers else "pytest process",
        "seed": 42,
        "tokenizer": args.encoding,
        "criteria": list(CRITERIA),
        "samples": samples,
        "summary": summarize(samples),
        "agent_metrics": {
            "status": "requires_external_trials",
            "tool_calls": None,
            "first_attempt_repair_rate": None,
        },
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "metrics.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    report = markdown(data)
    (args.out / "metrics.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
