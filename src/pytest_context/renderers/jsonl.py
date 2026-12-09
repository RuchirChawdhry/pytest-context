"""Append one independently parseable record at a time."""

import json


# Flush each event so a fixer can consume it before pytest finishes.
def write_event(handle, event):
    handle.write(
        json.dumps(event, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
        + "\n"
    )
    handle.flush()
