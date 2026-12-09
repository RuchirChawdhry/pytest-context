"""Query stored diagnostic events without invoking pytest."""

import argparse
import sys

from .processors.fields import parse_fields
from .query import events, select
from .renderers import RENDERERS
from .renderers.jsonl import write_event


# JSONL is streaming; document formats buffer only the selected records.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=(
            "first",
            "failures",
            "errors",
            "unique",
            "status",
            "recover",
            "validate",
            "summary",
            "groups",
            "new",
            "persistent",
            "resolved",
            "changed",
            "not_run",
        ),
    )
    parser.add_argument(
        "--file", default="-", help="Read a report file instead of stdin"
    )
    parser.add_argument("--fingerprint")
    parser.add_argument(
        "--group-by",
        choices=("fingerprint", "source", "production"),
        default="fingerprint",
    )
    parser.add_argument("--type", dest="exception")
    parser.add_argument("--path", help="Exact project-relative path or glob")
    parser.add_argument("--phase", choices=("setup", "call", "teardown", "collection"))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--fields")
    parser.add_argument(
        "--format", choices=("jsonl", "json", "yaml", "toml"), default="jsonl"
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    if args.command not in ("first", "failures", "errors", "unique") and any(
        (args.fingerprint, args.exception, args.path, args.phase, args.fields)
    ):
        parser.error("evidence filters require first, failures or errors")
    if args.group_by != "fingerprint" and args.command != "unique":
        parser.error("--group-by requires unique")
    if args.command in ("status", "recover", "validate") and (
        args.format != "jsonl" or args.limit is not None
    ):
        parser.error("stream inspection requires JSONL without --limit")
    try:
        if args.command in ("status", "recover", "validate"):
            from .protocol import stream_command

            return stream_command(args.command, args.file)
        source = events(args.file)
        records = select(
            source,
            args.command,
            fingerprint=args.fingerprint,
            exception=args.exception,
            path=args.path,
            phase=args.phase,
            limit=args.limit,
            fields=parse_fields(args.fields),
            group_by=args.group_by,
        )
        if args.format == "jsonl":
            for record in records:
                write_event(sys.stdout, record)
        else:
            sys.stdout.write(
                RENDERERS[args.format]({"schema": 1, "records": list(records)})
            )
            sys.stdout.flush()
        # Drain a live producer after first/limit so pytest can finish its run.
        if args.file == "-":
            for _ in source:
                pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"pytest-context: {exc}\n")
    return 0
