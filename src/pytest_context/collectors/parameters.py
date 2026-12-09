"""Read collected parametrization, never regenerate parameter sets."""

from itertools import islice

from ..processors.budget import clip
from .assertions import operand


# Pytest exposes the expanded parameter set on collected Function items.
def parameters(item, config):
    callspec = getattr(item, "callspec", None)
    if callspec is None:
        return None
    limit = config.getoption("context_max_chars")
    result = {
        "id": clip(callspec.id, limit),
        "names": list(islice(callspec.params, 24)),
    }
    if config.getoption("context_args"):
        result["values"] = {}
        for name, value in islice(callspec.params.items(), 24):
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
                result["values"][name] = {"repr": "[redacted]"}
            else:
                result["values"][name] = operand(value, min(limit, 300))
    if len(callspec.params) > 24:
        result["omitted"] = len(callspec.params) - 24
    return result
