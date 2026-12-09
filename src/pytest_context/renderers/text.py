"""Compact human- and agent-readable live output."""


# Point the reader at the most relevant location first.
def failure_text(event):
    error = event["error"]
    frame = error["frames"][-1] if error["frames"] else {}
    location = f'{frame["file"]}:{frame["line"]} ' if frame else ""
    return f'{event["nodeid"]} [{event["phase"]}] {location}{error["type"]}: {error["message"]}'
