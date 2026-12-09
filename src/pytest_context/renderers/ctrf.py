"""CTRF 1.0 export with namespaced native diagnostic extensions."""

from collections import Counter, defaultdict

from .json import render as json_render


# Match the CTRF summary to actual test entries, not failed phases.
def render(document):
    events = document["events"]
    failures = defaultdict(list)
    collection = []
    for event in events:
        if event["event"] == "failure":
            if event["phase"] == "collection":
                collection.append(event)
            else:
                failures[event["nodeid"]].append(event)
    tests = []
    for result in document["tests"]:
        name = result["nodeid"]
        test = {
            "name": name,
            "status": result["status"],
            "duration": result["duration_ms"],
        }
        if failures[name]:
            test["message"] = failures[name][0]["error"]["message"]
            test["extra"] = {"pytest-context": {"failures": failures[name]}}
        tests.append(test)
    counts = Counter(t["status"] for t in tests)
    start, end = events[0], events[-1]
    summary = {
        "tests": len(tests),
        **{s: counts[s] for s in ("passed", "failed", "skipped", "pending", "other")},
        "start": start["timestamp_ms"],
        "stop": max(start["timestamp_ms"], end["timestamp_ms"]),
    }
    return json_render(
        {
            "reportFormat": "CTRF",
            "specVersion": "1.0.0",
            "generatedBy": "pytest-context",
            "results": {
                "tool": {"name": "pytest", "version": start["pytest"]},
                "summary": summary,
                "tests": tests,
            },
            "extra": {
                "pytest-context": {
                    "run_id": start["run_id"],
                    "exit_code": end["exit_code"],
                    "collection_errors": collection,
                    **({"delta": end["delta"]} if "delta" in end else {}),
                    "source_groups": end.get("source_groups", {}),
                    "outcomes": end.get("outcomes", {}),
                    **(
                        {
                            "inventory": [
                                event
                                for event in events
                                if event["event"] == "inventory"
                            ]
                        }
                        if any(event["event"] == "inventory" for event in events)
                        else {}
                    ),
                    **{
                        key: end[key]
                        for key in (
                            "warning_count",
                            "warning_categories",
                            "warnings",
                            "warnings_omitted",
                        )
                        if key in end
                    },
                    **({"subtests": end["subtests"]} if "subtests" in end else {}),
                }
            },
        }
    )
