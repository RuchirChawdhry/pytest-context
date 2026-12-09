"""Inspect, recover and optionally validate complete JSONL records."""

import json
import sys
from contextlib import nullcontext
from importlib.resources import files

from .renderers.jsonl import write_event


# Use the published JSON Schema rather than implementing a second validator.
def validator():
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("schema validation requires the validation extra") from exc
    schema = json.loads(
        files("pytest_context")
        .joinpath("event.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


# Reject non-JSON numeric literals accepted by Python's permissive decoder.
def invalid_constant(value):
    raise ValueError("invalid JSON constant: " + value)


# Never guess or repair a malformed complete JSON record; report its line number.
def scan(path, emit=None, check=None):
    result = {"records": 0, "complete": False, "partial_line": False, "errors": []}
    run_id = None
    last = 0
    ended = False

    def problem(line, message):
        if len(result["errors"]) < 16:
            result["errors"].append({"line": line, "message": message})

    with (
        nullcontext(sys.stdin) if path == "-" else open(path, encoding="utf-8")
    ) as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.endswith("\n"):
                result["partial_line"] = True
                break
            try:
                event = json.loads(line, parse_constant=invalid_constant)
            except ValueError:
                problem(line_number, "invalid JSON event")
                continue
            if not isinstance(event, dict):
                problem(line_number, "event is not an object")
                continue
            if check is not None:
                error = next(check.iter_errors(event), None)
                if error is not None:
                    problem(
                        line_number,
                        "schema validation failed at "
                        + "/".join(map(str, error.absolute_path)),
                    )
                    continue
            if result["records"] == 0:
                run_id = event.get("run_id")
                if event.get("event") != "run_start":
                    problem(line_number, "missing run_start")
            elif event.get("event") == "run_start":
                problem(line_number, "duplicate run_start")
            seq = event.get("seq")
            if (
                not isinstance(run_id, str)
                or event.get("run_id") != run_id
                or type(seq) is not int
                or seq != last + 1
            ):
                problem(line_number, "run identity or sequence discontinuity")
            if ended:
                problem(line_number, "event after run_end")
            if type(seq) is int:
                last = seq
            ended = event.get("event") == "run_end"
            result["records"] += 1
            if emit is not None:
                emit(event)
    result["run_id"] = run_id
    result["complete"] = ended and not result["partial_line"] and not result["errors"]
    return result


# Recover writes independent complete events; status and validation write a summary.
def stream_command(command, path):
    result = scan(
        path,
        emit=(lambda event: write_event(sys.stdout, event))
        if command == "recover"
        else None,
        check=validator() if command == "validate" else None,
    )
    write_event(sys.stderr if command == "recover" else sys.stdout, result)
    if result["errors"]:
        return 2
    return 0 if result["complete"] or command == "recover" else 1
