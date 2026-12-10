# Benchmark integration-test speed

Baseline on main at c853e53 (GitHub Actions run 48491585393, two xdist workers): 84 passed in 38.58s; repair evaluator 10.73s; reporter metrics 6.45s.

Changes: skip four unasserted warmups in the correctness smoke tests only, split both scenarios and four repair cases into independent xdist tasks, use the same repair library directly where a CLI roundtrip is redundant, preserve all twelve real baseline reports and actual candidate execution in fresh subprocesses, test aggregate denominators directly. Keep the real benchmark default of one warmup and serial paired samples. Local full validation remains unavailable; CI and its native durations are the verification path. No speedup is claimed before comparable results.
