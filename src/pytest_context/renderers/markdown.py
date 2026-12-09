"""Readable Markdown export."""

import re

from .text import detail, summary


# Use a fence longer than any backtick run in untrusted diagnostic text.
def render(document):
    blocks = ["# pytest-context", summary(document)]
    for number, event in enumerate(
        (e for e in document["events"] if e["event"] == "failure"), 1
    ):
        body = detail(event)
        fence = "`" * max(
            3, 1 + max((len(x) for x in re.findall(r"`+", body)), default=0)
        )
        blocks.extend([f"## Failure {number}", f"{fence}text\n{body}\n{fence}"])
    return "\n\n".join(blocks) + "\n"
