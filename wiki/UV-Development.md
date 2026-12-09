# Development with uv

[uv](https://docs.astral.sh/uv/) manages the local environment and dependencies. Python 3.10 or newer and pytest >=9.2,<10 are supported. Pytest 8 is no longer supported.

## Quick start

```sh
git clone https://github.com/RuchirChawdhry/pytest-context.git
cd pytest-context
uv sync --extra test
uv run --extra test pytest
```

## Failure-first diagnostics

```sh
uv run pytest --context
uv run pytest --context --context-file results.jsonl
uv run pytest-context first --file results.jsonl
uv run pytest-context failures --file results.jsonl
uv run pytest-context summary --file results.jsonl
```

The default report is a JSONL stream to stdout; request a file explicitly. The plugin preserves pytest's exit status. The synthetic demonstration deliberately fails.

## Report formats

```sh
uv run pytest --context-format json --context-file stdout
uv run pytest --context-format json-ctrf --context-file report.ctrf.json
uv run pytest --context-format yaml --context-file stderr
uv run pytest --context-format jsonl --context-file events.jsonl
uv run pytest --context-format toml --context-file report.toml
uv run pytest --context-format text --context-file stdout
uv run pytest --context-format markdown --context-file report.md
uv run pytest --context-output jsonl=events.jsonl --context-output markdown=stdout
```

JSONL flushes events during execution; other formats finish at session end. The query CLI reads native JSONL. Reports may contain sensitive code and output.

## Task and Just

Install either [Task](https://taskfile.dev/) or [Just](https://just.systems/) for shortcuts.

| Action | Task | Just |
| --- | --- | --- |
| List commands | `task --list` | `just --list` |
| Sync environment | `task install` | `just install` |
| Test | `task test` | `just test` |
| Failing demo | `task demo` | `just demo` |
| Benchmarks | `task benchmark` | `just benchmark` |

The direct benchmark command is `uv run python benchmarks/run.py`.

See the [README](https://github.com/RuchirChawdhry/pytest-context/blob/main/README.md) for plugin options and the [benchmark documentation](https://github.com/RuchirChawdhry/pytest-context/blob/main/benchmarks/README.md) for synthetic scenarios.

This page is maintained at `wiki/UV-Development.md` in the main repository.

See [Report controls and queries](Report-Controls).

## Local validation (Python 3.13)

```sh
uv sync --python 3.13 --extra test
uv run --no-sync pytest -x -q -p no:context
uv run --no-sync python scripts/validate_reporters.py
```

Or run `task validate` / `just validate`. The full integration suite runs with normal pytest, followed by real native pytest and pytest-context reporter runs over the same synthetic corpus and an installed query CLI check. Intentional test failures are validated against expected exit codes, not ignored. Routine CI uses one Python 3.13 job with sequential fail-fast steps. No matrix or redundant legacy Python jobs. Package metadata retains its existing supported Python range; other versions are no longer routinely validated.
