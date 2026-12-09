default:
    @just --list

# Sync the development environment
install:
    uv sync --extra test

# Run the plugin test suite
test:
    uv run --extra test pytest

# Run intentionally failing synthetic tests
demo:
    uv run pytest --context --context-live --tb=no benchmarks/synthetic/failure_cases.py

# Run the reporter benchmarks
benchmark:
    uv run python benchmarks/run.py
