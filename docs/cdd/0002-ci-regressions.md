# CI regression recovery

Base: merge 57713ae. Keep all compatibility jobs and the intentional benchmark failures.

1. `ci: provision uv and slim runners for terminal captures` — fix missing uv; use the pinned setup action and ubuntu-slim; validate all nine capture jobs and publication.
2. `fix: preserve assertion and returned-call evidence across pytest versions` — use bytecode/source identity for assertion matching, exclude synthetic interpreter filenames from call capture, preserve recent distinct functions; validate focused subprocess tests and the full Python/pytest matrix.

Validation: `uv run --no-sync pytest -q`, reporter baseline and terminal captures. Do not merge while blocking checks fail or are pending.

## Reconciliation

The newer main call collector supersedes the earlier retention fix. Keep main's assertion collector and defer the overlapping assertion fix to PR #9; the earlier pytest 8 registration experiment did not pass CI. Capture infrastructure is shared with PR #8. Full CI remains required.
