# CDD — Ruff CI autofix

| ID | Commit | Acceptance |
| --- | --- | --- |
| Q01 | ci: automatically fix and format Python with Ruff | Trusted branch pushes run `ruff check --fix --unsafe-fixes --exit-zero` followed by `ruff format .`. Commit tracked Python changes only, no force pushes, no empty commits. Pull requests retain read-only quality checks. Dispatch verification on bot-written commits; residual lint errors still fail quality. Keep uv, ubuntu-slim, compatibility matrix and shared quality action. |

Unsafe fixes may change behavior. Keep test assertions and fixture semantics; verify the new commit with the existing CI matrix. No changes to the shared ci-workflows repository. Record actual results in the checkpoint.
