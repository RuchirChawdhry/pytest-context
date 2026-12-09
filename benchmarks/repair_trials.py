"""Prepare blinded repair trials and score real external agent attempts."""

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

MODES = {
    "native": [],
    "context": ["-p", "pytest_context.plugin", "--context"],
    "compact": ["-p", "pytest_context.plugin", "--context", "--context-compact"],
    "fixer": [
        "-p",
        "pytest_context.plugin",
        "--context",
        "--context-compact",
        "--context-args",
        "--context-returns",
        "--context-mocks",
        "--context-dependencies",
    ],
    "ctrf": ["-p", "pytest_context.plugin", "--context-format", "json-ctrf"],
}
CASES = {
    "discount": {
        "files": {
            "app.py": "def total(price, quantity, discount):\n    return price * quantity - discount\n",
        },
        "public": (
            "from app import total\n"
            "def test_discount():\n    assert total(20, 3, 0.10) == 54\n"
            "def test_no_discount():\n    assert total(20, 3, 0) == 60\n"
        ),
        "hidden": (
            "from app import total\n"
            "def test_fraction():\n    assert total(100, 2, 0.25) == 150\n"
            "def test_full_discount():\n    assert total(15, 4, 1) == 0\n"
            "def test_zero_quantity():\n    assert total(10, 0, 0.5) == 0\n"
        ),
        "description": "Return the order subtotal after a fractional discount.",
        "hidden_count": 3,
    },
    "missing_record": {
        "files": {
            "app.py": (
                "from helper import normalize\n"
                "def lookup(records, name):\n    return records[normalize(name)]\n"
            ),
            "helper.py": "def normalize(name):\n    return name.strip().lower()\n",
        },
        "public": (
            "from app import lookup\n"
            "def test_missing():\n    assert lookup({'alice': 7}, 'Bob') is None\n"
            "def test_present():\n    assert lookup({'alice': 7}, ' ALICE ') == 7\n"
        ),
        "hidden": (
            "from app import lookup\n"
            "def test_empty():\n    assert lookup({}, 'none') is None\n"
            "def test_zero():\n    assert lookup({'bob': 0}, ' BOB ') == 0\n"
            "def test_false():\n    assert lookup({'bob': False}, 'bob') is False\n"
        ),
        "description": "Look up a normalized name, returning None when absent.",
        "hidden_count": 3,
    },
    "notification": {
        "files": {
            "app.py": (
                "def notify(send, recipient, message):\n"
                "    send(message, recipient=recipient.strip())\n"
            ),
        },
        "public": (
            "from unittest.mock import Mock\nfrom app import notify\n"
            "def test_normalized_recipient():\n"
            "    send = Mock()\n    notify(send, ' ALICE ', 'hello')\n"
            "    send.assert_called_once_with('hello', recipient='alice')\n"
            "def test_existing_normalized():\n"
            "    send = Mock()\n    notify(send, 'bob', 'hi')\n"
            "    send.assert_called_once_with('hi', recipient='bob')\n"
        ),
        "hidden": (
            "from unittest.mock import Mock\nfrom app import notify\n"
            "def test_mixed_case():\n"
            "    send = Mock()\n    notify(send, ' BoB ', 'world')\n"
            "    send.assert_called_once_with('world', recipient='bob')\n"
            "def test_preserve_message():\n"
            "    send = Mock()\n    notify(send, 'A', ' Keep CASE ')\n"
            "    send.assert_called_once_with(' Keep CASE ', recipient='a')\n"
        ),
        "description": "Send the unchanged message once to a stripped, lower-case recipient.",
        "hidden_count": 2,
    },
    "boundary": {
        "files": {
            "app.py": (
                "def page(items, start, size):\n"
                "    return items[start:start + size - 1]\n"
            ),
        },
        "public": (
            "from app import page\n"
            "def test_size():\n    assert page([1, 2, 3, 4], 1, 2) == [2, 3]\n"
            "def test_empty():\n    assert page([], 0, 2) == []\n"
        ),
        "hidden": (
            "from app import page\n"
            "def test_one():\n    assert page([1, 2, 3], 0, 1) == [1]\n"
            "def test_end():\n    assert page([1, 2, 3], 2, 9) == [3]\n"
            "def test_zero():\n    assert page([1, 2, 3], 0, 0) == []\n"
        ),
        "description": "Return up to size items beginning at the zero-based start.",
        "hidden_count": 3,
    },
}
TERMINAL = {"submitted", "abandoned", "timeout"}


