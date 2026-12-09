"""Add a versioned evidence envelope to pytest's own report serialization."""

KEY = "_pytest_context"
VERSION = 1


# Native pytest handles report identity, type, timing and longrepr.
def encode(report, data):
    evidence = getattr(report, "context_error", None)
    if not isinstance(data, dict) or evidence is None:
        return data
    result = dict(data)
    result.pop("context_error", None)
    result[KEY] = {"version": VERSION, "error": evidence}
    return result


# Restore our fields after native pytest reconstructs the original report type.
def decode(report, data):
    envelope = data.get(KEY)
    if (
        report is not None
        and isinstance(envelope, dict)
        and envelope.get("version") == VERSION
    ):
        error = envelope.get("error")
        if isinstance(error, dict):
            report.context_error = error
        if hasattr(report, KEY):
            delattr(report, KEY)
    return report
