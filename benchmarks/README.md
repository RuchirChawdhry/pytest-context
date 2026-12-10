# Reporter comparison baseline

This is an intentionally failing black-box fixture corpus, not the plugin's own unit tests. Run it before implementing pytest-context. No synthetic failure should be "fixed".

## Run

    uv run --no-project --python 3.13 python benchmarks/run.py
    uv run --python 3.13 python benchmarks/run.py --reporter pytest --reporter pytest-context --current-env
    uv run --no-project --python 3.13 python benchmarks/run.py --reporter pytest-receptor --scenario mixed

The default creates one standalone uv project per reporter, with pytest 9.2+ (below 10) and one reporter as declared dependencies. `uv sync` manages each isolated environment and its lockfile. Use Python 3.13 for the default reporter matrix; `--current-env` instead uses the invoking interpreter and its already installed packages. Python's `importlib.metadata` records installed versions without pip. Plugin autoload is disabled and the reporter's pytest11 entry point is explicitly loaded. Installed versions are captured in versions.txt; the generated `uv.lock` is retained alongside each reporter's results and reused on subsequent runs in the same output directory. Fresh CI jobs resolve available releases. Each scenario has a clean copy of the same inputs, a deterministic order, no pytest cache, and color disabled for machine comparison.

| Scenario | Expected pytest exit | Contents |
| --- | --- | --- |
| success | 0 | 4 passes, including parametrization and function stdout |
| failure | 1 | 7 call failures, 1 setup error, 1 teardown error; teardown case has a passing call |
| mixed | 1 | both suites together |
| collection | 2 | deliberate import error |

The harness exits 0 only when all requested runs have the expected pytest exit code and required output files. This is a smoke check, not a full report-fidelity validator. Individual failures are expected; missing plugins, missing reports, timeouts and unexpected exits are not.

## Compare

- Native pytest and native compact output (-q --tb=short).
- pytest-json-ctrf, pytest-json-report, pytest-reportlog.
- pytest-receptor (llm), pytest-agent-digest (terminal and file), pytest-instafail.
- All seven pytest-context formats (native stdout plus identical report file) and separate native pytest + live failure messages.

Record stdout, stderr, the unmodified reports, commands, exit codes, wall time and byte counts. The time includes subprocess startup; it is not a controlled overhead benchmark. Compare terminal output and report payload separately and also the exact input an agent would receive. Assess exception location/type, assertion details, printed production-function output, logging, repeated failures, fixture errors, collection errors, and time to first visible failure. First-failure timing and semantic report checks are not yet automated. General benchmarks focus on runtime, memory, report size and correctness; agentic metrics are measured separately below.

## Screenshots

Capture real terminal output and report files from the runs, not mockups. Use the same terminal width, theme and font; show a shortened equivalent command and keep exact argv and cwd in run metadata. Save PNGs in ../screenshots/baseline/<reporter>/<scenario>.png (relative to this directory). If a report spans multiple screens, number the captures. Raw text is the source of truth; screenshots are visual documentation.

## References

- https://docs.pytest.org/en/stable/how-to/output.html
- https://docs.pytest.org/en/latest/how-to/plugins.html
- https://pypi.org/project/pytest-json-ctrf/
- https://pypi.org/project/pytest-json-report/
- https://github.com/pytest-dev/pytest-reportlog
- https://www.uibcdf.org/pytest-receptor/usage.html
- https://callowayproject.github.io/pytest-agent-digest/reference/options/
- https://pypi.org/project/pytest-instafail/

## Compare the local plugin

    uv run --no-project --python 3.13 python benchmarks/run.py --reporter pytest-context

The runner installs pytest-context from the local checkout, never from PyPI. Use --current-env after editable installation to avoid environment creation. The plugin is evaluated on the same four scenarios. The default `pytest-context` configuration emits real JSONL to stdout and a file. Other configurations are `pytest-context-json`, `pytest-context-ctrf`, `pytest-context-yaml`, `pytest-context-toml`, `pytest-context-text`, and `pytest-context-markdown`. All validate stdout against the saved report. The old native pytest terminal plus immediate failure messages remains available as `pytest-context-live`. The default matrix now has 16 configurations (eight external/native and eight local).


## Native pytest overhead

    uv run --no-sync python benchmarks/overhead.py --tests 100 --repeats 5

Linux only for peak RSS. Compare identical serial workloads with native pytest, the loaded but disabled plugin, minimal, standard, full and argument capture. Run one warmup and five measured rounds in seeded randomized order for passing, 10% failing and 100% failing scenarios. Capture wall time, pytest time, peak RSS, terminal and report sizes; verify report counts. Medians and paired differences use the native run from the same round. CI runs the benchmark on pytest 9 after compatibility tests pass, publishing JSON samples and Markdown summaries. For consumer-side and agentic evidence measurements, use the separate agentic benchmark.

## Agentic reporter metrics

```bash
uv run --python 3.13 --extra benchmark python benchmarks/agentic_metrics.py --tests 100 --repeats 5 --encoding o200k_base --capture-raw
```

