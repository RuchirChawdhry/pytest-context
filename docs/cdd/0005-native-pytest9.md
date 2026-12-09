# CDD plan — Native pytest 9 extensions

| ID | Commit | Acceptance |
| --- | --- | --- |
| N01 | feat: report native pytest subtest failures independently | Public SubtestReport, distinct subtest identity and counts, no synthetic duplicate parent failure, native unittest support, separate history resolution, existing renderers. |
| N02 | feat: register typed native pytest report configuration | Native [tool.pytest] / pytest.toml settings via addini/getini; preserve named profiles, opt-in and CLI precedence; migrate project's pytest settings to native TOML. |

Use existing pytest execution, capture and serialization. No custom subtest implementation. Keep Python 3.10/3.13 pytest 9.2+ on ubuntu-slim. Preserve old history format where possible. Focused smoke tests plus GitHub CI. Further native APIs should be adopted only when they replace actual duplication.
