"""Translate pytest's public native subtest report into independent evidence."""

import json
from hashlib import sha256

import pytest

from ..processors.budget import clip


class Subtests:
    # Separate native subtest counts and identities from collected parent tests.
    def __init__(self):
        self.counts = {"passed": 0, "failed": 0, "skipped": 0}
        self.parents = set()
        self.occurrences = {}

    # The native context values are already represented by pytest, not reevaluated.
    def observe(self, report, limit):
        context = report.context
        params = {str(key): str(value) for key, value in context.kwargs.items()}
        canonical = json.dumps([context.msg, params], sort_keys=True, ensure_ascii=True)
        digest = sha256(canonical.encode()).hexdigest()[:20]
        key = (report.nodeid, digest)
        number = self.occurrences.get(key, 0) + 1
        self.occurrences[key] = number
        result = {
            "id": f"{digest}:{number}",
            "parameters": {key: clip(value, limit) for key, value in params.items()},
        }
        if context.msg is not None:
            result["message"] = clip(context.msg, limit)
        self.counts[report.outcome] += 1
        if report.failed:
            self.parents.add(report.nodeid)
        return result

    # Suppress only pytest's explicit aggregate marker, never a real parent exception.
    def aggregate(self, report):
        return (
            report.nodeid in self.parents
            and report.when == "call"
            and not getattr(report, "context_error", None)
            and isinstance(report.longrepr, str)
            and report.longrepr.startswith("contains ")
            and report.longrepr.endswith(("failed subtest", "failed subtests"))
        )


# Use the exported pytest 9.2 report type, not private plugin imports.
def is_subtest(report):
    return isinstance(report, pytest.SubtestReport)
