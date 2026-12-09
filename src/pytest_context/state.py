"""Native pytest-owned plugin state; no module-global mutable session data."""

import pytest

FIELDS = pytest.StashKey()
REDACTOR = pytest.StashKey()
REPORTER = pytest.StashKey()
FIXTURE_FAILURES = pytest.StashKey()
