"""Capture actual reporter transcripts in an X11 terminal, without mockups."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
COLS = 120
MAX_ROWS = 100


def visual_rows(line):
    return max(1, math.ceil(len(ANSI.sub("", line).expandtabs(8)) / COLS))


def paginate(lines):
    pages, page, rows = [], [], 0
    for line in lines:
        n = visual_rows(line)
        if page and rows + n > MAX_ROWS - 4:
            pages.append(page)
            page, rows = [], 0
        page.append(line)
        rows += n
    if page:
        pages.append(page)
    return pages


def capture(text, target, rows, title):
    with tempfile.TemporaryDirectory() as temp:
        transcript = Path(temp) / "transcript.txt"
        transcript.write_bytes(text.encode("utf-8"))
        terminal = subprocess.Popen([
            "xterm", "-hold", "-title", title, "-geometry", f"{COLS}x{rows}+0+0",
            "-fa", "DejaVu Sans Mono", "-fs", "11", "-bg", "#111827", "-fg", "#e5e7eb",
            "-xrm", "XTerm*utf8: 1", "-xrm", "XTerm*scrollBar: false",
            "-xrm", "XTerm*color1: #f87171", "-xrm", "XTerm*color2: #4ade80",
            "-xrm", "XTerm*color3: #fbbf24", "-xrm", "XTerm*color4: #60a5fa",
            "-xrm", "XTerm*color5: #c084fc", "-xrm", "XTerm*color6: #67e8f9",
            "-e", "cat", str(transcript)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            window = subprocess.check_output(
                ["xdotool", "search", "--sync", "--onlyvisible", "--name", "^" + title + "$"],
                text=True, timeout=15
            ).splitlines()[0]
            time.sleep(0.6)
            subprocess.run(["import", "-window", window, str(target)], check=True, timeout=20)
        finally:
            terminal.terminate()
            terminal.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = json.loads((args.results / "summary.json").read_text())
    captured = 0
    for record in records:
        if record.get("scenario") not in ("success", "failure") or record["status"] != "ok":
            continue
        reporter, scenario = record["reporter"], record["scenario"]
        source = args.results / reporter / scenario
        target = args.out / reporter
        target.mkdir(parents=True, exist_ok=True)
        stdout = (source / "stdout.txt").read_bytes().decode("utf-8", errors="replace")
        stderr = (source / "stderr.txt").read_bytes().decode("utf-8", errors="replace")
        # Display the exact argv from the run, then its unedited output.
        # Separate stdout/stderr streams cannot reconstruct their interleaving.
        command = shlex.join(record["command"])
        lines = ("$ " + command + "\n" + stdout
                 + ("\n[stderr]\n" + stderr if stderr else "")
                 + f"\n[exit {record['exit']}]\n").splitlines()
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
