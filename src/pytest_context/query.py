"""Read reports incrementally without loading passing tests or the whole file."""
import json


# Yield complete records, allowing readers to handle an interrupted final write.
def events(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.endswith("\n"):
                break
            yield json.loads(line)
