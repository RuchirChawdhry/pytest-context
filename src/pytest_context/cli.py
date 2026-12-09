"""Extract independent failure records for downstream agents."""
import argparse
import json
from .query import events


# Select first, all, or a specific failure family from stdin or an explicit report file.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("first", "failures", "summary"))
    parser.add_argument("--file", default="-", help="Read a report file instead of stdin")
    parser.add_argument("--fingerprint")
    args = parser.parse_args()
    emitted = False
    try:
        for event in events(args.file):
            wanted = "run_end" if args.command == "summary" else "failure"
            if event["event"] != wanted or (args.fingerprint and event.get("fingerprint") != args.fingerprint):
                continue
            if args.command == "first" and emitted:
                continue
            print(json.dumps(event, ensure_ascii=True, separators=(",", ":")), flush=True)
            emitted = True
            # Drain a live producer even after the first match to avoid breaking its pipe.
            if args.command == "first" and args.file != "-":
                break
    except (OSError, ValueError) as exc:
        parser.exit(2, f"pytest-context: {exc}\n")
    return 0
