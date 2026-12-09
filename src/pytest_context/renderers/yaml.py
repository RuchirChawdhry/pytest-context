"""Serialize the native report as YAML."""

import yaml


# Use a safe writer for the shared primitive model.
def render(document):
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=False)