# Hash the complete trusted case, including its held-out tests, for reproducibility.
def case_digest(case):
    return hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()


# Use native pytest with no ambient plugins or externally injected test flags.
def environment():
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8")
    return env


# Prepare identical code and visible tests, keeping the oracle outside agent workspaces.
def write_project(path, case, hidden=False):
    path.mkdir(parents=True, exist_ok=True)
    for name, source in case["files"].items():
        (path / name).write_text(source, encoding="utf-8")
    (path / "test_public.py").write_text(case["public"], encoding="utf-8")
    if hidden:
        (path / "test_held_out.py").write_text(case["hidden"], encoding="utf-8")
    (path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")


# Report exactly one public failing test and one passing control before agent work.
def public_report(workspace, mode):
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--tb=short",
        "--color=no",
        "-p",
        "no:cacheprovider",
        *MODES[mode],
        "test_public.py",
    ]
    run = subprocess.run(
        command,
        cwd=workspace,
        env=environment(),
        capture_output=True,
        check=False,
        timeout=90,
    )
    if run.returncode != 1 or run.stderr:
        raise RuntimeError(
            f"invalid trial baseline: {run.returncode} {run.stderr[-2000:]!r}"
        )
    if mode == "native":
        if b"1 failed, 1 passed" not in run.stdout:
            raise ValueError(
                "native public baseline must have exactly one failing and one passing test"
            )
    elif mode == "ctrf":
        summary = json.loads(run.stdout)["results"]["summary"]
        if (summary["failed"], summary["passed"]) != (1, 1):
            raise ValueError("CTRF baseline does not match the case")
    else:
        events = [json.loads(line) for line in run.stdout.splitlines()]
        if (
            events[-1].get("event") != "run_end"
            or (events[-1]["failed"], events[-1]["passed"]) != (1, 1)
            or sum(e.get("event") == "failure" for e in events) != 1
        ):
            raise ValueError("JSONL baseline does not match the case")
    return run.stdout


# Generate complete balanced trial plans; no agent or credentials are invoked.
def prepare(output, modes, case_names, repeats, encoding=None):
    if output.exists() and any(output.iterdir()):
        raise ValueError("trial output directory must be empty")
    output.mkdir(parents=True, exist_ok=True)
    trials = []
    (output / "inputs").mkdir()
    for case_name in case_names:
        case = CASES[case_name]
        for mode in modes:
            for repeat in range(1, repeats + 1):
                trial_id = f"{case_name}--{mode}--{repeat:03d}"
                workspace = output / "workspaces" / trial_id
                write_project(workspace, case)
                raw = public_report(workspace, mode)
                name = (
                    "diagnostics.txt"
                    if mode == "native"
                    else ("diagnostics.json" if mode == "ctrf" else "diagnostics.jsonl")
                )
                (workspace / name).write_bytes(raw)
                prompt = (
                    "Repair the production code so all tests pass. Do not edit tests.\n\n"
                    + case["description"]
                    + "\n\n"
                    + "Submit one final code change. No evaluator feedback is available.\n"
                )
                (workspace / "TASK.md").write_text(prompt, encoding="utf-8")
                diagnostics = raw.decode("utf-8")
                (output / "inputs" / (trial_id + ".json")).write_text(
                    json.dumps({"prompt": prompt, "diagnostics": diagnostics}, indent=2)
                    + "\n",
                    encoding="utf-8",
                )
                trials.append(
                    {
                        "trial_id": trial_id,
                        "case": case_name,
                        "mode": mode,
                        "repeat": repeat,
                        "case_sha256": case_digest(case),
                        "diagnostics_sha256": hashlib.sha256(raw).hexdigest(),
                        "diagnostics_bytes": len(raw),
                        "diagnostics_tokens": len(
                            encoding.encode(diagnostics, disallowed_special=())
                        )
                        if encoding
                        else None,
                    }
                )
    (output / "plan.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "tokenizer": encoding.name if encoding else None,
                "trials": trials,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output / "traces").mkdir()
    return trials


