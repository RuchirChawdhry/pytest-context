# pytest-context

Failure-first, agent-friendly pytest diagnostics. No inference or additional runtime dependencies beyond pytest.

## Install and run

    python -m pip install -e .
    pytest --context --context-live --tb=no
    pytest-context first
    pytest-context failures
    pytest-context summary

The plugin is inactive without --context. The default artifact is .pytest-context/report.jsonl; override it with --context-file PATH. Each failure event is flushed immediately, carries a run ID and sequence, and contains its test ID, phase, exception, relevant traceback frames, function source and captured output. Passing tests only contribute to the final summary. Fingerprints group repeated failures without discarding them. Pytest's native exit codes are retained.

--context-live adds compact immediate terminal messages; --tb=no suppresses the duplicate native traceback. --context-no-source and --context-no-streams suppress those fields. --context-locals opts in to scalar local values. --context-max-chars limits individual text fields (default 4000). Do not share report artifacts without review: source, messages, local values and output may contain secrets. Capture depends on pytest capture settings; -s disables normal stdout capture. Serial pytest only; use -n0 when xdist is installed.

## Development

    python -m pytest
    python benchmarks/run.py

The existing [reporter comparison harness](benchmarks/README.md) includes deliberately failing synthetic cases. Do not fix those failures. See [screenshot conventions](screenshots/baseline/README.md).

Initial scope: JSONL, compact live output, first/all failure query CLI and summary. Structured operands, JSON/CTRF, historical delta, parallel execution, robust redaction and measured token budgets are future work.
