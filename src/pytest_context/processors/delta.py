"""Optional, atomic failure history; never persist raw diagnostic values."""

import json
import os
import tempfile
from pathlib import Path


# Compare exact test IDs, phase and fingerprint rather than grouping away failures.
def identity(record):
    return (
        record["nodeid"],
        record["phase"],
        record.get("subtest_id", ""),
        record["fingerprint"],
    )


# Keep historical parent-only records compatible with the additive subtest identity.
def identity_record(key):
    nodeid, phase, subtest_id, fingerprint = key
    result = {"nodeid": nodeid, "phase": phase, "fingerprint": fingerprint}
    if subtest_id:
        result["subtest_id"] = subtest_id
    return result


class History:
    # Read the prior baseline before opening any report destination.
    def __init__(self, path):
        self.path = Path(path)
        doc = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if self.path.exists()
            else {"schema": 1, "failures": []}
        )
        self.load(doc)

    # Reuse the same schema and delta semantics for either history backend.
    def load(self, doc):
        self.previous = {}
        self.current = {}
        if doc.get("schema") != 1 or not isinstance(doc.get("failures"), list):
            raise ValueError("unsupported context history")
        for record in doc["failures"]:
            key = identity(record)
            if not all(isinstance(value, str) for value in key):
                raise ValueError("invalid context history entry")
            self.previous[key] = identity_record(key)

    # Persist only identity fields, not messages, arguments or source.
    def observe(self, event):
        record = dict(event, subtest_id=event.get("subtest", {}).get("id", ""))
        key = identity(record)
        self.current[key] = identity_record(key)

    # Absence is not resolution: require a successful execution of the same phase.
    def finish(self, phases, exit_code):
        delta = {
            "new": [],
            "persistent": [],
            "resolved": [],
            "changed": [],
            "not_run": [],
        }
        next_baseline = dict(self.current)
        for key, record in sorted(self.current.items()):
            delta["persistent" if key in self.previous else "new"].append(record)
        for key, record in sorted(self.previous.items()):
            if key in self.current:
                continue
            outcome = phases.get(key[:3] if key[2] else key[:2])
            if outcome == "passed":
                delta["resolved"].append(record)
            elif outcome == "failed":
                delta["changed"].append(record)
            else:
                delta["not_run"].append(record)
                next_baseline[key] = record
        delta["baseline_updated"] = False
        if exit_code in (0, 1):
            try:
                self.save(list(next_baseline.values()))
                delta["baseline_updated"] = True
            except OSError:
                delta["write_error"] = "could not update history"
        return delta

    # Replace the previous baseline atomically, leaving it intact on write errors.
    def save(self, records):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as handle:
                name = handle.name
                json.dump({"schema": 1, "failures": records}, handle, ensure_ascii=True)
                handle.write("\n")
            os.replace(name, self.path)
        finally:
            if name is not None and os.path.exists(name):
                os.unlink(name)


class CacheHistory(History):
    """Native pytest cache alternative to explicit history files."""

    # Use a plugin-owned namespaced key and pytest's cache API.
    def __init__(self, cache):
        self.cache = cache
        self.key = "pytest-context/history-v1"
        self.load(cache.get(self.key, {"schema": 1, "failures": []}))

    # Pytest owns cache directory selection, cleanup and persistence.
    def save(self, records):
        self.cache.set(self.key, {"schema": 1, "failures": records})
        if self.cache.get(self.key, None) != {"schema": 1, "failures": records}:
            raise OSError("pytest cache history write could not be verified")
