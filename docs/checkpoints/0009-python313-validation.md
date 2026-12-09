# Checkpoint — Python 3.13 validation

Shared CI workflow commit f1307e094cffa7b328d39852f24900c30363d6e9. Native tests fail fast; synthetic comparisons use existing benchmark runner, then validate report counts and query CLI. Local container Python 3.13.5 has pytest 9.0.2; GitHub and PyPI DNS unavailable, so repository checkout and required dependencies could not be obtained locally. Remote CI and local workstation validation remain to be verified. No release or package minimum change requested.
