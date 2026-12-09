# CI trigger efficiency

- Cancel superseded runs by workflow and ref; main pushes and PRs run plugin validation only for relevant source/test/config changes.
- Keep automatic Ruff fixes on trusted pushes; same-repository PRs do not repeat the quality runner. Fork PRs get read-only checks. Redispatch only quality and plugin validation after a bot commit.
- Reporter comparison, screenshots and performance benchmarks are manual. Retain the pinned central workflows and ubuntu-slim runners.
- Verification: inspect trigger definitions and run history; existing queued runs are not retroactively cancelled by new concurrency configuration. Path-filtered workflows must not be configured as mandatory checks without an always-running gate.
