"""Serialize the native report as TOML."""

import tomli_w


# Use a proper TOML writer for nested tables and arrays.
def render(document):
    return tomli_w.dumps(document)
