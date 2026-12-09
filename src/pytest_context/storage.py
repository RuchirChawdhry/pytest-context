"""Fan out streaming and completed reports to independent destinations."""

from contextlib import ExitStack

from .renderers import RENDERERS
from .renderers.jsonl import write_event


class Storage:
    # Open each owned destination once; never close stdout or stderr.
    def __init__(self, targets, streams, compact=False):
        self.stack = ExitStack()
        self.compact = compact
        self.targets = []
        self.events = []
        try:
            for fmt, target in targets:
                if isinstance(target, str):
                    handle = streams[target]
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    handle = self.stack.enter_context(
                        target.open("w", encoding="utf-8", newline="\n")
                    )
                self.targets.append((fmt, handle))
        except BaseException:
            self.close()
            raise
        self.buffer = any(fmt != "jsonl" for fmt, _ in self.targets)

    # JSONL-only runs do not retain failure events in memory.
    def write(self, event):
        if self.buffer:
            self.events.append(event)
        if self.compact:
            from .processors.compact import compact_event

            compact = compact_event(event)
        else:
            compact = event
        for fmt, handle in self.targets:
            if fmt == "jsonl":
                write_event(handle, compact)

    # Native formats share events; CTRF also needs all executed test outcomes.
    def finish(self, outcomes, durations):
        if not self.buffer:
            return
        tests = [
            {
                "nodeid": nodeid,
                "status": status,
                "duration_ms": round(durations[nodeid] * 1000),
            }
            for nodeid, status in outcomes.items()
        ]
        document = {"schema": 1, "events": self.events}
        for fmt, handle in self.targets:
            if fmt != "jsonl":
                payload = (
                    dict(document, tests=tests) if fmt == "json-ctrf" else document
                )
                handle.write(RENDERERS[fmt](payload))
                handle.flush()

    # Only release owned file handles.
    def close(self):
        self.stack.close()
