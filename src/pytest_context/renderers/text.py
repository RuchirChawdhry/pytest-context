"""Compact live output and detailed plain text reports."""


# Point the reader at the most relevant location first.
def failure_text(event):
    error = event["error"]
    frame = error["frames"][-1] if error["frames"] else {}
    location = f'{frame["file"]}:{frame["line"]} ' if frame else ""
    return f'{event["nodeid"]} [{event["phase"]}] {location}{error["type"]}: {error["message"]}'


# Preserve exception chains, locations, source and locals.
def error_lines(error):
    lines = []
    for relation in ("cause", "context"):
        if relation in error:
            lines.append(relation.upper())
            lines.extend(error_lines(error[relation]))
    lines.append(f'{error["type"]}: {error["message"]}')
    for frame in error["frames"]:
        lines.append(f'  {frame["file"]}:{frame["line"]} in {frame["function"]}')
        if frame.get("statement"):
            lines.append("    " + frame["statement"])
        if frame.get("source"):
            lines.append(f'  Source (line {frame["source_start"]}):')
            lines.extend("    " + line for line in frame["source"].splitlines())
        if frame.get("locals"):
            lines.extend(f"    {key} = {value}" for key, value in frame["locals"].items())
    return lines


# Keep captured evidence attached to its failed phase.
def detail(event):
    lines = [f'{event["nodeid"]} [{event["phase"]}]',
             f'Fingerprint: {event["fingerprint"]}', *error_lines(event["error"])]
    for stream in event.get("streams", []):
        lines.extend([stream["section"] + ":", stream["text"].rstrip()])
    return "\n".join(lines)


# Successful tests only contribute to the summary.
def summary(document):
    end = document["events"][-1]
    return (f'{end["passed"]} passed, {end["failed"]} failed, {end["skipped"]} skipped, '
            f'{end["collection_errors"]} collection errors; '
            f'{end["failure_events"]} failure events; exit {end["exit_code"]}')


# Provide a complete text report with no native pytest progress noise.
def render(document):
    blocks = [detail(e) for e in document["events"] if e["event"] == "failure"]
    return "\n\n".join(["pytest-context", *blocks, summary(document)]) + "\n"
