# Report controls and queries

Use pytest's native -k, -m, --lf, -x, --maxfail, --capture, --show-capture, --tb and --showlocals for execution and terminal behavior. Use native addopts for simple persistent options. The controls below act on exported evidence, not test execution.

## Field selection

```sh
uv run pytest --context --context-include assertion,source,related_calls
uv run pytest --context --context-exclude stdout,stderr,logging,locals
```

Fields: exception, location, assertion, traceback (frames), source, arguments, locals, stdout, stderr, logging (log), streams, related_calls, chains. The identity, exception type/message and most relevant available failure location are mandatory. Explicit exclusions win. Selecting arguments or locals opts into sensitive capture. Native capture and existing no-source/no-streams switches constrain available evidence.

## Named profiles

```toml
[tool.pytest-context]
enabled = false
format = "jsonl"
verbosity = "standard"

[tool.pytest-context.profiles.agent]
destination = "stdout"
include = ["assertion", "source", "related_calls"]
max-event-bytes = 8000
redact = true

[tool.pytest-context.profiles.debug]
destination = "debug.jsonl"
verbosity = "full"
arguments = true
locals = true

[tool.pytest-context.profiles.ci]
format = "json-ctrf"
destination = "reports/ctrf.json"
```

```sh
uv run pytest --context-profile agent
uv run pytest --context-profile debug --context-verbosity minimal
uv run pytest --context-profile ci
```

Profiles are read from the pytest root's pyproject.toml. Merge order: defaults, selected profile, parsed CLI options (including native addopts). A selected profile activates reporting; defaults alone do not activate unless enabled=true. Not every boolean has a negative CLI switch; use explicit field exclusions for sensitive capture. History is a file path, not a boolean. Repeatable output accepts a list of FORMAT=DEST strings.

## Query existing evidence

```sh
uv run pytest --context --context-file results.jsonl
uv run pytest-context failures --file results.jsonl --type TypeError --phase call --limit 3
uv run pytest-context failures --file results.jsonl --path 'src/*.py' --fields assertion,source --format yaml
uv run pytest-context groups --file results.jsonl
uv run pytest-context new --file results.jsonl
uv run pytest --context | uv run pytest-context first
```

Input: native JSONL, stdin by default or --file PATH. Commands: first, failures, errors, summary, groups, new, persistent, resolved, changed, not_run. Historical commands require completed report with --context-history; they return identities. Filters use recorded exception types, path globs, phase and either fingerprint. Output: jsonl, json, yaml, toml. Document formats contain a records array. Limited stdin queries drain remaining input to avoid breaking pytest's pipe.

## Byte budget

```sh
uv run pytest --context --context-max-event-bytes 8000
```

Minimum 512 bytes. Exact compact JSONL bytes including newline, per failure, not tokens, whole-report size or other-format size. Streams, related calls, locals/arguments, source, chains, earlier frames and assertion details are removed in deterministic order; message shortened last. Truncation metadata records removals. If mandatory identity exceeds the budget, emit it with budget_exceeded=true rather than dropping a failure.

## Best-effort redaction

```sh
uv run pytest --context --context-redact --context-redact-pattern 'private-[0-9]+'
```

```toml
[tool.pytest-context.profiles.safe]
redact = true
redact-fields = ["password", "token", "api_key", "secret"]
redact-patterns = ['Bearer\s+\S+', 'private-[0-9]+']
```

Redaction runs on selected evidence before budgeting and rendering. Named rules target arguments and locals; regex rules target string evidence including source, messages, assertion representations and captured output. Default rules cover common credential names and bearer tokens. Custom names replace redactor default fragments; collector masking remains. Not a security boundary: unknown secrets, encoded values, structured numeric operands, dictionary keys, node IDs, native pytest output, history identities and raw xdist worker messages can still expose sensitive data. Use trusted regexes and review reports before sharing.

No replacement test runner, capture subsystem, assertion re-execution or pytest cache is introduced. Group/history queries describe recorded failures rather than selecting tests to rerun.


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
