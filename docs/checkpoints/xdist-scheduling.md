# Scheduling and parallel metrics (0.3.1)

Implemented X05–X12 as opt-in native pytest/xdist extensions and a parallel stream latency benchmark. Added real subprocess tests for history, ordering, affinity, telemetry and adaptive workers. Local environment Python 3.13.5/pytest 9.0.2 lacks xdist, Ruff and tomli-w; repository requires pytest >=9.2. Full validation and comparative performance measurements must come from existing CI; no measured speedup claimed. Patch version 0.3.0 -> 0.3.1 follows implementation.

CI: prior run 48493170495 had 85 passed and one fixture-affinity regression caused by pytest #15303; prior Ruff failure fixed and quality run 48493163395 passed. Fix pending fresh CI. No claim of passing affinity until the new run confirms it.
