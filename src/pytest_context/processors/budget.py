"""Bound individual text fields without silently discarding truncation."""


# Keep the beginning and end of long diagnostic text.
def clip(value, limit):
    if len(value) <= limit:
        return value
    marker = "\n...[truncated]...\n"
    room = max(0, limit - len(marker))
    head = room // 2
    tail = room - head
    return value[:head] + marker + (value[-tail:] if tail else "")
