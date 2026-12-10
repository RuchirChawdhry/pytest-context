# Scheduling and parallel metrics (0.3.1)

Implemented X05–X12 as opt-in native pytest/xdist extensions and a parallel stream latency benchmark. Added real subprocess tests for history, ordering, affinity, telemetry and adaptive workers. Local environment Python 3.13.5/pytest 9.0.2 lacks xdist, Ruff and tomli-w; repository requires pytest >=9.2. Full validation and comparative performance measurements must come from existing CI; no measured speedup claimed. Patch version 0.3.0 -> 0.3.1 follows implementation.
