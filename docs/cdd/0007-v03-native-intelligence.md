# CDD — v0.3 native pytest intelligence

Extends PR #12; native pytest >=9.2,<10, Python >=3.10, uv, ubuntu-slim. No independent test runner or orchestration.

| ID | Commit | Acceptance |
| --- | --- | --- |
| N03 | feat: capture native exception groups and traceback evidence | Bounded child exceptions, notes and pytest crash location; respect exclusions and budgets. |
| N04 | refactor: store plugin state in pytest stash | Use public StashKey for config and per-item state; no global sessions. |
| N05 | feat: attach parametrized test context | Native collected IDs, bounded opt-in parameter values; no reevaluation. |
| N06 | feat: enrich pytest approx assertion evidence | Native Approx type, expected/tolerances, safe scalar differences without custom arithmetic. |
| N07 | feat: attach native fixture setup context | Requested fixtures and observed setup failures, no second fixture invocation. |
| N08 | feat: preserve native pytest outcome categories | Distinguish xfail/xpass/skipped/errors and subtests without changing native outcomes. |
| N09 | feat: capture native warning diagnostics | Counts, opt-in bounded structured warnings, preserve warning filters. |
| N10 | feat: support pytest cache backed history | Explicit alternative to file history; same delta semantics. |
| N11 | feat: export native collection inventory | Opt-in selected IDs, deselection count, native collection errors, xdist inventory. |
| N12 | feat: namespace distributed diagnostic transport | Use native serialization hooks, primitive fields, single controller output. |
| V03 | chore: bump version to 0.3.0 | Metadata/module agree; README, ADR, checkpoint; GitHub CI. |

Implement capabilities first with focused regression coverage, not exhaustive test-first work. Maintain additive schema changes; record limitations, verify CI before release. Performance and gallery remain manual.
