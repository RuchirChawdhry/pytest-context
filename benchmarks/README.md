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

Record stdout, stderr, the unmodified reports, commands, exit codes, wall time and byte counts. The time includes subprocess startup; it is not a controlled overhead benchmark. Compare terminal output and report payload separately and also the exact input an agent would receive. Assess exception location/type, assertion details, printed production-function output, logging, repeated failures, fixture errors, collection errors, and time to first visible failure. First-failure timing and semantic report checks are not yet automated. General benchmarks focus on runtime, memory, report size and correctness; comparative token-efficiency is out of scope.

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

Linux only for peak RSS. Compare identical serial workloads with native pytest, the loaded but disabled plugin, minimal, standard, full and argument capture. Run one warmup and five measured rounds in seeded randomized order for passing, 10% failing and 100% failing scenarios. Capture wall time, pytest time, peak RSS, terminal and report sizes; verify report counts. Medians and paired differences use the native run from the same round. CI runs the benchmark on pytest 9 after compatibility tests pass, publishing JSON samples and Markdown summaries. No token-efficiency comparisons.
