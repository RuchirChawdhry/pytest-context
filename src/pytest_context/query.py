"""Read reports incrementally without loading passing tests or the whole file."""
import json
import sys
from contextlib import nullcontext


# Yield complete records, allowing readers to handle an interrupted final write.
def events(path="-"):
    source = nullcontext(sys.stdin) if path == "-" else open(path, encoding="utf-8")
    with source as handle:
        for line in handle:
            if not line.endswith("\n"):
                break
            yield json.loads(line)
