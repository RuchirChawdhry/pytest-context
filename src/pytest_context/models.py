"""Versioned, independent JSONL event envelopes."""

from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class Run:
    run_id: str = field(default_factory=lambda: uuid4().hex)
    sequence: int = 0
    failures: int = 0
    groups: dict = field(default_factory=dict)

    # Every event carries its own schema and run identity.
    def event(self, kind, **payload):
        self.sequence += 1
        return {
            "schema": 1,
            "run_id": self.run_id,
            "seq": self.sequence,
            "event": kind,
            **payload,
        }
