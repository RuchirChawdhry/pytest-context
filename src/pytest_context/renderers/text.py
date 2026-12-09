"""Compact live output and detailed plain text reports."""


# Point the reader at the most relevant location first.
def failure_text(event):
    error = event["error"]
    frame = error["frames"][-1] if error["frames"] else {}
    location = f"{frame['file']}:{frame['line']} " if frame else ""
    subtest = f" [subtest {event['subtest']['id']}]" if "subtest" in event else ""
    return f"{event['nodeid']}{subtest} [{event['phase']}] {location}{error['type']}: {error['message']}"


# Preserve exception chains, locations, source and locals.
def error_lines(error):
    lines = []
    for relation in ("cause", "context"):
        if relation in error:
            lines.append(relation.upper())
            lines.extend(error_lines(error[relation]))
    lines.append(f"{error['type']}: {error['message']}")
    if "fixtures" in error:
        fixture_info = error["fixtures"]
        lines.append("  Requested fixtures: " + ", ".join(fixture_info["requested"]))
        for entry in fixture_info.get("setup_failures", []):
            lines.append(f"  Fixture setup failed: {entry['name']} ({entry['scope']})")
    if "parameters" in error:
        param = error["parameters"]
        lines.append("  Parameter set: " + param["id"])
        for name, value in param.get("values", {}).items():
            lines.append(f"    {name} = {value['repr']}")
    for note in error.get("notes", []):
        lines.append("  Note: " + note)
    for index, child in enumerate(error.get("exceptions", []), 1):
        lines.append(f"  Exception group member {index}:")
        lines.extend("    " + line for line in error_lines(child))
    if error.get("exceptions_omitted"):
        lines.append(f"  Omitted group members: {error['exceptions_omitted']}")
    for comp in error.get("assertion", {}).get("comparisons", []):
        lines.append(f"  Comparison: {comp['operator']}")
        lines.append(f"    Left ({comp['left']['type']}): {comp['left']['repr']}")
        lines.append(f"    Right ({comp['right']['type']}): {comp['right']['repr']}")
        if "approx" in comp:
            approx = comp["approx"]
            lines.append(
                f"    Approx expected: {approx['expected']['repr']}; actual: {approx['actual']['repr']}"
            )
            for name in ("rel", "abs"):
                if name in approx:
                    lines.append(f"    {name} tolerance: {approx[name]['repr']}")
            if "absolute_difference" in approx:
                lines.append(
                    f"    Absolute difference: {approx['absolute_difference']}"
                )
        for change in comp.get("differences", []):
            location = change.get("key", {}).get("repr", str(change.get("index", "")))
            left = change.get("left", {}).get(
                "repr", str(change.get("left_length", ""))
            )
            right = change.get("right", {}).get(
                "repr", str(change.get("right_length", ""))
            )
            lines.append(f"    {change['kind']} {location}: {left} -> {right}")
    for frame in error["frames"]:
        lines.append(f"  {frame['file']}:{frame['line']} in {frame['function']}")
        if frame.get("statement"):
            lines.append("    " + frame["statement"])
        if frame.get("source"):
            lines.append(f"  Source (line {frame['source_start']}):")
            lines.extend("    " + line for line in frame["source"].splitlines())
        for key, value in frame.get("arguments_at_failure", {}).items():
            lines.append(f"    Argument {key} = {value['repr']}")
        if frame.get("locals"):
            lines.extend(
                f"    {key} = {value}" for key, value in frame["locals"].items()
            )
    for call in error.get("related_calls", []):
        lines.append(
            f"  Related call: {call['file']}:{call['line']} {call['function']}"
        )
        for key, value in call.get("arguments_at_entry", {}).items():
            lines.append(f"    Entry argument {key} = {value['repr']}")
        if call.get("source"):
            lines.extend("    " + line for line in call["source"].splitlines())
    return lines


