"""Migrate existing Wiki command examples without replacing unrelated prose."""

import argparse
import re
from pathlib import Path


def rewrite_command(command):
    # Match project-local commands; leave arbitrary package installs alone.
    prefix = re.match(r"^(\s*(?:(?:\$|PS>)\s+)?)", command).group()
    body = command[len(prefix):]
    if re.fullmatch(r"""(?:python(?:3)? -m pip|pip(?:3)?|uv pip) install (?:-e|--editable) (?:"\.\[test\]"|'\.\[test\]'|\.\[test\]|"\."|'\.'|\.)\s*""", body):
        return prefix + "uv sync --extra test"
    if re.match(r"^python(?:3)? -m pytest(?:\s|$)", body):
        return prefix + re.sub(r"^python(?:3)? -m pytest", "uv run pytest", body, count=1)
    if re.match(r"^(?:pytest|pytest-context)(?:\s|$)", body):
        return prefix + "uv run " + body
    if re.match(r"^python(?:3)? benchmarks/run\.py(?:\s|$)", body):
        return prefix + re.sub(r"^python(?:3)?", "uv run python", body, count=1)
    return command


def migrate(text):
    # Limit conversion to shell-like fences, indented code and inline commands.
    fence = None
    lines = []
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^\s*(\x60{3,}|~{3,})\s*([\w+-]*)", line)
        if marker:
            if fence is None:
                fence = (marker[1][0], len(marker[1]), marker[2].lower())
            elif marker[1][0] == fence[0] and len(marker[1]) >= fence[1]:
                fence = None
            lines.append(line)
            continue
        ending = line[len(line.rstrip("\r\n")):]
        body = line.rstrip("\r\n")
        if (fence and fence[2] in ("", "sh", "shell", "bash", "console", "zsh", "powershell", "ps1", "cmd", "text")) or (fence is None and body.startswith(("    ", "\t"))):
            body = rewrite_command(body)
        elif fence is None:
            body = re.sub(r"(?<!\x60)\x60([^\x60\n]+)\x60(?!\x60)", lambda m: chr(96) + (rewrite_command(m[1]) if " " in m[1] else m[1]) + chr(96), body)
        lines.append(body + ending)
    return "".join(lines)


def main():
    # Keep migration idempotent and avoid following symlinks.
    parser = argparse.ArgumentParser()
    parser.add_argument("wiki", type=Path)
    args = parser.parse_args()
    for page in sorted(args.wiki.glob("*.md")):
        if not page.is_file() or page.is_symlink():
            continue
        original = page.read_bytes().decode("utf-8")
        updated = migrate(original)
        if updated != original:
            page.write_bytes(updated.encode("utf-8"))
            print(f"Migrated {page.name}")


if __name__ == "__main__":
    main()
