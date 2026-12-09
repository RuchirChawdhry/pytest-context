"""Capture exception evidence without reparsing terminal tracebacks."""

from ..processors.budget import clip
from .frames import frames


# Preserve exception causes and contexts with cycle and depth limits.
def exception_record(exc, config, seen=None, hidden=()):
    seen = set() if seen is None else seen
    seen.add(id(exc))
    limit = config.getoption("context_max_chars")
    try:
        message = clip(str(exc), limit)
    except Exception:
        message = "[exception message unavailable]"
    record = {
        "type": type(exc).__name__,
        "message": message,
        "frames": frames(exc.__traceback__, config.rootpath.resolve(), config, hidden),
    }
    previous = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    if previous is not None and id(previous) not in seen and len(seen) < 4:
        record["cause" if exc.__cause__ is not None else "context"] = exception_record(
            previous, config, seen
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
