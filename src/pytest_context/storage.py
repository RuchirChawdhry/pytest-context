"""Manage one report file per invocation."""
from .renderers.jsonl import write_event


class Storage:
    # Start a new run without appending stale failures from earlier runs.
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = path.open("w", encoding="utf-8", newline="\n")

    # Keep persistence independent of pytest's terminal renderer.
    def write(self, event):
        write_event(self.handle, event)

    # Release the file even if the run terminates early.
    def close(self):
        self.handle.close()
