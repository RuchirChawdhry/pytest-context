# ADR 0006 — Central reusable CI

Accepted. All five workflow entrypoints in this repository delegate to SHA-pinned reusable workflows from RuchirChawdhry/ci-workflows. Keep the consumer's triggers, paths, report matrix, benchmark commands, pytest version range and policy inputs here. Keep reusable job orchestration, uv setup, guarded Ruff autofix, evidence upload, terminal gallery assembly/publication and Wiki publication centrally maintained. Benchmark and capture scripts remain consumer code.

The Python matrix follows the merged pytest 9.2+ requirement, on Python 3.10 and 3.13, without the removed pytest-8/pytest-9 dependency groups. Preserve the existing unsafe Ruff fixes explicitly; central defaults remain safe. The central gallery is opt-in to publication and limited to the default branch. No new release automation or Windows runners.

GitHub displays reusable jobs under their caller job names; update any required status contexts if repository branch protection uses the former names. Artifact retention follows the shared upload-evidence policy. Validate both the central contract suite and the actual consumer runs before considering migration fully verified.
