# CDD plan 0002 — Context v0.2

Implementation first; focused smoke validation. Extend native pytest hooks, not a replacement runner.

| ID | Commit | Acceptance |
| --- | --- | --- |
| R06 | feat: extract relevant production function source | Include project calls that returned before a failed assertion; bounded call observation, no reevaluation |
| R07 | feat: capture failing function arguments | Opt-in entry arguments for observed calls and failure-frame arguments, bounded and redacted |
| R08 | feat: improve traceback frame relevance | Honor pytest hidden frames, retain project origin and terminal external failure |
| R09 | feat: configure diagnostic verbosity levels | Minimal, standard, full; explicit exclusions take priority |
| R10 | feat: group failures by shared source location | Separate source groups from test-family fingerprints |
| R11 | feat: track failure changes across runs | Opt-in atomic history, new/persistent/resolved/not-run distinctions |
| R12 | feat: support parallel pytest execution | xdist worker capture and controller-only reporting |
| V02 | chore: bump version to 0.2.0 | Package and module version agree |

Known prior failure: pytest 8 comparison capture; investigate and fix separately. R01–R03 remain deferred. No tag/publication implied by version bump.

Implementation commits: R06 455d212, R07 e4c9833, R08 e0c4a71, R09 8a0f7e2, R10 f79f88b, R11 9f95d4f, R12 cdd28af. Compatibility correction 986a598; focused integration smoke 42c6bb8. V02 follows. Verification pending; no published release.