This reuses the native overhead workload and resource worker. It measures passing, mixed and failure-heavy suites in randomized paired rounds. Native and loaded-disabled modes retain the terminal reporter; minimal, standard, full, arguments, compact and fixer modes write JSONL to stdout. A consumer thread timestamps each complete line at arrival; an actionable JSONL record has a correct test identity, exception and source location. Native traceback arrival is a separate, non-equivalent measure. The rubric checks observed scalar assertion values, source lines, production calls and return values against a known synthetic oracle (11 equally weighted checks). It is not a general repair-quality score. Missing evidence fails the corresponding rubric check.

Tokens/failure counts actual tokens in each raw JSONL failure line, including its newline, using the named tokenizer. Whole-stream tokens are measured separately, not assumed additive. Omit --encoding for byte-only results (token fields are null). Tokenizer vocabulary may require a first-use download. Runtime and peak Linux RSS deltas are paired with native pytest in the same scenario and round. Successful output size is stdout bytes (stderr tracked separately); full output and failure records remain inspectable in metrics.json, metrics.md and optional raw transcripts. Time to first actionable is measured from child launch, not the instant the exception is raised; the per-sample before-exit delta indicates whether the consumer received evidence before the producer exited. Startup and reading costs are included; report profiles are intentionally different. No fixed hardware-sensitive CI threshold.

## External repair trials

```bash
uv run --python 3.13 --extra benchmark python benchmarks/repair_trials.py prepare --out benchmarks/results/trials --repeats 3 --encoding o200k_base
# Run your external agent once per workspace, providing inputs/<trial_id>.json as its initial context.
uv run --python 3.13 --extra benchmark python benchmarks/repair_trials.py evaluate --out benchmarks/results/trials --trust-candidates
```

The generator uses four intentionally buggy production projects, each with one visible failing test and one passing control, and five report modes (native, context, compact, fixer, plugin CTRF with native extensions). The held-out tests are not placed in agent workspaces. These are public synthetic cases; restrict agent filesystem access to its individual workspace if you want held-out tests genuinely unseen. A provider-neutral adapter must give the initial prompt and diagnostic text directly to the agent, then record every issued tool call (including unsuccessful calls) after that delivery. Do not count initial delivery or evaluator calls. Keep model, configuration, tool access and budget fixed across paired trials, use fresh sessions, randomize trial order, and give no evaluator feedback before all attempts are finalized.

Write one externally recorded JSONL trace to traces/<trial_id>.jsonl:

```jsonl
{"event":"attempt_start","trial_id":"discount--context--001","agent":"your-agent","model":"your-model","configuration":"fixed-run-config","diagnostics_sha256":"<copy from plan.json>"}
{"event":"tool_call","call_id":"call-1","name":"read_file"}
{"event":"tool_call","call_id":"call-2","name":"edit_file"}
{"event":"attempt_end","trial_id":"discount--context--001","status":"submitted"}
```

Status is submitted, abandoned or timeout. Each trial has exactly one finalized attempt; multiple tool calls or edits within that session are allowed. On submission the agent leaves its production files in the workspace. Evaluation reconstructs original visible and held-out tests in a fresh temporary directory, rejects visible test edits and unchanged submissions, copies only allowlisted production files, runs native pytest, and checks exact passing test counts. Missing/invalid traces are separately reported and excluded from the observed-attempt denominator; timeouts and abandonment are scored as unsuccessful. Results include agent/model/configuration, coverage, per-trial diagnostics sizes, candidate hashes and tool counts. External traces are not independently authenticated; never treat fabricated or manually constructed test traces as agent evidence. Evaluation is one-shot per plan; run a fresh plan for a new experiment. Compare matched case/model/configuration coverage rather than pooling incomparable runs.

**Safety:** candidate Python is executable code. Use a trusted isolated VM/container with no secrets, restrictive filesystem/network access and resource limits. The harness is not a security sandbox. No agent provider is invoked automatically and no credentials are required by the core plugin.

### Fast correctness checks

The reporter metrics CLI defaults to one unmeasured warmup per scenario and mode; `--warmups 0` is intended for integration smoke tests, not performance comparisons. Warmup counts are recorded in the report. The development suite shards reporter scenarios and repair cases into independent xdist items. All twelve repair case/mode baselines still run real pytest processes; cross-case aggregation is tested directly. Actual benchmark samples remain serial and isolated.

### Parallel stream latency

```bash
uv run --python 3.13 --extra benchmark python benchmarks/agentic_metrics.py --tests 100 --repeats 5 --mode fixer --scenario mixed --workers 2 --dist worksteal --encoding o200k_base --out benchmarks/results/agentic/parallel-stream
```

Use identical serial and parallel parameters (except workers and output path). First actionable failure is timestamped at the stdout consumer, not worker or controller report creation. Parallel RSS in the standard metric refers to the controller process only; active reporter samples additionally include explicit worker telemetry. Warmups and measured subprocesses remain serial across repetitions.
