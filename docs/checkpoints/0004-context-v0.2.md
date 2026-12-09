# Checkpoint 0004 — v0.2

R06–R12 implemented in separate commits, version bumped to 0.2.0. See docs/cdd/0002-context-v0.2.md. Existing pytest 8 assertion regression observed on the previously merged v0.1; a source-span compatibility correction was committed, but its effectiveness must be verified in CI.

Local GitHub checkout is unavailable (DNS failure). Focused smoke tests and existing CI remain the validation path. Earlier R10 CI passed pytest 9 but failed pytest 8; latest verification pending. Do not claim release-ready until checks pass. No package publication or release tag.
