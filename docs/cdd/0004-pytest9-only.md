# CDD plan — pytest 9 only

Decision: discontinue pytest 8; use pytest >=9.2,<10 as recommended in the compatibility audit. Keep the existing Python >=3.10 requirement.

| ID | Commit | Acceptance |
| --- | --- | --- |
| P90 | build: require pytest 9.2 and remove pytest 8 CI | Runtime metadata excludes pytest 8; uv resolves pytest 9.2+ without conflicting groups; existing suite and native reporter smoke pass on Python 3.10/3.13; overhead benchmark remains on Python 3.13; all runners ubuntu-slim. |

Update active docs and policy, preserve historical records and tests. Verification: uv sync --extra test; uv run --locked --extra test pytest -q; GitHub Plugin CI. No version bump or publication requested.
