# Checkpoint 0001 — Plugin core

Implemented: pytest11 entry point, explicit enable flag, live exception and source capture, phase streams, immediate JSONL persistence, fingerprint grouping, summary, and query CLI. Added subprocess tests over the existing synthetic corpus.

Validation: CI workflow configured for Python 3.10 and 3.13, pytest 8 and 9 (supported combinations). Check the actual GitHub Actions result before release; this checkpoint is not a passing test attestation.

Pending: parallel workers, robust redaction, structured assertion operands, full exception groups, JSON/CTRF, delta, aggregate budget, baseline token measurement, screenshots.
