"""Generate an index from actual capture pages, never hypothetical filenames."""

import argparse
from pathlib import Path

from run import CONTEXT_FORMATS, REPORTERS


# Match both single-page and numbered captures and reject missing cases.
def pages(root, reporter, scenario):
    folder = root / reporter
    single = folder / f"{scenario}.png"
    numbered = sorted(folder.glob(f"{scenario}-*.png"))
    if single.is_file() and numbered:
        raise ValueError(f"stale numbered captures for {reporter}/{scenario}")
    found = [single] if single.is_file() else numbered
    if not found:
        raise ValueError(f"missing captures for {reporter}/{scenario}")
    if numbered:
        expected = [
            folder / f"{scenario}-{i:02d}.png" for i in range(1, len(numbered) + 1)
        ]
        if found != expected:
            raise ValueError(f"nonconsecutive pages for {reporter}/{scenario}")
    return [p.relative_to(root).as_posix() for p in found]


# Label the native stream and legacy native-terminal modes without ambiguity.
def label(reporter):
    if reporter in CONTEXT_FORMATS:
        return f"pytest-context ({CONTEXT_FORMATS[reporter][0]} stdout)"
    if reporter == "pytest-context-live":
        return "pytest-context (native terminal + live)"
    return reporter


# Keep links and previews synchronized with the actual captured output.
def render(root, run_url):
    records = [
        (name, pages(root, name, "success"), pages(root, name, "failure"))
        for name in REPORTERS
    ]
    total = sum(len(success) + len(failure) for _, success, failure in records)
    lines = [
        "# Terminal comparison gallery",
        "",
        f"**{total} actual PNGs** across {len(records)} configurations.",
        "Every configuration runs the same four passing tests and nine failed phases.",
        "",
        "## Screenshot index",
        "",
        "| Reporter | Success | Failure | Failure pages |",
        "| --- | --- | --- | ---: |",
    ]
    for name, success, failure in records:
        links = [
            " · ".join(f"[Page {i}]({path})" for i, path in enumerate(group, 1))
            for group in (success, failure)
        ]
        lines.append(f"| {label(name)} | {links[0]} | {links[1]} | {len(failure)} |")
    lines.extend(["", "## Visual comparison", ""])
    for name, success, failure in records:
        lines.extend([f"### {label(name)}", ""])
        for title, group in (("Success", success), ("Failure", failure)):
            lines.extend(
                [f"**{title}**", "", f"![{name} {title.lower()}]({group[0]})", ""]
            )
            if len(group) > 1:
                links = " · ".join(
                    f"[Page {i}]({path})" for i, path in enumerate(group[1:], 2)
                )
                lines.extend([f"Remaining pages: {links}", ""])
    lines.extend(
        [
            "## Methodology",
            "",
            "- Native pytest and competing reporters are unchanged; pytest-context has seven real stdout formats, each simultaneously saved to a file and checked against stdout.",
            "- The default pytest-context row is JSONL; native pytest progress plus immediate live failure messages is a separate row.",
            "- XTerm/Xvfb replays actual captured stdout and stderr at 120 columns. Commands use portable display paths; exact argv, cwd, exit codes and versions are in the raw artifacts.",
            "- Long lines and reports are paginated for display; raw report files and transcripts are unchanged. Separate stdout/stderr streams do not establish live interleaving or latency.",
            f"- [CI run and raw artifacts]({run_url})",
            "",
            "## Reproduce",
            "",
            "On Linux with uv, XTerm, Xvfb, xauth, xdotool, ImageMagick and DejaVu fonts:",
            "",
            "```bash",
            "uv run --no-project --python 3.13 python benchmarks/run.py --scenario success --scenario failure --color yes",
            "xvfb-run -a -s '-screen 0 1920x2400x24' uv run --no-project --python 3.13 python benchmarks/capture_terminal.py --results benchmarks/results --out screenshots/baseline",
            "uv run --no-project --python 3.13 python benchmarks/gallery.py --out screenshots/baseline --run-url LOCAL",
            "```",
            "",
            "See [benchmark documentation](../../benchmarks/README.md) and the [capture workflow](../../.github/workflows/terminal-captures.yml).",
            "Screenshot page counts indicate visual presentation only, not diagnostic completeness or token efficiency.",
            "",
        ]
    )
    return "\n".join(lines)


# Generate the gallery only when every expected configuration is present.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()
    (args.out / "README.md").write_text(
        render(args.out, args.run_url), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
