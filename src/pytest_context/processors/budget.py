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


# Measure the exact compact JSONL representation, including its newline.
def event_bytes(event):
    import json

    return (
        len(
            json.dumps(event, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
        )
        + 1
    )


# Prefer independent failure identity, terminal location and assertion evidence.
def bound_event(event, maximum):
    from copy import deepcopy

    if (
        maximum is None
        or event.get("event") != "failure"
        or event_bytes(event) <= maximum
    ):
        return event
    event = deepcopy(event)
    removed = []
    event["truncation"] = {"max_event_bytes": maximum, "removed": removed}
    error = event["error"]

    def remove(container, key, label=None):
        # Record only actual removals, in deterministic priority order.
        if key in container:
            container.pop(key)
            name = label or key
            if name not in removed:
                removed.append(name)

    def fits():
        # Include the truncation metadata itself in the byte count.
        return event_bytes(event) <= maximum

    for key in ("streams",):
        remove(event, key)
        if fits():
            return event
    for key in ("revision", "latency", "rerun"):
        remove(event, key)
        if fits():
            return event
    for key in ("dependencies", "mock", "attribution"):
        remove(error, key)
        if fits():
            return event
    remove(error, "fixtures")
    remove(error, "parameters")
    remove(error, "related_calls")
    remove(error, "call_capture")
    if fits():
        return event
    for group in (
        ("locals", "arguments_at_entry", "arguments_at_failure"),
        ("source", "source_start", "statement"),
    ):
        for frame in error.get("frames", []):
            for key in group:
                remove(frame, key)
        if fits():
            return event
    for key in ("cause", "context", "notes", "exceptions"):
        remove(error, key)
        if fits():
            return event
    if len(error.get("frames", [])) > 1:
        from .fields import essential_frames

        error["frames"] = essential_frames(error["frames"])
        removed.append("earlier_frames")
        if fits():
            return event
    assertion = error.get("assertion", {})
    for key in ("explanation",):
        remove(assertion, key, "assertion." + key)
    for comparison in assertion.get("comparisons", []):
        for key in ("differences", "pytest_explanation"):
            remove(comparison, key, "assertion." + key)
    if fits():
        return event
    remove(error, "assertion")
    if fits():
        return event
    # Compact the required message using exact serialized size, not character count.
    message = error["message"]
    removed.append("message")
    low, high = 0, len(message)
    error["message"] = ""
    if fits():
        while low < high:
            middle = (low + high + 1) // 2
            error["message"] = message[:middle]
            if fits():
                low = middle
            else:
                high = middle - 1
        error["message"] = message[:low]
    else:
        # Never lose a failure or corrupt its identity to satisfy an impossible cap.
        event["truncation"]["budget_exceeded"] = True
    return event
