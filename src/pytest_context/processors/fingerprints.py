"""Group repeated failures by test family, exception and source location."""
from hashlib import sha256
import json


# Avoid volatile assertion values and parameter IDs in the grouping key.
def fingerprint(nodeid, phase, error):
    frame = error.get("frames", [{}])[-1] if error.get("frames") else {}
    key = [nodeid.split("[", 1)[0], phase, error["type"], frame.get("file"), frame.get("line")]
    return sha256(json.dumps(key, ensure_ascii=True).encode()).hexdigest()[:20]
