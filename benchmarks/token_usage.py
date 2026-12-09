"""Measure diagnostic bytes and optional real tokenizer counts for JSONL reports."""

import argparse
import json
from pathlib import Path


# Count original lines, including escaped content and the line terminator.
def measure(path, encoding=None):
    result = {"path": str(path), "bytes": 0, "failures": 0, "failure_bytes": 0}
    if encoding:
        result.update(tokens=0, failure_tokens=0, tokenizer=encoding.name)
    with path.open("rb") as handle:
        for raw in handle:
            event = json.loads(raw)
            failure = event.get("event") == "failure"
            result["bytes"] += len(raw)
            if failure:
                result["failures"] += 1
                result["failure_bytes"] += len(raw)
            if encoding:
                count = len(encoding.encode(raw.decode("utf-8"), disallowed_special=()))
                result["tokens"] += count
                if failure:
                    result["failure_tokens"] += count
    if result["failures"]:
        result["bytes_per_failure"] = result["failure_bytes"] / result["failures"]
        if encoding:
            result["tokens_per_failure"] = result["failure_tokens"] / result["failures"]
    return result


# Without an explicit tokenizer, report bytes only, not invented token counts.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--encoding")
    args = parser.parse_args()
    encoding = None
    if args.encoding:
        try:
            import tiktoken
        except ImportError:
            parser.error("--encoding requires the tokens extra")
        encoding = tiktoken.get_encoding(args.encoding)
    for path in args.reports:
        print(json.dumps(measure(path, encoding), separators=(",", ":")))


if __name__ == "__main__":
    main()
