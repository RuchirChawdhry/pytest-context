# pytest-context

<p align="center">
  <a href="assets/pytest-context.webp">
    <img src="assets/pytest-context.webp" alt="pytest-context emblem — geometric stained-glass test diagnostics" width="360" />
  </a>
</p>

Failure-first, agent-friendly pytest diagnostics. No inference; native serializers for YAML and TOML.

## Install and run

[uv](https://docs.astral.sh/uv/) is the package and environment manager for this project. Python 3.10 or newer and pytest 9.2 or newer (below 10) are required. Pytest 8 is no longer supported.

```sh
git clone https://github.com/RuchirChawdhry/pytest-context.git
cd pytest-context
uv sync --extra test
uv run pytest --context
uv run pytest --context | uv run pytest-context first
uv run pytest --context | uv run pytest-context failures
uv run pytest --context --context-file results.jsonl
uv run pytest-context first --file results.jsonl
uv run pytest-context failures --file results.jsonl
uv run pytest-context summary --file results.jsonl
```

`uv sync` creates the local virtual environment and installs the project in editable mode. Use `uv run` to execute commands without manually activating the environment.

The plugin is inactive without --context. The default is a live JSONL stream to stdout; no report file is created unless explicitly requested with --context-file PATH or --context-output FORMAT=PATH. Each failure event is flushed immediately, carries a run ID and sequence, and contains its test ID, phase, exception, relevant traceback frames, function source and captured output. Passing tests only contribute to the final summary. Fingerprints group repeated failures without discarding them. Pytest's native exit codes are retained.

--context-live requires an explicit file destination and adds compact immediate terminal messages; --tb=no suppresses the duplicate native traceback. --context-no-source and --context-no-streams suppress those fields. --context-locals opts in to scalar local values. --context-max-chars limits individual text fields (default 4000). Do not share report artifacts without review: source, messages, local values and output may contain secrets. Capture depends on pytest capture settings; -s disables normal stdout capture. Parallel execution is supported with the optional parallel extra (pytest-xdist).

## Development

```sh
uv sync --extra test
uv run pytest
uv run python benchmarks/run.py
```

Both [Task](https://taskfile.dev/) and [Just](https://just.systems/) provide matching `install`, `test`, `demo` and `benchmark` commands. Run `task --list` or `just --list` to see them. The demo intentionally fails.

See the [Wiki development guide](https://github.com/RuchirChawdhry/pytest-context/wiki/UV-Development) for usage examples.

The existing [reporter comparison harness](benchmarks/README.md) includes deliberately failing synthetic cases. Do not fix those failures. See the [terminal screenshot gallery](screenshots/baseline/README.md) for native stdout formats and the separate live/file mode.

## Report formats and destinations

Seven formats: json, json-ctrf (alias ctrf), yaml (yml), jsonl, toml, text (txt), markdown (md). Successful text reports are one concise `PASS` line with counts and elapsed time; failure reports retain the detailed evidence.

    uv run pytest --context
    uv run pytest --context-format json
    uv run pytest --context-file events.jsonl
    uv run pytest --context-output jsonl=stdout --context-output json=report.json
    uv run pytest --context-format yaml --context-file stderr
    uv run pytest --context-format toml --context-file report.toml
    uv run pytest --context-output jsonl=events.jsonl --context-output markdown=stdout

Output flags implicitly enable the plugin. Without a destination, reports go to stdout; `-` is an alias for stdout. Explicit file destinations replace stdout unless a separate stdout output is requested. Repeat --context-output FORMAT=DEST for multiple destinations. Do not mix it with --context-format/--context-file. Stream destinations suppress native pytest terminal reporting and require captured output (not -s or tee-sys). Third-party plugins writing directly to streams may still interfere. JSONL flushes during execution; all other formats finish at session end. The query CLI reads native JSONL from stdin by default; use --file PATH for saved reports. The `first` command flushes its first match immediately and drains stdin until the producer finishes. When piping, use your shell’s pipeline status handling to retain pytest’s exit code (e.g. `set -o pipefail` in Bash). CTRF includes all completed test outcomes and puts collection failures and detailed native evidence in namespaced extra fields.

## Scope

Additional outcome/schema validation and stronger secret-detection coverage remain future work. General benchmarks cover elapsed time, memory, report size and correctness. Agent orchestration/integration and comparative token-efficiency benchmarking are explicitly out of scope. Existing baseline comparisons are retained as development fixtures, not a token-efficiency project.

## Structured assertions

Rewritten assertions capture the actual comparison operator and left/right operands from pytest's assertion explanation hook. Native scalar values, bounded safe representations, selected dictionary and sequence differences, and pytest's original explanation are included in error.assertion. Left/right reflect source operand order; actual/expected are not inferred. Custom objects are opaque and unrewritten/explicit AssertionError falls back to its original message. No assertion expression is reevaluated. Compound assertions may supply multiple observed comparisons; not every comparison is necessarily independently false. The collector uses the pytest rewrite call site to associate evidence with the terminal assertion frame and falls back if unavailable. Source and values remain potentially sensitive.


## v0.2 diagnostic options

```sh
uv run pytest --context --context-args
uv run pytest --context --context-verbosity minimal
uv run pytest --context --context-verbosity full
uv run pytest --context --context-history .pytest-context/history.json
uv sync --extra parallel
uv run pytest -n 2 --context-output jsonl=stdout
```

- Standard reports include up to eight distinct observed project functions, prioritizing direct test calls, including functions that returned before an assertion failed. The call-phase observer is bounded and uses Python's current-thread profiling facility inside pytest's native execution hook. It does not reexecute functions, replace an existing profiler, observe background threads, or identify a definitive causal function. No-source disables it unless arguments were requested.
- Arguments are opt-in. Entry snapshots are available for observed calls, and failure-time snapshots for visible project traceback frames. Custom objects are opaque, and sensitive argument names receive basic redaction. Source, assertion operands, output and node IDs can still contain secrets.
- Minimal omits source/streams and keeps one traceback frame; standard retains up to eight and full up to 24. Per-field limits are 800/4000/16000 characters respectively unless explicitly overridden. Full does not enable sensitive arguments/locals.
- Source groups use the terminal visible project location, exception type and phase, independently of the test-family fingerprint. All failures remain independent.
- Optional history stores only failure identities and compares with the previous baseline. A previous failure is resolved only when the same phase passes; unrun/skipped entries remain unresolved. A different fingerprint in a failed phase is classified as changed (and the new fingerprint as new). Aborted runs do not replace the baseline; use a separate history file for concurrent invocations.
- With xdist, workers enrich native pytest reports and the controller owns output, sequencing, summary and history. JSONL ordering reflects controller arrival order. Use the same plugin environment on all workers.


Runtime overhead: see [benchmark instructions](benchmarks/README.md#native-pytest-overhead). CI publishes measurements for pytest 9 after compatibility checks pass.

## Report controls and queries

```sh
uv run pytest --context --context-include assertion,source,related_calls
uv run pytest --context --context-exclude stdout,stderr,locals
uv run pytest --context --context-max-event-bytes 8000 --context-redact
uv run pytest-context failures --file results.jsonl --type TypeError --limit 3
uv run pytest-context failures --file results.jsonl --fields assertion,source --format yaml
```

Use native pytest options for execution, selection, capture and terminal output. Named report profiles in `[tool.pytest-context.profiles.NAME]` are activated with `--context-profile NAME`. Use pytest's existing `addopts` for ordinary defaults. The event budget measures compact JSONL bytes, records truncation and never drops failures; mandatory identity can exceed an impossible cap. Redaction is best-effort and does not sanitize native pytest output, node IDs or history identities. See the [report controls guide](https://github.com/RuchirChawdhry/pytest-context/wiki/Report-Controls).


## Native pytest 9 configuration and subtests

Use pytest's typed config settings in `pyproject.toml`:

```toml
[tool.pytest]
minversion = "9.2"
context_enabled = true
context_verbosity = "standard"
context_max_chars = 4000
context_exclude = ["locals"]
```

The same keys work in `pytest.toml` under `[pytest]` and via pytest's native `-o` overrides. All existing report-default keys are registered with the `context_` prefix (hyphens become underscores). Precedence: legacy report defaults, native pytest settings, selected named profile, then CLI/addopts. Defaults remain opt-in unless `context_enabled = true` or an explicit reporting request activates them.

Pytest's built-in `subtests` fixture and `unittest.TestCase.subTest()` produce independent failure records. Each includes a `subtest` object (ID, parameters and optional message), while parent test counts remain separate; completed reports expose separate subtest counts. Native pytest determines execution and exit codes. History matches subtest IDs derived from native labels and repeated-label occurrence numbers. Label changes or reordered identical labels can affect matching; arbitrary runtime values may have unstable representations. Subtest reporting is an evolving native pytest API.


## v0.3 — Native pytest intelligence

Python >=3.10 and pytest >=9.2,<10. Existing execution, collection, capture, status, cache and distributed scheduling remain pytest's responsibility.

- Failure events include bounded nested exception groups and notes, collected parameter IDs/names, requested fixtures and observed failing fixture definitions. Parameter values require `--context-args`; use `--context-exclude parameters,fixtures` to omit these fields. Cached fixture failures may lack a fresh observed setup record.
- Comparisons involving native `pytest.approx()` include expected/actual operands, explicitly configured tolerances and finite scalar differences. No comparison is rerun. Rich custom values remain opaque; no attempt is made to recreate pytest's tolerance engine.
- Parent outcome totals distinguish expected failures, unexpected passes, strict XPASS and setup/teardown errors. Subtests retain separate totals. Legacy passed/failed/skipped totals remain available.
- `--context-warnings` adds bounded warning details (up to 100) to run_end; counts reflect warnings delivered by pytest before report finalization, not suppressed or late shutdown warnings.
- `--context-cache-history` uses pytest's cache under `pytest-context/history-v1`; do not combine it with `--context-history PATH`. Cache history is cleared by native `--cache-clear`; use file history for an atomic external baseline. Concurrent runs sharing the same cache can race.
- `--context-inventory` emits batches of selected node IDs without collecting again, including `--collect-only`. Serial runs include deselected counts; xdist uses the first worker's reported collection, with mismatch detection left to xdist.
- Native report transport carries a versioned diagnostic envelope; only the controller writes output. Workers must run the same plugin version.

```sh
uv run pytest --context --context-args --context-warnings
uv run pytest --context-cache-history
uv run pytest --collect-only --context-inventory
uv run pytest -n 2 --context-inventory --context-cache-history
```

Native typed settings: `context_warnings = true`, `context_cache_history = true`, `context_inventory = true` under `[tool.pytest]` or `[pytest]` in pytest.toml. Named profiles remain supported. Default output remains failure-first. Existing schema 1 fields are retained, with optional new evidence and inventory events. Reports may expose sensitive IDs and values; redaction is best-effort.

## Agentic stream intelligence

The default remains failure-first JSONL to stdout. Sensitive runtime values and compact schema representation are opt-in.

```bash
uv run pytest --context --context-compact --context-args --context-returns --context-mocks --context-dependencies --context-metrics --context-revision
uv run pytest --context | uv run pytest-context unique
uv run pytest --context | uv run pytest-context unique --group-by source
uv run pytest --context | uv run pytest-context unique --group-by production
uv run pytest-context status --file events.jsonl
uv run pytest-context recover --file interrupted.jsonl > recovered.jsonl
uv run --extra validation pytest-context validate --file events.jsonl
uv run --extra tokens python benchmarks/token_usage.py events.jsonl --encoding o200k_base
```

Compact JSONL removes redundant scalar representations and duplicate assertion explanations only when equivalent. Repeated function source is identified by source_id/source_ref within the same failure event; no previous event is required. Non-JSONL renderers keep their original evidence. Compact output is used only when it is smaller. Field projection restores source references before pruning; event budgets are enforced before compaction.

Return snapshots distinguish normal synchronous returns, ambiguous exceptional exits and suspending functions. They are limited to the observed call phase and thread. Mock evidence uses native unittest.mock assertion frames; keyword names are subject to redaction, but positional values and messages may contain secrets. Static dependencies are bounded local Python import hints; attribution identifies observed origins/candidates, not proven root causes. Rerun argv targets a node ID (subtests rerun their parent); execute from the original project with equivalent environment and options. Git revision identifies HEAD and dirty state at session start, not exact uncommitted file contents. Metrics report controller processing before budgeting and aggregate write/flush duration, not consumer latency.

The packaged [JSON Schema](src/pytest_context/event.schema.json) is a Draft 2020-12 shared v1 envelope. Validate checks complete streams, status reports completeness and sequence gaps, and recover emits complete parsed records without fabricating missing data. Recovery prints status to stderr. Status/validate exit 1 on incomplete streams and 2 on malformed or inconsistent records; recover exits 2 on malformed/inconsistent records. See [protocol design](docs/adr/0008-agentic-stream-intelligence.md).

`unique` emits the first matching event per group immediately, with no change to the original producer. Production grouping uses an observed production traceback or single direct-call candidate, falling back to the test fingerprint if ambiguous. Groups are not proof of a shared defect. The token benchmark measures actual tokenizer counts only when an encoding is explicitly provided; otherwise it reports exact bytes.

## Agentic effectiveness benchmarks

```bash
uv run --python 3.13 --extra benchmark python benchmarks/agentic_metrics.py --encoding o200k_base
uv run --python 3.13 --extra benchmark python benchmarks/repair_trials.py prepare --out benchmarks/results/trials --repeats 3
```

The reporter harness measures consumer-side first actionable failure, real tokenizer counts, oracle-based evidence completeness, paired runtime and peak RSS overhead, and successful-run stdout size. A separate provider-neutral repair-trial harness measures additional tool calls and first-attempt repair rate from external agent traces and held-out regression tests. It does not invoke an LLM or fabricate outcomes. See [benchmark methodology](benchmarks/README.md) for protocols, limits and commands.

### Historical and parallel scheduling (opt-in)

Install `uv sync --extra parallel`. To build and use native pytest cache history:

```bash
uv run pytest --context-schedule duration -n 2 --dist worksteal
uv run pytest --context --context-schedule failure -n auto --context-adaptive-workers --context-max-workers 4 --dist load
uv run pytest -n 2 --dist loadgroup --context-schedule fixture --context-affinity database --context-worker-stats workers.json
```

Duration mode orders by exponentially smoothed setup + call + teardown time (0.5 weighting). Failure mode orders previously failing tests first, then longer tests; unknown tests are deterministic ties. Native xdist controls dispatch, so this is an ordering heuristic, not a guarantee of exact start order. History is opt-in, stored under pytest's cache, bounded to 20,000 node IDs, and updated only for completed test protocols. Use native `--cache-clear` to reset it. No tests are omitted. Adaptive worker selection uses the last fully completed matching selection, available logical CPUs and the cap; cold start uses up to two workers. An explicit `-n N` is never overridden. It is a heuristic, not a measured optimal count.

Fixture mode uses native loadgroup and respects existing xdist_group marks. Automatically selects a reusable class/module/package fixture or explicitly named higher-scope fixtures; one preferred fixture per test, keyed by scope boundary and parameter index. It does not widen fixture scope, promise all overlapping fixtures share a worker, or group implicit session fixtures. Fixture introspection uses pytest's internal fixture metadata.

`--context-worker-stats PATH` writes an explicit JSON sidecar (no stdout contamination), with per-worker session time, active test protocol time, utilization, number of protocols and process peak RSS/Windows peak working set. Utilization is not CPU utilization; peak values include startup imports and must not be summed as simultaneous memory. Crashed/unavailable workers report missing values. Regular JSONL failure events are unchanged.

Compatibility: pytest 9.2 changed its node ID representation and xdist 3.8 writes the legacy grouping suffix ([upstream issue #15303](https://github.com/pytest-dev/pytest/issues/15303)). Fixture mode repairs only this stale suffix when present; ordinary scheduling is untouched. The compatibility helper is removable when released xdist no longer writes the legacy field.
