# ADR 0005 — pytest 9 only

Accepted: require pytest >=9.2,<10, following the user's decision to drop pytest 8. Pytest 9.2 supports Python 3.10 per its published package metadata. Keep the existing Python floor and test Python 3.10/3.13. Drop obsolete uv pytest groups and conflicts; use normal uv resolution. Keep all diagnostic regression tests and previous history, including pytest 8 failure records. No compatibility workarounds specific to pytest 8 are required going forward. This does not certify pytest 9 regressions as fixed; CI remains authoritative.

References: https://pypi.org/project/pytest/9.2.0/ and https://docs.pytest.org/en/stable/changelog.html.
