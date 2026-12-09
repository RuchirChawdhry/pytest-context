"""Extract independent failure records for downstream agents."""
import argparse
import json
from .query import events


# Select first, all, or a specific failure family from an existing report.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("first", "failures", "summary"))
    parser.add_argument("--file", default=".pytest-context/report.jsonl")
    parser.add_argument("--fingerprint")
    args = parser.parse_args()
    try:
        for event in events(args.file):
            wanted = "run_end" if args.command == "summary" else "failure"
            if event["event"] != wanted or (args.fingerprint and event.get("fingerprint") != args.fingerprint):
                continue
            print(json.dumps(event, ensure_ascii=True, separators=(",", ":")))
            if args.command == "first":
                break
    except (OSError, ValueError) as exc:
        parser.exit(2, f"pytest-context: {exc}\n")
    return 0
