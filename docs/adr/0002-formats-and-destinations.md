# ADR 0002 — Formats and destinations

Render JSON, YAML, TOML, text, Markdown and CTRF at run end. JSONL remains incremental. Separate collection from rendering and allow multiple output destinations. Native machine documents use the same events; CTRF uses its own standardized schema with all completed test outcomes. Collection errors do not masquerade as executed tests.

Use PyYAML and tomli-w for correct serialization. Stream reports suppress the native terminal reporter, reject uncaptured/tee output and reject conflicting destinations. Reports written by other plugins are outside this guarantee. Existing JSONL query commands remain unchanged.

Non-goals: agent orchestration/integration and comparative token-efficiency benchmarking. General correctness and performance benchmarks remain in scope.
