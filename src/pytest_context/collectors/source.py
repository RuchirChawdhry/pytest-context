"""Bounded source extraction shared by traceback and observed calls."""

import inspect

from ..processors.budget import clip


# Capture source by code object without invoking the callable.
def function_source(code, limit):
    try:
        lines, start = inspect.getsourcelines(code)
        return {"source": clip("".join(lines), limit), "source_start": start}
    except (OSError, TypeError, IndexError):
        return {}
