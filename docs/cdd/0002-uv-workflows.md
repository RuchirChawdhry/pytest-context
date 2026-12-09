# CDD plan: uv task runners and wiki publication

1. `build: use uv in Taskfile and Justfile` — keep install, test, demo and benchmark commands equivalent, include the test extra for Python 3.10. Validate with `task --list`, `just --list`, `task test`, `just test`; the demo intentionally fails.
2. `docs: publish uv wiki documentation through CI` — depends on 1. Preserve existing wiki pages; migrate legacy command examples and publish a version-controlled uv guide. Use ubuntu-slim and optional WIKI_TOKEN fallback. Validate the migration against representative examples, check the workflow run and verify the wiki push.

Remote-only changes are provisional until CI results are available. No release or merge is requested.
