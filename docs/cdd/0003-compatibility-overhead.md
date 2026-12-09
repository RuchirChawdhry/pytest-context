# CDD plan 0003 — Compatibility and runtime overhead

| ID | Commit | Acceptance |
| --- | --- | --- |
| C01 | fix: retain real production calls during pytest execution | Exclude virtual filenames and retain distinct direct calls despite subsequent call noise. Existing integration scenario and focused regression pass. |
| C02 | fix: associate rewritten comparisons across pytest versions | Preserve actual pytest hook operands and attach only to the corresponding rewritten raise; existing assertion regression passes on pytest 8 and 9. |
| B01 | bench: measure pytest-context runtime and memory overhead | Compare native, loaded-disabled, minimal, standard, full and arguments modes on identical pass/mixed/failure-heavy workloads; repeat paired measurements and publish CI artifacts after tests pass. |

No token-efficiency comparison. GitHub Actions ubuntu-slim only. No claim of successful verification before CI evidence.

C03: replace the comparison wrapper with a passive public hook, match rewritten frame candidates and reject intervening raises. Keep the existing strict operand tests; print observed report assertions on failure for diagnosis.
