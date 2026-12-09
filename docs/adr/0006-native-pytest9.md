# ADR — Native pytest 9 diagnostic extensions

Use public pytest.SubtestReport and native report hooks; do not implement a subtest runner. Parent counts are separate from subtest counts, and synthetic aggregate reports do not create duplicate failures. History retains independent subtest identity. The native API is experimental; test serial and xdist behaviour. Register typed settings with Parser.addini and retrieve with Config.getini. Maintain legacy profile tables only for named profiles and migration compatibility. Do not duplicate native test selection, verbosity or capture.
