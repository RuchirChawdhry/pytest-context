"""Observe fixture metadata through pytest hooks without requesting fixtures."""

from itertools import islice

from ..processors.budget import clip
from .frames import relative


# Only definitions and dependencies are captured; fixture values stay untouched.
def fixture_definition(fixturedef, root, limit):
    result = {
        "name": clip(fixturedef.argname, limit),
        "scope": fixturedef.scope,
        "dependencies": list(islice(fixturedef.argnames, 24)),
    }
    code = getattr(fixturedef.func, "__code__", None)
    if code is not None:
        path = relative(code.co_filename, root)
        if path is not None:
            result.update(file=path, line=code.co_firstlineno)
    return result


# Function items expose their requested fixture closure natively.
def fixture_context(item, failures, limit):
    names = getattr(item, "fixturenames", ())
    result = {"requested": [clip(name, limit) for name in islice(names, 64)]}
    if failures:
        result["setup_failures"] = failures[:8]
    if len(names) > 64:
        result["omitted"] = len(names) - 64
    return result
