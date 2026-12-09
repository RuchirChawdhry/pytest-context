# CDD plan 0002 — stdout-first reporting

| ID | Commit | Acceptance / validation |
| --- | --- | --- |
| S01 | feat: stream context to stdout by default | `pytest --context` emits clean JSONL before session end, no implicit report file; all formats default to stdout, explicit file and stderr destinations remain supported; plain pytest unchanged. `python -m pytest tests/test_streaming.py tests/test_formats.py -q` |
| S02 | feat: consume context events from stdin by default | Query CLI reads stdin unless `--file PATH` specified; first/failures/summary continue to work on saved reports. `python -m pytest tests/test_query_stream.py -q` |

Preserve the existing opt-in pytest plugin activation, event schema and xdist controller architecture. No agent orchestration. Existing `--context-live` requires an explicit file destination; no mixed native output on stdout. Run the full suite on CI before merging. Record results in a checkpoint.
