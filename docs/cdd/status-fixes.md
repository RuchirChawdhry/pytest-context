# Status review fixes

Independent entries in intended commit order. Run task fix and task validate for the integrated tree before committing. Focused checks use uv run --no-sync pytest -q -p no:context with the paths below.

1. fix: preserve explicit exception causes without truth testing — tests/test_plugin.py, retain false and raising causes with exit 1.
2. fix: invalidate stale Windows source snapshots — tests/test_performance_capture.py, same-size edits with restored mtime refresh.
3. fix: write canonical repair trial inputs — tests/test_agentic_benchmarks.py, untouched files compare byte for byte and correct repairs pass.
4. fix: reject malformed query records with line numbers — tests/test_query_stream.py, exit 2 without tracebacks and preserve interrupted tails.
5. fix: normalize gallery display paths — tests/test_gallery.py, portable display without changing argv.
6. docs: record status fix validation — verify git diff --check and record actual results and implementation commits.
