"""Pytest entry point."""
import sys
import pytest
from .config import add_options, enabled, outputs, apply_verbosity
from .hooks import Reporter
from .storage import Storage


# Expose the opt-in flags through pytest's normal CLI.
def pytest_addoption(parser):
    add_options(parser)


# Configure after pytest's terminal reporter registers so stream reports stay clean.
@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    if not enabled(config):
        return
    apply_verbosity(config)
    if config.getoption("context_max_chars") < 64:
        raise pytest.UsageError("--context-max-chars must be at least 64")
    if hasattr(config, "workerinput") or config.getoption("numprocesses", default=None) not in (None, 0, "0"):
        raise pytest.UsageError("pytest-context 0.1 requires a serial run; use -n0")
    targets = outputs(config)
    if any(isinstance(target, str) for _, target in targets):
        if config.getoption("context_live"):
            raise pytest.UsageError("--context-live cannot be combined with a stdout/stderr report")
        if config.getoption("capture") in ("no", "tee-sys"):
            raise pytest.UsageError("stdout/stderr reports require --capture=fd or sys")
        terminal = config.pluginmanager.getplugin("terminalreporter")
        if terminal is not None:
            config.pluginmanager.unregister(terminal)
    try:
        storage = Storage(targets, {"stdout": sys.stdout, "stderr": sys.stderr})
    except OSError as exc:
        raise pytest.UsageError(f"cannot open context report: {exc}") from exc
    config.add_cleanup(storage.close)
    config.pluginmanager.register(Reporter(config, storage), "context-reporter")
