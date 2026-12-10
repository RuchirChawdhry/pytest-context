"""Pytest entry point."""

import re
import sys
from pathlib import Path

import pytest

from .config import add_options, apply_fields, apply_verbosity, enabled, outputs
from .profiles import apply_profiles, register_ini
from .state import REDACTOR, REPORTER


# Expose the opt-in flags through pytest's normal CLI.
def pytest_addoption(parser):
    add_options(parser)
    register_ini(parser)


# Configure after pytest's terminal reporter registers so stream reports stay clean.
@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    apply_profiles(config)
    if (
        config.getoption("context_schedule") != "native"
        or config.getoption("context_adaptive_workers")
        or config.getoption("context_worker_stats")
        or config.getoption("context_affinity")
    ):
        from .scheduling import configure_scheduling

        configure_scheduling(config)
    if not enabled(config):
        return
    from .hooks import Reporter

    apply_verbosity(config)
    apply_fields(config)
    config.stash[REDACTOR] = None
    fields = config.getoption("context_redact_fields")
    patterns = config.getoption("context_redact_pattern") or []
    if config.getoption("context_redact") or fields is not None or patterns:
        from .processors.redaction import Redactor

        names = (
            [name.strip() for name in fields.split(",")] if fields is not None else None
        )
        if names is not None and not all(names):
            raise pytest.UsageError("redaction field names must not be empty")
        try:
            config.stash[REDACTOR] = Redactor(names, patterns)
        except re.error as exc:
            raise pytest.UsageError(
                f"invalid context redaction pattern: {exc}"
            ) from exc
    event_limit = config.getoption("context_max_event_bytes")
    if event_limit is not None and event_limit < 512:
        raise pytest.UsageError("--context-max-event-bytes must be at least 512")
    if config.getoption("context_max_chars") < 64:
        raise pytest.UsageError("--context-max-chars must be at least 64")
    # Workers enrich native TestReports; pytest/xdist serializes their primitive fields.
    # Only the controller owns files, run identity, history and sequence numbers.
    if hasattr(config, "workerinput"):
        config.stash[REPORTER] = Reporter(config, None)
        config.pluginmanager.register(config.stash[REPORTER], "context-reporter")
        return
    targets = outputs(config)
    if config.getoption("context_worker_stats"):
        stats_path = (
            Path(config.invocation_params.dir)
            / config.getoption("context_worker_stats")
        ).resolve()
        if any(target == stats_path for _, target in targets):
            raise pytest.UsageError("worker stats and report destinations must differ")
        if (
            config.getoption("context_history")
            and (
                Path(config.invocation_params.dir) / config.getoption("context_history")
            ).resolve()
            == stats_path
        ):
            raise pytest.UsageError("worker stats and history destinations must differ")
    history = None
    if config.getoption("context_cache_history"):
        from .processors.delta import CacheHistory

        if config.getoption("context_history"):
            raise pytest.UsageError(
                "choose either --context-history or --context-cache-history"
            )
        cache = getattr(config, "cache", None)
        if cache is None:
            raise pytest.UsageError(
                "--context-cache-history requires pytest cacheprovider"
            )
        try:
            history = CacheHistory(cache)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise pytest.UsageError(f"invalid context cache history: {exc}") from exc
    if config.getoption("context_history"):
        from .processors.delta import History

        path = (
            Path(config.invocation_params.dir) / config.getoption("context_history")
        ).resolve()
        if any(target == path for _, target in targets):
            raise pytest.UsageError("history and report destinations must differ")
        try:
            history = History(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise pytest.UsageError(f"invalid context history: {exc}") from exc
    if any(isinstance(target, str) for _, target in targets):
        if config.getoption("context_live"):
            raise pytest.UsageError(
                "--context-live cannot be combined with a stdout/stderr report"
            )
        if config.getoption("capture") in ("no", "tee-sys"):
            raise pytest.UsageError("stdout/stderr reports require --capture=fd or sys")
        terminal = config.pluginmanager.getplugin("terminalreporter")
        if terminal is not None:
            config.pluginmanager.unregister(terminal)
        # xdist may already have retained a reference to the native terminal.
        distributed_terminal = config.pluginmanager.getplugin("terminaldistreporter")
        if distributed_terminal is not None:
            config.pluginmanager.unregister(distributed_terminal)
        dsession = config.pluginmanager.getplugin("dsession")
        if dsession is not None:
            dsession.terminal = None
    from .storage import Storage

    try:
        storage = Storage(
            targets,
            {"stdout": sys.stdout, "stderr": sys.stderr},
            compact=config.getoption("context_compact"),
        )
    except OSError as exc:
        raise pytest.UsageError(f"cannot open context report: {exc}") from exc
    config.add_cleanup(storage.close)
    config.stash[REPORTER] = Reporter(config, storage, history)
    config.pluginmanager.register(config.stash[REPORTER], "context-reporter")


# Let native xdist choose its usual count unless adaptive scheduling is requested.
@pytest.hookimpl(optionalhook=True, tryfirst=True)
def pytest_xdist_auto_num_workers(config):
    if not config.getoption("context_adaptive_workers", default=False):
        return None
    from .scheduling import auto_workers

    return auto_workers(config)
