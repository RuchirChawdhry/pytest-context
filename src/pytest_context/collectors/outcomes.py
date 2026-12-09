"""Classify reports using pytest's native status hooks."""

from collections import Counter


# Keep standard parent counts stable and record more precise terminal categories.
def category(report, config):
    result = config.hook.pytest_report_teststatus(report=report, config=config)
    name = result[0] if result else ""
    if getattr(report, "wasxfail", None) is not None:
        return "xfailed" if report.skipped else "xpassed"
    if (
        report.failed
        and isinstance(report.longrepr, str)
        and report.longrepr.startswith("[XPASS(strict)]")
    ):
        return "xpassed_strict"
    if report.failed:
        return "error" if report.when != "call" else (name or "failed")
    if report.skipped:
        return "skipped"
    if report.when == "call":
        return name or "passed"
    return ""


# Preserve failure precedence across setup, call and teardown.
def update(categories, nodeid, status):
    if not status:
        return
    previous = categories.get(nodeid)
    rank = {
        "error": 5,
        "failed": 4,
        "xpassed_strict": 4,
        "xpassed": 3,
        "xfailed": 2,
        "skipped": 2,
        "passed": 1,
    }
    if previous is None or rank.get(status, 1) >= rank.get(previous, 1):
        categories[nodeid] = status


# Parent tests only; subtest totals remain separate.
def counts(categories):
    return dict(Counter(categories.values()))
