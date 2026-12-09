# Ruff CI autofix

- Trusted branch pushes/manual dispatch use uv and Ruff to apply safe and unsafe lint fixes, then format tracked Python files. Commit only if changes exist; no force push.
- Pull request events, including forks, remain read-only. The shared pinned quality action checks the exact fixed commit or original input commit. Remaining lint errors remain failures.
- Explicit workflow dispatch rechecks bot-written commits; source/benchmark changes also dispatch baseline and capture workflows. A newer branch tip is not overwritten. A dispatch without changes does not dispatch again.
- Unsafe fixes can change behavior; existing compatibility matrix is retained. No central action changes. Validation: CI pending at implementation commit; check logs for bot commit, dispatch and residual violations.
