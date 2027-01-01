# PyPI release 0.3.2 (2027-01-01)

Version bump covers the five status-review fixes in [status-fixes](status-fixes.md). No performance code changes.

- Fresh clone on Windows, Python 3.13.15 / pytest 9.2.0: task validate passed (96 passed, 2 Linux-only checks skipped; Ruff and all eight reporter scenarios and installed CLI smoke checks passed).
- Wheel (63,597 bytes) and source distribution (74,502 bytes) built using uv build --no-sources; twine check --strict passed both. Separate clean installations outside the checkout passed a real pytest test and complete JSONL status; package and module versions both 0.3.2.
- Release workflow: ubuntu-slim, tag-to-version match, source validation, distribution validation and clean installation, then isolated PyPI Trusted Publishing through a tag-restricted pypi environment. A GitHub Release is created with the exact tested artifacts only after publishing.
- Linux PR validation, PyPI publication and clean public-index dogfood remain pending until the workflow runs.
