# Status review fixes · 2027-01-01

All five entries in [the plan](../cdd/status-fixes.md) completed. Integrated Windows validation ran before the commits on Python 3.13 with pytest 9.2.0.

- task validate passed, including task fix, native pytest (96 passed, 2 Linux RSS checks skipped in 60.80 s), both reporters across four scenarios and installed CLI smoke checks.
- The focused serial run of the exception regression, query stream module, source revision, gallery display and discount repair tests passed all 12 cases.
- pytest-context validate accepted all four smoke files (27 records). An isolated installation of the rebuilt wheel outside the repository returned the expected exit 1 for nine synthetic failures and passed schema validation for all 11 records.
- Windows now reads file contents to disambiguate source revisions during evidence extraction. Large-file overhead was not benchmarked. Hosted CI was not run for these local commits.

## Implementation commits

- 1639f16 fix: preserve explicit exception causes without truth testing
- d11d69c fix: invalidate stale Windows source snapshots
- e576519 fix: write canonical repair trial inputs
- 80c071f fix: reject malformed query records with line numbers
- a6b17c4 fix: normalize gallery display paths
