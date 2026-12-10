"""Capture bounded argument snapshots without custom repr or reevaluation."""

import inspect
from functools import lru_cache

from .assertions import operand

SECRET_NAMES = (
    "password",
    "secret",
    "token",
    "credential",
    "key",
    "authorization",
    "cookie",
)


# Cache only argument names and redaction decisions, never mutable frame locals.
@lru_cache(maxsize=4096)
def argument_plan(code):
    info = inspect.getargs(code)
    names = list(info.args) + [name for name in (info.varargs, info.varkw) if name]
    return tuple(
        (name, any(word in name.lower() for word in SECRET_NAMES))
        for name in names[:24]
        if name not in ("self", "cls")
    )


# Reuse immutable scalar previews within a test; avoid user-defined hashing/equality.
def snapshot_operand(value, limit, cache=None):
    kind = type(value)
    if cache is not None and (
        kind in (bool, type(None))
        or kind is int
        and -(2**63) <= value < 2**63
        or kind is str
        and len(value) <= limit
    ):
        key = (kind, value, limit)
        if key not in cache:
            if len(cache) >= 1024:
                cache.clear()
            cache[key] = operand(value, limit)
        return cache[key].copy()
    return operand(value, limit)


# Read current locals once; never reuse mutable or opaque argument snapshots.
def arguments(frame, limit, cache=None):
    result = {}
    local = frame.f_locals
    for name, redacted in argument_plan(frame.f_code):
        if redacted:
            result[name] = {"repr": "[redacted]"}
        elif name in local:
            result[name] = snapshot_operand(local[name], min(limit, 300), cache)
    return result
