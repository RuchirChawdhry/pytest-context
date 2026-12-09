# CDD plan 0001 — Reporting reliability

Status: planned. Existing core and format commits predate this policy; do not rewrite them to simulate compliance.

Baseline gate: verify Plugin CI and Reporter baseline for 558841acb89e46e6c774a70f6eee48b4d7fac56a (ubuntu-slim and packaging correction). If failing, insert focused fix entries with the observed error and regression criteria. Do not proceed to the planned capabilities until green.

| ID | Proposed commit message | Depends on | Acceptance criteria / validation |
| --- | --- | --- | --- |
| R01 | test: validate all output formats against mixed and collection runs | baseline | Each of seven formats parses or renders correctly with mixed and collection scenarios; native exit codes and failure evidence retained. python -m pytest tests/test_formats.py -q |
| R02 | test: validate CTRF exports against official schema | R01 | Validate success, failure, mixed and collection reports using a pinned official schema; counters agree with entries. python -m pytest tests/test_ctrf.py -q |
| R03 | fix: preserve pytest outcome distinctions in report summaries | R02 | xfail, xpass, strict xpass, skips and setup/teardown outcomes verified; document mappings. python -m pytest tests/test_outcomes.py -q |
| R04 | test: verify streaming report availability before session end | R03 | First JSONL failure is readable while another test is still executing; completed report remains independently parseable. python -m pytest tests/test_streaming.py -q |
| R05 | feat: capture structured assertion diagnostics | R04 | Capture supported assertion operands and differences without inventing values, with fallback for unsupported assertions; regression tests. python -m pytest tests/test_assertions.py -q |

Each entry also requires passing Plugin CI. For report changes, run python benchmarks/run.py --reporter pytest-context --current-env. If validation reveals a dependency or implementation problem, record a narrowly scoped corrective entry before proceeding.

No fixer-agent integration or comparative token-efficiency work is planned. General benchmarks will be planned separately.
