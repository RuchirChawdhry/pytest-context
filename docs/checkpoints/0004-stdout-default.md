# Stdout-first reporting checkpoint

- S01: `7ad8ceb1940d1735185ffae65ea95ac71c9cd61e` implements stdout default and tests; `47eb25f00263c043fb9212d6bab92bd3f2603170` rejects explicitly empty options.
- S02: `43dda930265e4b22c0703485fcc042d3247432d9` implements stdin query CLI with focused tests.
- Existing independent event schema, xdist architecture, capture rules and opt-in activation retained. No implicit report files. Explicit file destinations replace stdout unless both are selected.
- Validation: remote source inspection completed. No local checkout/test execution available in this editing session. No push workflow runs reported for the S02 commit at inspection. PR CI/full suite pending; do not merge until checks pass. Focused tests: `python -m pytest tests/test_streaming.py tests/test_formats.py tests/test_query_stream.py -q`.
- Next: inspect PR CI, fix any regressions, then merge. No fixer-agent integration.
