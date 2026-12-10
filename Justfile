default:
    @just --list

# Sync the development environment
install:
    uv sync --python 3.13 --extra test --group quality

# Apply Ruff lint fixes, including unsafe fixes, and format
fix:
    uv run --python 3.13 --extra test --group quality ruff check --fix --unsafe-fixes --exit-zero .
    uv run --no-sync ruff format .
    uv run --no-sync ruff check .

# Run the plugin test suite
test:
    uv run --python 3.13 --extra test pytest -x -q -p no:context -n 2 --dist worksteal --durations=20 --durations-min=0

# Run the plugin test suite serially with phase timings
test-serial:
    uv run --python 3.13 --extra test pytest -x -q -p no:context -n 0 --durations=20 --durations-min=0

# Run fail-fast tests with two xdist workers and slowest phase timings
test-parallel:
    uv run --python 3.13 --extra test pytest -x -q -p no:context -n 2 --dist worksteal --durations=20 --durations-min=0

# Compare serial and xdist execution with phase timings
benchmark-parallel *args:
    uv run --python 3.13 --extra test python benchmarks/parallel.py {{args}}

# Run native tests and both reporters in the same synced environment
validate: install
    just fix
    uv run --no-sync pytest -x -q -p no:context -n 2 --dist worksteal --durations=20 --durations-min=0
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
