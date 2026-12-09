default:
    @just --list

# Sync the development environment
install:
    uv sync --python 3.13 --extra test

# Run the plugin test suite
test:
    uv run --python 3.13 --extra test pytest -x -q -p no:context

# Run native tests and both reporters in the same synced environment
validate: install
    uv run --no-sync pytest -x -q -p no:context
    uv run --no-sync python scripts/validate_reporters.py

# Run intentionally failing synthetic tests
demo:
    uv run pytest --context benchmarks/synthetic/failure_cases.py

# Run the reporter benchmarks
benchmark:
    uv run python benchmarks/run.py

# Measure agentic reporter metrics (Linux RSS)
benchmark-agentic *args:
    uv run --python 3.13 --extra benchmark python benchmarks/agentic_metrics.py --encoding o200k_base {{args}}
