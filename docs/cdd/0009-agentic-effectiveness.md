# CDD 0009 — Agentic effectiveness

| Scope | Acceptance |
| --- | --- |
| Reporter metrics | Actual streamed consumer timing, token counts, oracle rubric, paired runtime/RSS, success stdout bytes |
| Repair trials | Equal visible workload, withheld regressions, one trace per attempt, validated candidate code, explicit missing coverage |
| Integration | UV extras, Taskfile, Justfile, central CI performance artifacts |
| Validation | Black-box tests for reporter measurements, candidate pass/fail, missing trace and protected tests; no fabricated agent observations |

The approved eight metrics are covered by two distinct harnesses. Keep synthetic validation fixtures separate from measured agent outcomes.
