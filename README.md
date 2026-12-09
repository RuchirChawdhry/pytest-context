# pytest-context

Failure-first, agent-friendly pytest diagnostics. No inference; native serializers for YAML and TOML.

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

## Report formats and destinations

Seven formats: json, json-ctrf (alias ctrf), yaml (yml), jsonl, toml, text (txt), markdown (md).

    pytest --context-format json --context-file stdout
    pytest --context-format yaml --context-file stderr
    pytest --context-format toml --context-file report.toml
    pytest --context-output jsonl=events.jsonl --context-output markdown=stdout

Output flags implicitly enable the plugin. Without a destination, reports use .pytest-context/report.<extension>. Repeat --context-output FORMAT=DEST for multiple destinations. Do not mix it with --context-format/--context-file. Stream destinations suppress native pytest terminal reporting and require captured output (not -s or tee-sys). Third-party plugins writing directly to streams may still interfere. JSONL flushes during execution; all other formats finish at session end. Existing query CLI reads native JSONL only. CTRF includes all completed test outcomes and puts collection failures and detailed native evidence in namespaced extra fields.

## Scope

Historical delta, parallel execution and stronger redaction remain future work. General benchmarks cover elapsed time, memory, report size and correctness. Agent orchestration/integration and comparative token-efficiency benchmarking are explicitly out of scope. Existing baseline comparisons are retained as development fixtures, not a token-efficiency project.

## Structured assertions

Rewritten assertions capture the actual comparison operator and left/right operands from pytest's assertion explanation hook. Native scalar values, bounded safe representations, selected dictionary and sequence differences, and pytest's original explanation are included in error.assertion. Left/right reflect source operand order; actual/expected are not inferred. Custom objects are opaque and unrewritten/explicit AssertionError falls back to its original message. No assertion expression is reevaluated. Compound assertions may supply multiple observed comparisons; not every comparison is necessarily independently false. The collector uses the pytest rewrite call site to associate evidence with the terminal assertion frame and falls back if unavailable. Source and values remain potentially sensitive.
