# CDD plan 0001 — Reporting capabilities

Implementation-first sequence, revised at the user's direction. R01–R03 are deferred, not prerequisites.

| ID | Commit message | Acceptance / validation |
| --- | --- | --- |
| R04 | test: verify streaming report availability before session end | A real subprocess emits the first JSONL failure while a subsequent test is blocked. Check file, stdout and stderr. python -m pytest tests/test_streaming.py -q |
| R05 | feat: capture structured assertion diagnostics | Capture real comparison operands and operator through pytest hooks; retain native explanation; no reevaluation; unsupported cases fall back honestly. python -m pytest tests/test_assertions.py -q |

Deferred: R01 mixed/collection format matrix, R02 official CTRF schema validation, R03 richer outcome distinctions. Keep existing CI and benchmark harness, but do not gate new independent implementation on exhaustive validation. No release until blocking checks pass. No agent integration or comparative token-efficiency work.

Implementation status: R04 and R05 committed separately on feat/assertion-context; latest CI validation pending. See docs/checkpoints/0003-streaming-and-assertions.md.
