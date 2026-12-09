"""Use warnings already filtered and captured by native pytest."""

from collections import Counter
from pathlib import Path

from ..processors.budget import clip
from .frames import relative


class Warnings:
    # Keep only bounded details; count all warnings whether details are enabled or not.
    def __init__(self, config):
        self.config = config
        self.limit = config.getoption("context_max_chars")
        self.counts = Counter()
        self.details = []

    # No warning filter changes, no duplicate warnings capture.
    def record(self, warning_message, when, nodeid):
        category = warning_message.category.__name__
        self.counts[category] += 1
        if not self.config.getoption("context_warnings") or len(self.details) >= 100:
            return
        try:
            message = clip(str(warning_message.message), self.limit)
        except Exception:  # noqa: BLE001 - user-defined exception formatting can fail
            message = "[warning message unavailable]"
        filename = warning_message.filename
        file = relative(filename, self.config.rootpath.resolve()) or Path(filename).name
        self.details.append(
            {
                "category": category,
                "message": message,
                "when": when,
                "nodeid": nodeid,
                "file": file,
                "line": warning_message.lineno,
            }
        )

    # Summarize separately from failure events so first-failure queries stay unchanged.
    def summary(self, redactor):
        if not self.counts:
            return {}
        result = {
            "warning_count": sum(self.counts.values()),
            "warning_categories": dict(self.counts),
        }
        if self.config.getoption("context_warnings"):
            result["warnings"] = (
                redactor.clean(self.details) if redactor is not None else self.details
            )
            result["warnings_omitted"] = result["warning_count"] - len(self.details)
        return result
