"""Project diagnostic evidence without changing pytest's execution or capture."""

from copy import deepcopy

FIELDS = frozenset(
    (
        "exception",
        "location",
        "assertion",
        "traceback",
        "source",
        "arguments",
        "locals",
        "stdout",
        "stderr",
        "logging",
        "streams",
        "related_calls",
        "chains",
        "parameters",
        "fixtures",
        "returns",
        "mocks",
        "dependencies",
        "attribution",
        "rerun",
        "revision",
        "latency",
    )
)
ALIASES = {"log": "logging", "frames": "traceback"}


# Reject misspellings rather than silently producing incomplete reports.
def parse_fields(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("diagnostic fields must be comma-separated")  # noqa: TRY004 - preserve configuration error contract
    result = {ALIASES.get(s.strip(), s.strip()) for s in value.split(",")}
    unknown = result - FIELDS
    if unknown:
        raise ValueError("unknown diagnostic fields: " + ", ".join(sorted(unknown)))
    return result


# Prefer the innermost project location when reducing traceback detail.
def essential_frames(frames):
    return (
        [next((f for f in reversed(frames) if f.get("scope") == "project"), frames[-1])]
        if frames
        else []
    )


# The mandatory envelope, exception type/message and a failure location stay intact.
def project(event, include=None, exclude=None):
    excluded = exclude or set()
    selected = FIELDS if include is None else include

    def keep(name):
        # Streams is a shorthand for the three pytest capture categories.
        return name not in excluded and (
            name in selected
            or (name in ("stdout", "stderr", "logging") and "streams" in selected)
        )

    if event.get("event") != "failure" or (include is None and not excluded):
        return event
    from .compact import restore_sources

    result = deepcopy(restore_sources(event))

    def prune(error):
        # Keep at least the last known frame even if traceback was excluded.
        frames = error.get("frames", [])
        if not keep("traceback"):
            error["frames"] = essential_frames(frames)
        for frame in error.get("frames", []) + error.get("related_calls", []):
            for name, keys in (
                ("source", ("source", "source_start", "statement")),
                ("arguments", ("arguments_at_entry", "arguments_at_failure")),
                ("locals", ("locals",)),
                ("returns", ("returned", "return_status")),
            ):
                if not keep(name):
                    for key in keys:
                        frame.pop(key, None)
        for name, key in (
            ("mocks", "mock"),
            ("dependencies", "dependencies"),
            ("attribution", "attribution"),
        ):
            if not keep(name):
                error.pop(key, None)
        if not keep("source") and "assertion" in error:
            error["assertion"].pop("expression", None)
        if not keep("fixtures"):
            error.pop("fixtures", None)
        if not keep("parameters"):
            error.pop("parameters", None)
        elif "parameters" in error and not keep("arguments"):
            error["parameters"].pop("values", None)
        if not keep("assertion"):
            error.pop("assertion", None)
        if not keep("related_calls"):
            error.pop("related_calls", None)
            error.pop("call_capture", None)
        for child in error.get("exceptions", []):
            prune(child)
        for relation in ("cause", "context"):
            if not keep("chains"):
                error.pop(relation, None)
            elif relation in error:
                prune(error[relation])

    prune(result["error"])
    for key in ("rerun", "revision", "latency"):
        if not keep(key):
            result.pop(key, None)
    if "streams" in result:

        def stream_kind(section):
            # Pytest supplies captured sections; do not recapture or parse stdout.
            label = section.lower()
            return next(
                (
                    kind
                    for prefix, kind in (
                        ("stdout", "stdout"),
                        ("stderr", "stderr"),
                        ("log", "logging"),
                    )
                    if prefix in label
                ),
                None,
            )

        result["streams"] = [
            s
            for s in result["streams"]
            if "streams" not in excluded
            and (
                keep(stream_kind(s["section"]))
                or (stream_kind(s["section"]) is None and "streams" in selected)
            )
        ]
        if not result["streams"] and (include is not None or excluded):
            result.pop("streams", None)
    return result
