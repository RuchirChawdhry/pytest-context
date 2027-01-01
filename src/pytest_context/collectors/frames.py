"""Extract project traceback frames while the exception is still alive."""

import linecache
from functools import lru_cache
from pathlib import Path

from ..config import frame_limit
from ..processors.budget import clip
from ..processors.relevance import project_frame, select_frames
from .arguments import arguments
from .source import function_source


# Cache resolved absolute paths; filesystem resolution is expensive on Windows.
@lru_cache(maxsize=8192)
def _resolved(filename):
    try:
        return Path(filename).resolve()
    except (OSError, ValueError):
        return None


# Cache the full relative-path result; relative_to is slow on Windows.
@lru_cache(maxsize=8192)
def _relative_cached(filename, root):
    resolved = _resolved(filename)
    if resolved is None:
        return None
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return None


# Use project-relative paths and exclude external paths from normal frames.
def relative(filename, root):
    return _relative_cached(filename, root)


# Avoid invoking arbitrary user-defined repr implementations.
def scalar_locals(frame, limit):
    result = {}
    for name, value in list(frame.f_locals.items())[:24]:
        if any(
            word in name.lower()
            for word in ("password", "secret", "token", "credential", "key")
        ):
            result[name] = "[redacted]"
        elif type(value) in (str, int, float, bool, type(None)):
            try:
                result[name] = clip(repr(value), min(limit, 300))
            except ValueError:
                result[name] = "[unrepresentable]"
    return result


# Preserve the actual failing line even when the enclosing function is unavailable.
def frames(tb, root, config, hidden=()):
    result = []
    fallback = None
    terminal = None
    limit = config.getoption("context_max_chars")
    no_source = config.getoption("context_no_source")
    capture_args = config.getoption("context_args")
    capture_locals = config.getoption("context_locals")
    while tb is not None:
        frame = tb.tb_frame
        if (frame, tb.tb_lineno) in hidden:
            tb = tb.tb_next
            continue
        filename = frame.f_code.co_filename
        path = relative(filename, root)
        line = tb.tb_lineno
        entry = {
            "file": path or Path(filename).name,
            "line": line,
            "function": frame.f_code.co_name,
            "statement": clip(linecache.getline(filename, line).strip(), limit),
        }
        is_project = project_frame(path)
        entry["scope"] = "project" if is_project else "external"
        fallback = entry
        terminal = entry
        if is_project:
            if not no_source and frame.f_code.co_name != "<module>":
                entry.update(function_source(frame.f_code, limit))
            if capture_args:
                entry["arguments_at_failure"] = arguments(frame, limit)
            if capture_locals:
                entry["locals"] = scalar_locals(frame, limit)
            result.append(entry)
        tb = tb.tb_next
    if terminal is not None and terminal["scope"] == "external":
        result.append(terminal)
    return select_frames(result, frame_limit(config)) or (
        [fallback] if fallback else []
    )