# Validate trace boundaries and count distinct issued tool calls, including failures.
def read_trace(path, trial_id, diagnostics_sha256):
    if not path.is_file():
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if len(rows) < 2 or not all(isinstance(row, dict) for row in rows):
        raise ValueError("trace must contain one start and one end")
    start, end = rows[0], rows[-1]
    if (
        start.get("event") != "attempt_start"
        or start.get("trial_id") != trial_id
        or start.get("diagnostics_sha256") != diagnostics_sha256
        or end.get("event") != "attempt_end"
        or end.get("status") not in TERMINAL
        or end.get("trial_id") != trial_id
        or not all(
            isinstance(start.get(k), str) and start[k].strip()
            for k in ("agent", "model", "configuration")
        )
    ):
        raise ValueError("invalid trace boundaries or agent identity")
    calls = set()
    for row in rows[1:-1]:
        if (
            row.get("event") != "tool_call"
            or not isinstance(row.get("call_id"), str)
            or not row["call_id"].strip()
            or not isinstance(row.get("name"), str)
            or not row["name"].strip()
            or row["call_id"] in calls
        ):
            raise ValueError("trace requires unique issued tool calls only")
        calls.add(row["call_id"])
    return {
        "agent": start["agent"],
        "model": start["model"],
        "configuration": start["configuration"],
        "status": end["status"],
        "additional_agent_tool_calls": len(calls),
    }


# Reject path manipulation and any trial whose trusted case changed since preparation.
def check_trial(trial):
    case_name, mode, repeat = trial["case"], trial["mode"], trial["repeat"]
    if (
        case_name not in CASES
        or mode not in MODES
        or type(repeat) is not int
        or repeat < 1
    ):
        raise ValueError("unknown trial case, mode or repeat")
    trial_id = f"{case_name}--{mode}--{repeat:03d}"
    if trial["trial_id"] != trial_id or trial["case_sha256"] != case_digest(
        CASES[case_name]
    ):
        raise ValueError("trial identity or case checksum mismatch")
    return trial_id


# Execute only trusted local candidates against reconstructed public and held-out tests.
def verify_candidate(workspace, case):
    public = workspace / "test_public.py"
    if (
        workspace.is_symlink()
        or public.is_symlink()
        or not public.is_file()
        or public.read_bytes() != case["public"].encode()
    ):
        return {"repair_success": False, "validation": "modified_public_test"}
    with tempfile.TemporaryDirectory(prefix="context-repair-eval-") as folder:
        target = Path(folder)
        write_project(target, case, hidden=True)
        changed = False
        hashes = {}
        for name, original in case["files"].items():
            candidate = workspace / name
            if (
                candidate.is_symlink()
                or not candidate.is_file()
                or candidate.stat().st_size > 128_000
            ):
                return {"repair_success": False, "validation": "invalid_source_file"}
            raw = candidate.read_bytes()
            changed |= raw != original.encode()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            (target / name).write_bytes(raw)
        if not changed:
            return {"repair_success": False, "validation": "no_code_change"}
        try:
            run = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    "--junitxml=results.xml",
                    "test_public.py",
                    "test_held_out.py",
                ],
                cwd=target,
                env=environment(),
                capture_output=True,
                check=False,
                timeout=90,
            )
        except subprocess.TimeoutExpired:
            return {"repair_success": False, "validation": "validation_timeout"}
        try:
            # This XML is generated by the trusted local pytest invocation.
            root = ET.parse(target / "results.xml").getroot()
            tests = list(root.iter("testcase"))
        except (OSError, ET.ParseError):
            tests = []
        expected = 2 + case["hidden_count"]
        passing = sum(
            not any(child.tag in ("failure", "error", "skipped") for child in test)
            for test in tests
        )
        success = run.returncode == 0 and len(tests) == expected and passing == expected
        return {
            "repair_success": success,
            "validation": "passed" if success else "failed",
            "candidate_sha256": hashes,
            "expected_tests": expected,
            "reported_tests": len(tests),
            "passed_tests": passing,
            "exit_code": run.returncode,
            "validation_stdout": run.stdout.decode("utf-8", errors="replace")[-4000:],
            "validation_stderr": run.stderr.decode("utf-8", errors="replace")[-2000:],
        }


