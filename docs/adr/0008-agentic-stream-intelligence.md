# ADR 0008 — Independent repair evidence

Status: accepted for implementation; validation tracked in checkpoint 0009.

- Retain schema 1 for additive evidence. Publish a Draft 2020-12 event schema, with a runner-independent envelope and extensible diagnostic payload.
- Each failure is independently usable. Optional JSONL compaction references source only inside the same event; legacy document renderers retain full fields.
- Use pytest's native assertion, exception and report hooks; no execution replay. Return values and mock call details are opt-in and bounded. CPython profiling cannot reliably classify generator/coroutine suspensions as normal returns; mark them accordingly.
- Distinguish observed production traceback locations, observed direct-call candidates and exception locations. Static imports are dependency hints, not a runtime call graph or inferred cause.
- Preserve all failure occurrences in the producer; unique consumers can group by fingerprint, source or unambiguous production-function candidate.
- Git revision and monotonic timings are opt-in. Controller processing and storage write timings do not measure consumer-side latency or distributed worker transit.
- Recovery never invents a missing event; incomplete final lines may be omitted, malformed completed records are diagnosed.
- Actual tokenizer counts require a named tokenizer; report bytes otherwise. Comparative fixer-agent benchmarks and orchestration are outside this change.
