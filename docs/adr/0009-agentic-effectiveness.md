# ADR 0009 — Agentic effectiveness measurement

Accepted for implementation following explicit approval of the eight agentic metrics. Supersedes the earlier prohibition on comparative token benchmarks, not the prohibition on model inference inside the plugin.

- Measure launch-to-first-actionable failure at the stdout consumer, not with producer timestamp estimates.
- Define actionability and diagnostic completeness in advance using a known synthetic oracle.
- Count named tokenizer tokens, preserve raw observations, and record unavailable values as null.
- Compare fresh subprocess wall time and Linux peak RSS with paired native pytest runs.
- Keep actual repair outcomes separate from deterministic evidence scores. Use a provider-neutral trial manifest, externally recorded issued tool calls, and fresh native pytest validation with original and held-out tests.
- No automatic provider calls or fabricated success rates. Candidate execution requires explicit trust and external isolation.
- Performance is manually triggered through centralized CI; routine tests cover harness correctness without hardware-specific timing assertions.
