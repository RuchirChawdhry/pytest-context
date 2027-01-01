"""Capture actual reporter transcripts in an X11 terminal, without mockups."""

import argparse
import json
import math
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
COLS = 120
MAX_ROWS = 100


# Measure wrapped terminal rows at the fixed capture width.
def visual_rows(line):
    return max(1, math.ceil(len(ANSI.sub("", line).expandtabs(8)) / COLS))


# Split oversized logical lines at visual wrap boundaries, never inside ANSI CSI.
# Raw output stays untouched; the inserted boundaries only affect terminal replay.
def split_long_line(line):
    capacity = (MAX_ROWS - 4) * COLS
    pieces, current, width = [], [], 0
    for part in re.split(r"(\x1b\[[0-?]*[ -/]*[@-~])", line):
        if ANSI.fullmatch(part):
            current.append(part)
            continue
        for char in part:
            size = 8 - width % 8 if char == "\t" else 1
            if width + size > capacity:
                pieces.append("".join(current))
                current, width = [], 0
            current.append(char)
            width += size
    if current or not pieces:
        pieces.append("".join(current))
    return pieces


# Preserve all visual rows, including a single JSONL record longer than a page.
def paginate(lines):
    pages, page, rows = [], [], 0
    for line in (piece for original in lines for piece in split_long_line(original)):
        n = visual_rows(line)
        if page and rows + n > MAX_ROWS - 4:
            pages.append(page)
            page, rows = [], 0
        page.append(line)
        rows += n
    if page:
        pages.append(page)
    return pages


# Replay an unchanged page in an actual X11 terminal and capture its window.
def capture(text, target, rows, title):
    with tempfile.TemporaryDirectory() as temp:
        transcript = Path(temp) / "transcript.txt"
        transcript.write_bytes(text.encode("utf-8"))
        terminal = subprocess.Popen(
            [
                "xterm",
                "-hold",
                "-title",
                title,
                "-geometry",
                f"{COLS}x{rows}+0+0",
                "-fa",
                "DejaVu Sans Mono",
                "-fs",
                "11",
                "-bg",
                "#111827",
                "-fg",
                "#e5e7eb",
                "-xrm",
                "XTerm*utf8: 1",
                "-xrm",
                "XTerm*scrollBar: false",
                "-xrm",
                "XTerm*color1: #f87171",
                "-xrm",
                "XTerm*color2: #4ade80",
                "-xrm",
                "XTerm*color3: #fbbf24",
                "-xrm",
                "XTerm*color4: #60a5fa",
                "-xrm",
                "XTerm*color5: #c084fc",
                "-xrm",
                "XTerm*color6: #67e8f9",
                "-e",
                "cat",
                str(transcript),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            window = subprocess.check_output(
                [
                    "xdotool",
                    "search",
                    "--sync",
                    "--onlyvisible",
                    "--name",
                    "^" + title + "$",
                ],
                text=True,
                timeout=15,
            ).splitlines()[0]
            time.sleep(0.6)
            subprocess.run(
                ["import", "-window", window, str(target)], check=True, timeout=20
            )
        finally:
            terminal.terminate()
            terminal.wait(timeout=10)


# Display a portable equivalent invocation; exact argv and cwd live in run.json.
def display_command(record, source):
    command = record["command"]
    cwd = Path(record.get("cwd", source / "suite"))
    args = ["python", *command[1:]]
    for i, arg in enumerate(args):
        prefix, sep, tail = arg.rpartition("=")
        candidate = tail if sep else arg
        if Path(candidate).is_absolute():
            relative = Path(os.path.relpath(candidate, cwd)).as_posix()
            args[i] = prefix + sep + relative if sep else relative
    return shlex.join(args)


# Capture success and failure independently; missing cases are not successful runs.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = json.loads((args.results / "summary.json").read_text())
    captured = 0
    for record in records:
        if (
            record.get("scenario") not in ("success", "failure")
            or record["status"] != "ok"
        ):
            continue
        reporter, scenario = record["reporter"], record["scenario"]
        source = args.results / reporter / scenario
        target = args.out / reporter
        target.mkdir(parents=True, exist_ok=True)
        stdout = (source / "stdout.txt").read_bytes().decode("utf-8", errors="replace")
        stderr = (source / "stderr.txt").read_bytes().decode("utf-8", errors="replace")
        # Shorten paths only in the displayed invocation, never in report output.
        # Separate stdout/stderr streams cannot reconstruct their interleaving.
        command = display_command(record, source)
        lines = (
            "$ "
            + command
            + "\n"
            + stdout
            + ("\n[stderr]\n" + stderr if stderr else "")
            + f"\n[exit {record['exit']}]\n"
        ).splitlines()
        pages = paginate(lines)
        for i, page in enumerate(pages, 1):
            suffix = "" if len(pages) == 1 else f"-{i:02d}"
            title = f"{reporter}-{scenario}-{i}"
            content = "\n".join(page) + "\x1b[0m\n"
            rows = max(12, min(MAX_ROWS, sum(map(visual_rows, page)) + 3))
            capture(content, target / f"{scenario}{suffix}.png", rows, title)
        captured += 1
        print(f"captured {reporter}/{scenario}: {len(pages)} PNG(s)", flush=True)
    if captured != 2 * len({r["reporter"] for r in records}):
        raise SystemExit("not all requested success/failure runs produced captures")


if __name__ == "__main__":
    main()
