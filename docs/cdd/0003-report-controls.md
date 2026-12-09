# CDD 0003 — Report controls and queries

Implementation-first; preserve pytest's native selection (`-k`, `-m`, `--lf`), stopping (`-x`, `--maxfail`), capture (`--capture`, `--show-capture`), terminal traceback (`--tb`, `--showlocals`) and config (`addopts`, `PYTEST_ADDOPTS`, `-o`). New options apply only to exported report evidence, not test execution. Use existing pytest hooks, renderers and history.

| ID | Commit | Acceptance |
| --- | --- | --- |
| R21 | feat: select exported diagnostic fields | Shared field projection, mandatory identity and failure location, opt-in values, explicit exclusions win |
| R24 | feat: configure named report profiles | Native pytest addopts remains supported; project-specific TOML settings and named profiles; CLI overrides; no automatic activation unless opted in |
| R22 | feat: query stored reports | Filter/limit/project JSONL without rerunning tests; group/history queries and machine output |
| R20 | feat: bound diagnostic event size | Compact JSONL byte budget, deterministic truncation, mandatory identity preserved with explicit overflow |
| R23 | feat: redact exported diagnostic evidence | Opt-in patterns and key rules before rendering; bounded deterministic processing; report limitations |

Validate focused subprocesses and the existing suite. Existing failures in pytest 8 assertion comparison and returned-call capture are separate regressions; no release implied.

Implementation: R21 63b4a5f; R24 d921907; R22 aebed9a; R20 8b3fd39; R23 acd4fda; corrections 3b1e4d9 and ceb766e. See docs/checkpoints/0005-report-controls.md. Final combined CI pending.
