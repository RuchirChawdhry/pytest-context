"""Group repeated failures by test family, exception and source location."""

import json
from hashlib import sha256


# Avoid volatile assertion values and parameter IDs in the grouping key.
def fingerprint(nodeid, phase, error):
    frame = error.get("frames", [{}])[-1] if error.get("frames") else {}
    key = [
        nodeid.split("[", 1)[0],
        phase,
        error["type"],
        frame.get("file"),
        frame.get("line"),
    ]
    return sha256(json.dumps(key, ensure_ascii=True).encode()).hexdigest()[:20]


# Group across test families by the observed exception origin, not inferred cause.
def source_fingerprint(phase, error):
    frames = error.get("frames", [])
    if not frames:
        return None
    frame = frames[-1]
    if frame.get("scope") == "external":
        return None
    key = [phase, error["type"], frame["file"], frame["line"], frame["function"]]
    return sha256(json.dumps(key, ensure_ascii=True).encode()).hexdigest()[:20]
