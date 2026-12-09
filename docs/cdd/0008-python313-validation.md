# CDD — single-version validation

One capability: remove routine version matrices, preserve central CI and validate both native pytest and pytest-context. Acceptance: one Python 3.13 job on ubuntu-slim, pytest -x, no matrix strategy, local Task/Just validation commands, native/plugin synthetic exit codes and reports validated, CLI query verified. Package support range unchanged; no unrelated Python floor change. Shared workflow PR #38 introduces the reusable single-job contract.
