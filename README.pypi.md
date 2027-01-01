# pytest-context

![pytest-context emblem](https://raw.githubusercontent.com/RuchirChawdhry/pytest-context/main/assets/pytest-context.webp)

**Failure-first pytest diagnostics for humans and coding agents.**

Turn test failures into structured, actionable evidence without parsing enormous terminal logs. pytest-context is an opt-in pytest plugin and query CLI; it preserves pytest's native execution and exit codes. No LLM or external service is involved.

## Install

Requires Python 3.10+ and pytest 9.2 or newer (below 10). Routine CI validates Python 3.13.

    pip install pytest-context

Or in a uv-managed project:

    uv add --dev pytest-context

## Quick start

    pytest --context
    pytest --context --context-file results.jsonl
    pytest-context first --file results.jsonl
    pytest-context failures --file results.jsonl
    pytest-context summary --file results.jsonl

For a compact, lower-overhead report:

    pytest --context --context-verbosity minimal --context-compact

For richer diagnostic evidence, opt into arguments and return capture:

    pytest --context --context-args --context-returns --context-compact

## What you get

- Independent, live JSONL records with test IDs, phases, exceptions, traceback frames, assertion operands and relevant project source.
- Seven formats: JSONL, JSON, CTRF, YAML, TOML, text and Markdown.
- CLI queries for first failure, failures, summaries, groups, stream status and recovery.
- Optional history, inventory, warning and parallel-worker reporting.
- Optional native xdist integration: pip install "pytest-context[parallel]".
- Optional JSON Schema validation: pip install "pytest-context[validation]".

    pytest --context-output jsonl=events.jsonl --context-output markdown=report.md
    pytest-context validate --file events.jsonl

Reports can contain sensitive source, messages and runtime values. Review before sharing; redaction is best-effort.

## Version 0.3.2

Corrects explicit exception-cause handling, stale Windows source snapshots, canonical repair-trial inputs, malformed query-record diagnostics and gallery display paths. This update does not change default diagnostic performance.

[Source and full usage guide](https://github.com/RuchirChawdhry/pytest-context) · [Issues](https://github.com/RuchirChawdhry/pytest-context/issues) · [Releases](https://github.com/RuchirChawdhry/pytest-context/releases) · [MIT license](https://github.com/RuchirChawdhry/pytest-context/blob/main/LICENSE)
