# ADR 0001 — Failure-first JSONL

Status: accepted for v0.1 implementation

Each run emits run_start, one failure event per failed phase (including collection), and run_end. Every record carries schema, run ID and sequence. Flush after every event. Passing tests contribute only to summary counters. Fingerprints group likely repeated failures but never replace independent evidence.

Use pytest report hooks and live exception objects rather than parsing console text. Source and captured streams are enabled by default; local scalars require explicit opt-in. These artifacts may contain secrets. Per-field character caps are not token budgets.

Serial execution only for v0.1. Parallel transport, full redaction, JSON/CTRF exports, historical delta, and exact token budgeting are deferred. No empty modules for unimplemented features.
