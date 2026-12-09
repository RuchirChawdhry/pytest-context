"""Derive bounded repair evidence from observed native pytest data."""

import ast
import subprocess
from pathlib import Path

from .assertions import operand

_SECRET_NAMES = (
    "password",
    "secret",
    "token",
    "credential",
    "key",
    "authorization",
    "cookie",
)


# Distinguish observed exception origins from candidates, never infer a root cause.
def attribution(error, nodeid):
    test_file = nodeid.split("::", 1)[0]
    frames = error.get("frames", [])
    for frame in reversed(frames):
        if frame.get("scope") == "project" and frame.get("file") != test_file:
            path = Path(frame["file"])
            if (
                path.name != "conftest.py"
                and not path.name.startswith("test_")
                and not path.stem.endswith("_test")
                and not any(part in ("test", "tests") for part in path.parts)
            ):
                return {"basis": "production_traceback", **location(frame)}
    candidates = [
        call for call in error.get("related_calls", []) if call.get("direct_test_call")
    ]
    if candidates:
        return {
            "basis": "observed_direct_calls",
            "candidates": [location(call) for call in candidates[:8]],
        }
    if frames:
        return {"basis": "exception_location", **location(frames[-1])}
    return None


# Restrict attribution to identity fields so it cannot duplicate source or values.
def location(record):
    return {key: record[key] for key in ("file", "line", "function") if key in record}


# Read only bounded project files; never import modules to discover dependencies.
def dependencies(error, root):
    root = root.resolve()
    paths = dict.fromkeys(
        record["file"]
        for record in error.get("frames", []) + error.get("related_calls", [])
        if record.get("file") and record.get("scope") != "external"
    )
    result = []
    seen = set()
    for name in list(paths)[:8]:
        try:
            source = (root / name).resolve()
            if (
                not source.is_relative_to(root)
                or source.suffix != ".py"
                or source.stat().st_size > 128_000
            ):
                continue
            tree = ast.parse(source.read_bytes(), filename=str(source))
        except (OSError, ValueError, SyntaxError, RuntimeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
                bases = (root, root / "src")
            else:
                module = node.module or ""
                modules = ([module] if module else []) + [
                    ".".join(filter(None, (module, alias.name)))
                    for alias in node.names
                    if alias.name != "*"
                ]
                if node.level:
                    if node.level > len(source.parents):
                        continue
                    bases = (source.parents[node.level - 1],)
                else:
                    bases = (root, root / "src")
            for module in modules:
                if not module:
                    continue
                for base in bases:
                    stem = base.joinpath(*module.split("."))
                    for target in (stem.with_suffix(".py"), stem / "__init__.py"):
                        try:
                            target = target.resolve()
                            if (
                                not target.is_relative_to(root)
                                or not target.is_file()
                                or target == source
                            ):
                                continue
                            dest = target.relative_to(root).as_posix()
                        except (OSError, RuntimeError):
                            continue
                        key = (name, dest)
                        if key not in seen:
                            result.append(
                                {
                                    "from": name,
                                    "to": dest,
                                    "line": node.lineno,
                                    "basis": "static_import",
                                }
                            )
                            seen.add(key)
                            if len(result) >= 16:
                                return result
    return result


# Keep revision lookup optional and bounded; no network, no shell.
def revision(root):
    def git(*args):
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=2,
        ).stdout.strip()

    try:
        commit = git("rev-parse", "HEAD")
        if len(commit) not in (40, 64):
            return None
        dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
        return {"vcs": "git", "commit": commit, "dirty": dirty}
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


# Preserve native expected/actual mock arguments, without repeating assertions.
def mock_evidence(exc, limit):
    from unittest.mock import NonCallableMock, _Call, _CallList

    def named(values):
        if type(values) is not dict:
            return {}
        return {
            key: (
                {"repr": "[redacted]"}
                if any(word in key.lower() for word in _SECRET_NAMES)
                else operand(value, min(limit, 300))
            )
            for key, value in list(values.items())[:16]
            if type(key) is str
        }

    def arguments(args, kwargs):
        return {
            "args": [operand(value, min(limit, 300)) for value in args[:16]]
            if type(args) is tuple
            else [],
            "kwargs": named(kwargs),
        }

    def call(value):
        if type(value) is not _Call:
            return {"value": operand(value, min(limit, 300))}
        parts = tuple(value)
        if len(parts) == 2:
            return arguments(*parts)
        if len(parts) == 3:
            return {"name": parts[0], **arguments(parts[1], parts[2])}
        return {}

    tb = exc.__traceback__
    while tb is not None:
        frame = tb.tb_frame
        tb = tb.tb_next
        if frame.f_globals.get(
            "__name__"
        ) != "unittest.mock" or not frame.f_code.co_name.startswith("assert_"):
            continue
        local = frame.f_locals
        mock = local.get("self")
        if not issubclass(type(mock), NonCallableMock):
            continue
        state = object.__getattribute__(mock, "__dict__")
        method = frame.f_code.co_name
        awaiting = "await" in method
        key = "_mock_await_args_list" if awaiting else "_mock_call_args_list"
        if method == "assert_has_calls":
            key = "_mock_mock_calls"
        actual = state.get(key, [])
        count = state.get("_mock_await_count" if awaiting else "_mock_call_count")
        result = {"method": method}
        if type(count) is int:
            result["actual_count"] = count
        if type(actual) in (list, _CallList):
            result["actual_calls"] = [call(value) for value in actual[-8:]]
            if len(actual) > 8:
                result["omitted_calls"] = len(actual) - 8
        if "args" in local and "kwargs" in local:
            result["expected"] = arguments(local["args"], local["kwargs"])
        if type(local.get("calls")) in (list, tuple, _CallList):
            result["expected_calls"] = [call(value) for value in local["calls"][:8]]
            result["any_order"] = local.get("any_order") is True
        if "once" in method:
            result["expected_count"] = 1
        elif method in ("assert_not_called", "assert_not_awaited"):
            result["expected_count"] = 0
        return result
    return None