# Keep captured evidence attached to its failed phase.
def detail(event):
    lines = [
        f"{event['nodeid']} [{event['phase']}]",
        f"Fingerprint: {event['fingerprint']}",
    ]
    if "subtest" in event:
        sub = event["subtest"]
        lines.append(f"Subtest: {sub['id']} {sub.get('message', '')}")
        lines.extend(f"  {name} = {value}" for name, value in sub["parameters"].items())
    if "source_fingerprint" in event:
        lines.append(f"Source group: {event['source_fingerprint']}")
    if "worker_id" in event:
        lines.append(f"Worker: {event['worker_id']}")
    lines.extend(error_lines(event["error"]))
    for stream in event.get("streams", []):
        lines.extend([stream["section"] + ":", stream["text"].rstrip()])
    if "truncation" in event:
        lines.append("Truncated: " + ", ".join(event["truncation"]["removed"]))
        if event["truncation"].get("budget_exceeded"):
            lines.append("Required identity exceeds configured byte budget.")
    return "\n".join(lines)


# Successful tests only contribute to the summary.
def summary(document):
    end = document["events"][-1]
    result = (
        f"{end['passed']} passed, {end['failed']} failed, {end['skipped']} skipped, "
        f"{end['collection_errors']} collection errors; "
        f"{end['failure_events']} failure events; exit {end['exit_code']}"
    )
    if end.get("outcomes"):
        result += "\nOutcomes: " + ", ".join(
            f"{count} {status}" for status, count in sorted(end["outcomes"].items())
        )
    if "subtests" in end:
        result += "\nSubtests: " + ", ".join(
            f"{count} {status}" for status, count in end["subtests"].items()
        )
    inventory = [event for event in document["events"] if event["event"] == "inventory"]
    if inventory:
        result += f"\nSelected tests: {inventory[0]['selected_count']}"
        for batch in inventory:
            result += "".join("\n  " + nodeid for nodeid in batch["nodeids"])
    if end.get("warning_count"):
        result += f"\nWarnings: {end['warning_count']}"
        for warning in end.get("warnings", []):
            result += f"\n  {warning['file']}:{warning['line']} {warning['category']}: {warning['message']}"
    if "delta" in end:
        delta = end["delta"]
        result += "\nHistory: " + ", ".join(
            f"{len(delta[key])} {key}"
            for key in ("new", "persistent", "resolved", "changed", "not_run")
        )
    return result


# Report a successful run in one line without hiding skipped tests or history.
def success_line(document):
    start, end = document["events"][0], document["events"][-1]
    seconds = max(0, end["timestamp_ms"] - start["timestamp_ms"]) / 1000
    parts = [f"PASS {end['passed']}/{end['collected']} tests"]
    if any(
        status not in ("passed", "failed", "skipped")
        for status in end.get("outcomes", {})
    ):
        parts.append(
            "outcomes: "
            + ", ".join(
                f"{count} {status}" for status, count in sorted(end["outcomes"].items())
            )
        )
    if end.get("warning_count"):
        parts.append(f"warnings: {end['warning_count']}")
    if end["skipped"]:
        parts.append(f"{end['skipped']} skipped")
    if "subtests" in end:
        parts.append(
            "subtests: "
            + ", ".join(
                f"{count} {status}" for status, count in end["subtests"].items()
            )
        )
    parts.append(f"{seconds:.2f}s")
    if "delta" in end:
        delta = end["delta"]
        parts.append(
            "history: "
            + ", ".join(
                f"{len(delta[key])} {key}"
                for key in ("new", "persistent", "resolved", "changed", "not_run")
            )
        )
    return " · ".join(parts)


# Provide a complete text report with no native pytest progress noise.
def render(document):
    end = document["events"][-1]
    if (
        end["exit_code"] == 0
        and end["failure_events"] == 0
        and not end.get("warnings")
        and not any(event["event"] == "inventory" for event in document["events"])
    ):
        return success_line(document) + "\n"
    blocks = [detail(e) for e in document["events"] if e["event"] == "failure"]
    return "\n\n".join(["pytest-context", *blocks, summary(document)]) + "\n"
