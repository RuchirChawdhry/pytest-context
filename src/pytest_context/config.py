"""Explicit opt-in keeps ordinary pytest runs unchanged."""
from pathlib import Path


# Register the public configuration surface.
def add_options(parser):
    group = parser.getgroup("context")
    group.addoption("--context", action="store_true", help="Write agent failure context")
    group.addoption("--context-file", default=".pytest-context/report.jsonl", help="JSONL output path")
    group.addoption("--context-live", action="store_true", help="Show compact failures immediately")
    group.addoption("--context-no-source", action="store_true", help="Exclude function source")
    group.addoption("--context-no-streams", action="store_true", help="Exclude captured output")
    group.addoption("--context-locals", action="store_true", help="Include bounded local scalar values (sensitive)")
    group.addoption("--context-max-chars", type=int, default=4000, help="Maximum characters per text field")


# Resolve output relative to the invocation directory, not the source root.
def output_path(config):
    return Path(config.invocation_params.dir) / config.getoption("context_file")
