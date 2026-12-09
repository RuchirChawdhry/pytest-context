# CDD 0008 — Agentic stream intelligence

| IDs | Commit scope |
| --- | --- |
| A02 A03 | Native call return capture and assertion source expression |
| A01 A04 A06 A07 A08 A09 A10 A12 | Compact JSONL, attribution, dependency hints, mocks, metrics, rerun argv, revision, budget and projection integration |
| A05 A11 A13 A14 A15 | Live unique selection, status/recovery, portable schema, optional validation and diagnostic tokenizer benchmark |
| All | Black-box integration tests, compatibility checks, documentation and checkpoint |

Acceptance: no test replay or lost failures; JSONL stays clean and independently parseable; existing report formats remain unchanged in compact mode; capture-sensitive data only on request; native pytest exit codes preserved; test suite and report validation must pass before merge.
