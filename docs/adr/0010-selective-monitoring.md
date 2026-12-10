# Selective monitoring and bounded caching

Use CPython sys.monitoring on Python 3.12+ when tool ID 3 or 4 is available. Discover production code with PY_START/PY_RESUME/PY_THROW, enable PY_RETURN locally only when return values are requested, and distinguish PY_UNWIND from normal return. Preserve existing profiling fallback and never replace an existing profiler. Do not use global DISABLE/restart_events because other monitoring tools and later test phases must not lose observations. Capture only the test thread, as before. Always release our own callbacks, local events and tool ID.

Cache code classifications and immutable argument preview values; never cache mutable runtime values by identity. Cache source by code, size, inode, mtime and ctime and invalidate linecache when the revision changes. Caches are bounded. Lazy import reporter/history/redaction/renderers. Native stdout JSONL remains the default.

Run development/validation using two xdist workers with worksteal and native phase durations; preserve explicit serial execution. Do not parallelize timing samples inside the benchmark, since contention invalidates measurements. Independent benchmark integration tests may execute in separate xdist workers; their correctness checks remain intact. Do not add a workflow. With parallel fail-fast, already-running tests can finish after the first observed failure.
