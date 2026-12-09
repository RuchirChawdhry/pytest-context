"""Pytest entry point."""
import pytest
from .config import add_options, output_path
from .hooks import Reporter
from .storage import Storage


# Expose the opt-in flags through pytest's normal CLI.
def pytest_addoption(parser):
    add_options(parser)


# Register a reporter only when explicitly enabled.
def pytest_configure(config):
    if not config.getoption("context"):
        return
    if config.getoption("context_max_chars") < 64:
        raise pytest.UsageError("--context-max-chars must be at least 64")
    if hasattr(config, "workerinput") or config.getoption("numprocesses", default=None) not in (None, 0, "0"):
        raise pytest.UsageError("pytest-context 0.1 requires a serial run; use -n0")
    try:
        storage = Storage(output_path(config))
    except OSError as exc:
        raise pytest.UsageError(f"cannot open context report: {exc}") from exc
    config.add_cleanup(storage.close)
    config.pluginmanager.register(Reporter(config, storage), "context-reporter")
