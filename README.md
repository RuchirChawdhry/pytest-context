# pytest-context

Agent-friendly, failure-first pytest diagnostics.

## Phase 0: reporter baseline

Before building the plugin, compare real pytest reporting plugins against identical synthetic success and failure cases.

See [the comparison harness](benchmarks/README.md) and [screenshot conventions](screenshots/baseline/README.md).

    python benchmarks/run.py

The synthetic failures are intentional. This repository does not yet implement the pytest-context plugin.
