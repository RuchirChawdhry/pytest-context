# Checkpoint 0002 — Report formats

Added seven formats, repeatable destinations, native document renderers, CTRF mapping, stdout/stderr isolation and 32 subprocess test cases. CI validation is required before claiming success. The previous core and reporter baseline CI passed before this change. General benchmarks remain in scope; agent integration and comparative token-efficiency benchmarks do not.

Runner policy: ubuntu-slim only, with the Python/pytest compatibility matrix retained. The first format CI attempt failed during package installation because readme was placed in the optional-dependencies table; corrected in the subsequent commit. Rerun CI to confirm.