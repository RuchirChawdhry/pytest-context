# ADR 0004 — Extend pytest execution and report transport

Use pytest's existing runtest and makereport hooks rather than a replacement runner. Bounded current-thread call observation is scoped to the call phase to recover functions already returned before a failure; skip an existing profiler. Arguments are opt-in; failure-time values differ from observed entry snapshots. Pytest's traceback hiding determines frame visibility, with a bounded project-aware selection.

Source fingerprints complement test-family fingerprints without deduplication. History is opt-in, atomic and conservative about missing tests. xdist workers enrich native TestReports with serializable primitive fields; only the controller writes reports. Arrival order defines live ordering. No custom IPC or scheduler.

Known limits: background threads, C calls, and unobserved functions are not traced; history is not a concurrent database; redaction is incomplete; source grouping is not a root-cause classifier.
