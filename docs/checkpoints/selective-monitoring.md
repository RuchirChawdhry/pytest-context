# Runtime and suite performance

Implemented selective monitoring, cached classification, cached immutable previews and revision-aware source, lazy loading, parallel task and existing CI commands, and regression tests for mutable snapshots, recursion, unwinds, cleanup and stale source.

Local environment: Python 3.13.5 / pytest 9.0.2, no xdist, no tomli-w, no ruff and GitHub DNS resolution fails. Repository requires pytest >=9.2. A standalone CPython probe verified monitoring callbacks expose the live frame, local PY_RETURN enabled at PY_START observes the result, and PY_UNWIND exposes the exceptional frame. Full tests, formatter and before/after benchmarks remain unverified. Previous PR benchmark CI required action; use the existing workflows for validation. No speedup is claimed.
