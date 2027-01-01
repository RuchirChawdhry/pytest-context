"""Capture exception evidence without reparsing terminal tracebacks."""

from itertools import islice

import pytest

try:
    from builtins import BaseExceptionGroup
except ImportError:
    from exceptiongroup import BaseExceptionGroup

from ..processors.budget import clip
from ..processors.relevance import hidden_frames
from .frames import frames


# Preserve exception causes and contexts with cycle and depth limits.
def exception_record(
    exc, config, seen=None, hidden=(), depth=0, _limit=None, _root=None
):
    seen = set() if seen is None else seen
    seen.add(id(exc))
    if depth and exc.__traceback__ is not None:
        hidden = hidden_frames(pytest.ExceptionInfo.from_exception(exc))
    if _limit is None:
        _limit = config.getoption("context_max_chars")
    if _root is None:
        _root = config.rootpath.resolve()
    limit = _limit
    try:
        message = clip(str(exc), limit)
    except Exception:  # noqa: BLE001 - user-defined exception formatting can fail
        message = "[exception message unavailable]"
    record = {
        "type": type(exc).__name__,
        "message": message,
        "frames": frames(exc.__traceback__, _root, config, hidden),
    }
    notes = getattr(exc, "__notes__", ())
    if isinstance(notes, (list, tuple)):
        record["notes"] = [
            clip(note, limit) for note in islice(notes, 8) if type(note) is str
        ]
        if not record["notes"]:
            record.pop("notes")
    if isinstance(exc, BaseExceptionGroup):
        children = []
        for child in exc.exceptions[:8]:
            if depth >= 3 or len(seen) >= 24:
                break
            if id(child) not in seen:
                children.append(
                    exception_record(
                        child, config, seen, depth=depth + 1, _limit=_limit, _root=_root
                    )
                )
        record["exceptions"] = children
        record["exception_count"] = len(exc.exceptions)
        if len(children) < len(exc.exceptions):
            record["exceptions_omitted"] = len(exc.exceptions) - len(children)
    # Exceptions may implement arbitrary truth testing.
    previous = exc.__cause__
    if previous is None and not exc.__suppress_context__:
        previous = exc.__context__
    if (
        previous is not None
        and id(previous) not in seen
        and depth < 3
        and len(seen) < 24
    ):
        record["cause" if exc.__cause__ is not None else "context"] = exception_record(
            previous, config, seen, depth=depth + 1, _limit=_limit, _root=_root
        )
    return record


# Collection and plugin-generated failures may not expose a live exception.
def report_error(report, limit):
    crash = getattr(report.longrepr, "reprcrash", None)
    message = str(crash.message) if crash else str(report.longrepr)
    kind = "CollectionError" if not hasattr(report, "when") else "ReportError"
    prefix, separator, _ = message.partition(":")
    if separator and prefix.isidentifier():
        kind = prefix
    locations = []
    if crash and crash.path:
        from pathlib import Path

        from .frames import relative

        # Preserve the crash location without disclosing external absolute paths.
        locations.append(
            {
                "file": relative(crash.path, Path.cwd().resolve())
                or Path(crash.path).name,
                "line": crash.lineno,
                "function": "<unknown>",
            }
        )
    return {"type": kind, "message": clip(message, limit), "frames": locations}


# Accept pytest's live ExceptionInfo and its own traceback-hiding semantics.
def from_exception_info(excinfo, config):
    return exception_record(excinfo.value, config, hidden=hidden_frames(excinfo))
