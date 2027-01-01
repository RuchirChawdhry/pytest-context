# PyPI 0.3.2 release plan

- Commit: release: prepare 0.3.2 and trusted PyPI publishing
- Scope: version and package metadata, registry-specific README, tag-driven build, validated wheel and sdist, isolated OIDC publisher, and GitHub release assets. No diagnostic performance or behavior changes.
- Depends on the reviewed 0.3.1 status fixes at 414d2b9.
- Acceptance: matching module/distribution versions; task validate passes; uv build --no-sources and strict package metadata check pass; clean wheel and sdist install exercise plugin and query CLI; CI passes before tag; public 0.3.2 installation is verified after publishing.