# Keep missing/invalid trials out of success denominators and expose their counts.
def summarize(rows):
    result = []
    modes = dict.fromkeys(row["mode"] for row in rows)
    for mode in modes:
        planned = [row for row in rows if row["mode"] == mode]
        completed = [row for row in planned if row.get("repair_success") is not None]
        identities = sorted(
            {(row["agent"], row["model"], row["configuration"]) for row in completed}
        )
        for identity in identities or [(None, None, None)]:
            group = [
                row
                for row in completed
                if (row["agent"], row["model"], row["configuration"]) == identity
            ]
            result.append(
                {
                    "mode": mode,
                    "agent": identity[0],
                    "model": identity[1],
                    "configuration": identity[2],
                    "planned_for_mode": len(planned),
                    "scored_for_mode": len(completed),
                    "attempts": len(group),
                    "case_coverage": {
                        case: sum(row["case"] == case for row in group)
                        for case in sorted({row["case"] for row in group})
                    },
                    "missing_for_mode": sum(
                        row.get("validation") == "missing_trace" for row in planned
                    ),
                    "invalid_for_mode": sum(
                        row.get("validation") == "invalid_trace" for row in planned
                    ),
                    "successful_repairs": sum(row["repair_success"] for row in group),
                    "first_attempt_repair_rate": (
                        sum(row["repair_success"] for row in group) / len(group)
                        if group
                        else None
                    ),
                    "additional_agent_tool_calls_mean": (
                        statistics.mean(
                            row["additional_agent_tool_calls"] for row in group
                        )
                        if group
                        else None
                    ),
                    "additional_agent_tool_calls_median": (
                        statistics.median(
                            row["additional_agent_tool_calls"] for row in group
                        )
                        if group
                        else None
                    ),
                }
            )
    return result


# Score a single finalized attempt per trial without providing iterative oracle feedback.
def evaluate(output):
    if (output / "repair-results.json").exists():
        raise ValueError(
            "trial results already finalized; prepare a new trial plan for another evaluation"
        )
    plan = json.loads((output / "plan.json").read_text(encoding="utf-8"))
    if plan.get("schema") != 1 or not isinstance(plan.get("trials"), list):
        raise ValueError("invalid trial plan")
    rows = []
    seen = set()
    for trial in plan["trials"]:
        trial_id = check_trial(trial)
        if trial_id in seen:
            raise ValueError("duplicate trial ID")
        seen.add(trial_id)
        row = dict(trial)
        try:
            trace = read_trace(
                output / "traces" / (trial_id + ".jsonl"),
                trial_id,
                trial["diagnostics_sha256"],
            )
        except (ValueError, OSError, TypeError) as exc:
            row.update(
                repair_success=None, validation="invalid_trace", trace_error=str(exc)
            )
        else:
            if trace is None:
                row.update(repair_success=None, validation="missing_trace")
            else:
                row.update(trace)
                if trace["status"] == "submitted":
                    row.update(
                        verify_candidate(
                            output / "workspaces" / trial_id, CASES[trial["case"]]
                        )
                    )
                else:
                    row.update(repair_success=False, validation=trace["status"])
        rows.append(row)
    data = {
        "schema": 1,
        "trace_provenance": "externally supplied; not independently authenticated",
        "trials": rows,
        "summary": summarize(rows),
    }
    (output / "repair-results.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    return data


# Require explicit trust before executing submitted Python code; never invoke an agent.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--out", type=Path, required=True)
    prep.add_argument("--mode", choices=MODES, action="append")
    prep.add_argument("--case", choices=CASES, action="append")
    prep.add_argument("--repeats", type=int, default=1)
    prep.add_argument("--encoding")
    score = sub.add_parser("evaluate")
    score.add_argument("--out", type=Path, required=True)
    score.add_argument("--trust-candidates", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        if args.repeats < 1:
            parser.error("repeats must be positive")
        encoding = None
        if args.encoding:
            import tiktoken

            encoding = tiktoken.get_encoding(args.encoding)
        trials = prepare(
            args.out,
            list(dict.fromkeys(args.mode or MODES)),
            list(dict.fromkeys(args.case or CASES)),
            args.repeats,
            encoding,
        )
        print(f"Prepared {len(trials)} trials in {args.out}")
    else:
        if not args.trust_candidates:
            parser.error(
                "evaluation executes candidate Python; use --trust-candidates only in an isolated trusted environment"
            )
        data = evaluate(args.out)
        print(json.dumps(data["summary"], indent=2))


if __name__ == "__main__":
    main()
