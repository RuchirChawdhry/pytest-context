# Native xdist scheduling intelligence

X05–X12: use controller-owned pytest cache, deterministic collection ordering, opt-in adaptive auto workers, native loadgroup affinity, workeroutput telemetry, and real parallel stdout consumer benchmarking. Avoid replacing native dispatch or adding dependencies. History is bounded and retains unexecuted entries. Fixture inspection uses internal pytest metadata and chooses one fixture, preserving explicit native group marks. Worker utilization measures active protocol time, not CPU. Worker RSS is process-local. Use the existing performance workflow; ordinary tests and report schemas are unchanged.

The integration test exposed pytest 9.2 / xdist 3.8's upstream loadgroup regression (pytest #15303). Apply a narrow, feature-detected legacy suffix conversion only for opt-in fixture mode. Preserve canonical failure node IDs for agent reruns.
