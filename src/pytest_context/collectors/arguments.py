"""Capture bounded argument snapshots without custom repr or reevaluation."""

import inspect

from .assertions import operand


# Redact common secret names before inspecting values.
def arguments(frame, limit):
    info = inspect.getargvalues(frame)
    names = list(info.args) + [name for name in (info.varargs, info.keywords) if name]
    result = {}
    for name in names[:24]:
        if name in ("self", "cls"):
            continue
        if any(
            word in name.lower()
            for word in (
                "password",
                "secret",
                "token",
                "credential",
                "key",
                "authorization",
                "cookie",
            )
        ):
            result[name] = {"repr": "[redacted]"}
        elif name in info.locals:
            result[name] = operand(info.locals[name], min(limit, 300))
    return result
