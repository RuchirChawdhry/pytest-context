"""Serialize the native report."""

import json


# Preserve the event schema in one JSON document.
def render(document):
    return json.dumps(document, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
