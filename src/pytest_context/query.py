"""Read reports incrementally without loading passing tests or the whole file."""

import sys
from contextlib import nullcontext

from .protocol import decode_event


# Yield complete records, allowing readers to handle an interrupted final write.
def events(path="-"):
    with (
        nullcontext(sys.stdin) if path == "-" else open(path, encoding="utf-8")
    ) as handle:
        for number, line in enumerate(handle, 1):
            if not line.endswith("\n"):
                break
            try:
                yield decode_event(line)
            except ValueError as exc:
                raise ValueError(f"line {number}: {exc}") from exc


# Filter existing evidence; no pytest invocation, collection or test selection.
def paths(error):
    for frame in error.get("frames", []) + error.get("related_calls", []):
        if "file" in frame:
            yield frame["file"]
    for child in error.get("exceptions", []):
        yield from paths(child)
    for relation in ("cause", "context"):
        if relation in error:
            yield from paths(error[relation])


# Stream matching events; historical commands return identities from the final summary.
def select(
    records,
    command,
    *,
    fingerprint=None,
    exception=None,
    path=None,
    phase=None,
    limit=None,
    fields=None,
    group_by="fingerprint",
):
    from fnmatch import fnmatchcase

    from .processors.fields import project

    count = 0
    seen = set()
    if limit == 0:
        return
    for event in records:
        if command in ("first", "failures", "errors", "unique"):
            if event.get("event") != "failure":
                continue
            if fingerprint and fingerprint not in (
                event.get("fingerprint"),
                event.get("source_fingerprint"),
            ):
                continue
            if exception and event["error"]["type"] != exception:
                continue
            if phase and event["phase"] != phase:
                continue
            if path and not any(fnmatchcase(p, path) for p in paths(event["error"])):
                continue
            if command == "unique":
                group = (
                    event.get("source_fingerprint")
                    if group_by == "source"
                    else event.get("fingerprint")
                )
                if group_by == "production":
                    origin = event["error"].get("attribution", {})
                    if origin.get("basis") == "production_traceback":
                        target = origin
                    elif (
                        origin.get("basis") == "observed_direct_calls"
                        and len(origin.get("candidates", [])) == 1
                    ):
                        target = origin["candidates"][0]
                    else:
                        target = {}
                    group = (
                        ("production", target["file"], target["function"])
                        if "file" in target and "function" in target
                        else event.get("fingerprint")
                    )
                group = (
                    group
                    or event.get("fingerprint")
                    or (event.get("nodeid"), event.get("phase"))
                )
                key = (event.get("run_id"), group)
                if key in seen:
                    continue
                seen.add(key)
            yield project(event, fields)
            count += 1
            if command == "first" or (limit is not None and count >= limit):
                return
        elif event.get("event") == "run_end":
            if command == "summary":
                yield event
            elif command == "groups":
                yield {
                    "groups": event.get("groups", {}),
                    "source_groups": event.get("source_groups", {}),
                }
            else:
                if "delta" not in event:
                    raise ValueError(
                        "report has no failure history; use --context-history during the run"
                    )
                yield from event["delta"].get(command, [])[:limit]
            return
    if command not in ("first", "failures", "errors", "unique"):
        raise ValueError("report has no completed run summary")
