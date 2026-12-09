"""Capture exception evidence without reparsing terminal tracebacks."""
from .frames import frames
from ..processors.budget import clip


# Preserve exception causes and contexts with cycle and depth limits.
def exception_record(exc, config, seen=None):
    seen = set() if seen is None else seen
    seen.add(id(exc))
    limit = config.getoption("context_max_chars")
    try:
        message = clip(str(exc), limit)
    except Exception:
        message = "[exception message unavailable]"
    record = {"type": type(exc).__name__, "message": message,
              "frames": frames(exc.__traceback__, config.rootpath.resolve(), config)}
    previous = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    if previous is not None and id(previous) not in seen and len(seen) < 4:
        record["cause" if exc.__cause__ is not None else "context"] = exception_record(previous, config, seen)
    return record


# Collection and plugin-generated failures may not expose a live exception.
def report_error(report, limit):
    crash = getattr(report.longrepr, "reprcrash", None)
    message = str(crash.message) if crash else str(report.longrepr)
    return {"type": "CollectionError" if not hasattr(report, "when") else "ReportError",
            "message": clip(message, limit), "frames": []}
