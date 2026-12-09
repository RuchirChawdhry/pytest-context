"""Optional within-event deduplication for independent JSONL consumers."""

from copy import deepcopy

from .budget import event_bytes


# Traverse only known diagnostic records; arbitrary captured values are not schema.
def errors(error):
    yield error
    for key in ("cause", "context"):
        if isinstance(error.get(key), dict):
            yield from errors(error[key])
    for child in error.get("exceptions", []):
        yield from errors(child)


# Enumerate source-bearing evidence in stable order.
def source_records(error):
    for record in errors(error):
        yield from record.get("frames", [])
        yield from record.get("related_calls", [])


# Resolve within-event source references before a projection can discard their target.
def restore_sources(event):
    if not event.get("compact"):
        return event
    event = deepcopy(event)
    records = list(source_records(event["error"]))
    sources = {
        record["source_id"]: (record["source"], record["source_start"])
        for record in records
        if "source_id" in record and "source" in record
    }
    for record in records:
        if record.get("source_ref") in sources:
            record["source"], record["source_start"] = sources[record["source_ref"]]
        record.pop("source_ref", None)
        record.pop("source_id", None)
    return event


# Retain original fields for legacy renderers; each compact record is independent.
def compact_event(event):
    if event.get("event") != "failure" or event.get("compact"):
        return event
    result = deepcopy(event)
    sources = {}
    source_count = 0
    for record in source_records(result["error"]):
        if "source" not in record or "source_start" not in record:
            continue
        key = (record.get("file"), record["source_start"], record["source"])
        if key in sources:
            first = sources[key]
            if "source_id" not in first:
                source_count += 1
                first["source_id"] = "s" + str(source_count)
            record["source_ref"] = first["source_id"]
            record.pop("source")
            record.pop("source_start")
        else:
            sources[key] = record
    for error in errors(result["error"]):
        assertion = error.get("assertion")
        if assertion and assertion.get("explanation") == error.get("message"):
            assertion.pop("explanation", None)
        for key in ("related_calls", "notes"):
            if error.get(key) == []:
                error.pop(key)
    if result.get("streams") == []:
        result.pop("streams")

    def normalize(value):
        # Only omit a repr that exactly matches the retained scalar's Python repr.
        if isinstance(value, dict):
            if (
                set(value) == {"type", "repr", "value"}
                and type(value["value"]) in (str, bool, int, float)
                and value["type"] == type(value["value"]).__name__
                and value["repr"] == repr(value["value"])
            ):
                value.pop("repr")
            for child in value.values():
                normalize(child)
        elif isinstance(value, list):
            for child in value:
                normalize(child)

    normalize(result["error"])
    result["compact"] = True
    return result if event_bytes(result) < event_bytes(event) else event
