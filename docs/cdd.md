# Commit-driven development (CDD)

The commit is the unit of work, review, and verification. Do not batch unrelated capabilities into one commit.

## Protocol

1. Before implementation, write a dependency-ordered list of proposed commit messages. Each entry has one capability, scoped changes, dependencies, acceptance criteria and exact validation commands.
2. Work on one entry at a time. Implement the capability first, then add a focused smoke/regression test; do not add unrelated cleanup or speculative features.
3. Run targeted tests and relevant checks before committing when a local checkout is available. For shared core changes, run the full suite. Record actual results.
4. If only remote GitHub CI is available, commit to the feature branch as provisionally unverified, then inspect CI results when available. Independent implementation commits may proceed; fix observed blockers without delaying unrelated features. Never claim an unexecuted test passed.
5. Commit implementation and its regression tests together. Use the predeclared message. If a defect is found after commit, make a focused corrective commit with regression coverage; do not rewrite history.
6. Update the active plan/checkpoint with commit SHA, validation evidence, blockers and next entry. Add ADRs for consequential architectural decisions.
7. During early development, prioritize implementation; defer exhaustive test-only milestones. Record any unverified entries explicitly. Do not merge or tag a release while blocking checks fail or are pending.

## Validation

- Use `uv run --extra test pytest` for the full suite; focused pytest invocations for isolated changes.
- Use the existing synthetic corpus for report behavior, not as normal passing tests.
- GitHub Actions uses ubuntu-slim only. Routine CI tests Python 3.13 only with pytest 9.2+ (below 10); no matrix. Run `task validate` or `just validate` locally before committing.
- Prefer observable output and independent parsers over snapshots alone.
- General benchmarks: runtime overhead, memory, report size and correctness. No comparative token-efficiency project or fixer-agent integration.

## Commit plan

See the plans for [single-version validation](cdd/0008-python313-validation.md), [v0.3 native intelligence](cdd/0007-v03-native-intelligence.md), [pytest 9 only](cdd/0004-pytest9-only.md), [report controls](cdd/0003-report-controls.md), [compatibility and overhead](cdd/0003-compatibility-overhead.md), [uv-native CI](cdd/0003-uv-ci.md), [stdout defaults](cdd/0002-stdout-default.md) and [initial reporting](cdd/0001-reporting.md). New plans must be recorded before their implementation commits. A plan entry is not complete until its checks actually pass.
