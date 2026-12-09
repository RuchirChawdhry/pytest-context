"""Run reporters against identical, intentionally synthetic pytest cases."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUITE = ROOT / "synthetic"
# Each reporter gets its own environment, avoiding plugin interactions.
REPORTERS = {
    "pytest": (None, []),
    "pytest-compact": (None, ["-q", "--tb=short"]),
    "pytest-json-ctrf": ("pytest-json-ctrf", ["--ctrf", "{out}/report.json"]),
    "pytest-json-report": (
        "pytest-json-report",
        ["--json-report", "--json-report-file={out}/report.json"],
    ),
    "pytest-reportlog": ("pytest-reportlog", ["--report-log={out}/report.jsonl"]),
    "pytest-receptor": ("pytest-receptor", ["--receptor=llm"]),
    "pytest-agent-digest": (
        "pytest-agent-digest",
        [
            "--agent-digest=term",
            "--agent-digest=file",
            "--agent-digest-file={out}/report.md",
        ],
    ),
    "pytest-context-live": (
        "pytest-context",
        [
            "-q",
            "--tb=no",
            "--context",
            "--context-live",
            "--context-file={out}/report.jsonl",
        ],
    ),
    "pytest-instafail": ("pytest-instafail", ["--instafail"]),
}
# The default benchmark is the plugin's real JSONL stdout, not native progress.
# Each format is simultaneously saved verbatim for independent inspection.
CONTEXT_FORMATS = {
    "pytest-context": ("jsonl", "jsonl"),
    "pytest-context-json": ("json", "json"),
    "pytest-context-ctrf": ("json-ctrf", "ctrf.json"),
    "pytest-context-yaml": ("yaml", "yaml"),
    "pytest-context-toml": ("toml", "toml"),
    "pytest-context-text": ("text", "txt"),
    "pytest-context-markdown": ("markdown", "md"),
}
for name, (fmt, extension) in CONTEXT_FORMATS.items():
    REPORTERS[name] = (
        "pytest-context",
        [
            "--context",
            f"--context-output={fmt}=stdout",
            f"--context-output={fmt}={{out}}/report.{extension}",
        ],
    )

SCENARIOS = {
    "success": (["success_cases.py"], 0),
    "failure": (["failure_cases.py"], 1),
    "mixed": (["success_cases.py", "failure_cases.py"], 1),
    "collection": (["collection_cases.py"], 2),
}


def execute(command, cwd, env):
    start = time.perf_counter()
    result = subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, check=False, timeout=300
    )
    return result, round(time.perf_counter() - start, 3)


def environment():
    env = os.environ.copy()
    for key in (
        "PYTEST_ADDOPTS",
        "PYTEST_PLUGINS",
        "PYTHONPATH",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
    ):
        env.pop(key, None)
    env.update(
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8", COLUMNS="100"
    )
    return env


def prepare(name, package, work, env, current):
    if current:
        return Path(sys.executable)
    target = work / "envs" / name
    target.mkdir(parents=True, exist_ok=True)
    dependencies = ["pytest>=9.2,<10"]
    if package == "pytest-context":
        dependencies.append(f"pytest-context @ {ROOT.parent.as_uri()}")
    elif package:
        dependencies.append(package)
    major, minor = sys.version_info[:2]
    # Each reporter owns a standalone uv project and lock, not an overlay.
    manifest = (
        '[project]\nname = "reporter-benchmark"\nversion = "0.0.0"\n'
        f'requires-python = ">={major}.{minor},<{major}.{minor + 1}"\n'
        f"dependencies = {json.dumps(dependencies)}\n"
        "[tool.uv]\npackage = false\n"
    )
    (target / "pyproject.toml").write_text(manifest, encoding="utf-8")
    sync_env = dict(env, UV_PROJECT_ENVIRONMENT=str(target / ".venv"))
    sync_env.pop("VIRTUAL_ENV", None)
    command = ["uv", "sync", "--project", str(target), "--python", sys.executable]
    # Reinstall the checkout even when its version has not changed.
    if package == "pytest-context":
        command.extend(["--reinstall-package", package])
    result, _ = execute(command, target, sync_env)
    (work / name / "install.log").write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError("uv sync failed; see install.log")
    (work / name / "uv.lock").write_bytes((target / "uv.lock").read_bytes())
    return (
        target / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )


def plugin_args(python, package, env):
    if not package:
        return []
    # Discover the installed distribution's actual pytest11 entry points.
    script = "import importlib.metadata as m,sys,json; print(json.dumps([e.name for e in m.distribution(sys.argv[1]).entry_points if e.group=='pytest11']))"
    result, _ = execute([str(python), "-c", script, package], ROOT, env)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace"))
    names = json.loads(result.stdout)
    if not names:
        raise RuntimeError("no pytest11 entry point found")
    return [arg for name in names for arg in ("-p", name)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reporter", choices=REPORTERS, action="append")
    parser.add_argument("--scenario", choices=SCENARIOS, action="append")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument(
        "--current-env",
        action="store_true",
        help="Use already installed packages; no network installation",
    )
    parser.add_argument("--color", choices=("yes", "no", "auto"), default="no")
    args = parser.parse_args()
    work = args.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    env = environment()
    rows = []
    for name in args.reporter or REPORTERS:
        package, flags = REPORTERS[name]
        folder = work / name
        folder.mkdir(exist_ok=True)
        try:
            python = prepare(name, package, work, env, args.current_env)
            plugins = plugin_args(python, package, env)
            # Inspect the actual interpreter without modifying its environment.
            script = "import importlib.metadata as m; print('\\n'.join(sorted(d.metadata['Name']+'=='+d.version for d in m.distributions())))"
            versions, _ = execute([str(python), "-c", script], ROOT, env)
            if versions.returncode:
                raise RuntimeError(
                    "version inventory failed: "
                    + versions.stderr.decode(errors="replace")
                )
            (folder / "versions.txt").write_bytes(versions.stdout)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            rows.append({"reporter": name, "status": "unavailable", "error": str(exc)})
            continue
        for scenario in args.scenario or SCENARIOS:
            cases, expected = SCENARIOS[scenario]
            out = folder / scenario
            if out.exists():
                shutil.rmtree(out)
            out.mkdir()
            # Copy inputs into a fresh worktree so caches and sidecar reports cannot leak.
            suite = out / "suite"
            shutil.copytree(
                SUITE,
                suite,
                ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
            )
            command = [
                str(python),
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                f"--color={args.color}",
                *plugins,
                *[flag.format(out=out.as_posix()) for flag in flags],
                *cases,
            ]
            try:
                result, seconds = execute(command, suite, env)
                (out / "stdout.txt").write_bytes(result.stdout)
                (out / "stderr.txt").write_bytes(result.stderr)
                artifacts = [
                    str(p.relative_to(out))
                    for p in sorted(out.rglob("*"))
                    if p.is_file()
                    and p.name not in ("stdout.txt", "stderr.txt")
                    and (
                        suite not in p.parents
                        or p.name
                        not in {
                            "app.py",
                            "success_cases.py",
                            "failure_cases.py",
                            "collection_cases.py",
                            "pytest.ini",
                        }
                    )
                    and "__pycache__" not in p.parts
                ]
                required = [
                    flag.split("{out}/", 1)[1] for flag in flags if "{out}/" in flag
                ]
                missing = [path for path in required if not (out / path).is_file()]
                # A native stream must be the same report as the independently saved file.
                matches = None
                if name in CONTEXT_FORMATS:
                    extension = CONTEXT_FORMATS[name][1]
                    report = out / f"report.{extension}"
                    matches = (
                        report.is_file()
                        and bool(result.stdout)
                        and result.stdout.replace(b"\r\n", b"\n") == report.read_bytes()
                    )
                row = {
                    "reporter": name,
                    "scenario": scenario,
                    "exit": result.returncode,
                    "expected_exit": expected,
                    "status": "ok"
                    if result.returncode == expected
                    and not missing
                    and matches is not False
                    else "mismatch",
                    "seconds": seconds,
                    "stdout_bytes": len(result.stdout),
                    "stderr_bytes": len(result.stderr),
                    "artifacts": artifacts,
                    "missing_artifacts": missing,
                    "stdout_matches_report": matches,
                    "command": command,
                    "cwd": str(suite),
                }
            except (OSError, subprocess.TimeoutExpired) as exc:
                row = {
                    "reporter": name,
                    "scenario": scenario,
                    "status": "error",
                    "error": str(exc),
                }
            (out / "run.json").write_text(json.dumps(row, indent=2), encoding="utf-8")
            rows.append(row)
            print(name, scenario, row["status"], flush=True)
    (work / "summary.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))
    return int(not rows or any(row["status"] != "ok" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
