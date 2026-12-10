"""Select report formats and destinations independently."""

from pathlib import Path

import pytest

from .state import FIELDS

FORMATS = {
    "json": "json",
    "json-ctrf": "ctrf.json",
    "yaml": "yaml",
    "jsonl": "jsonl",
    "toml": "toml",
    "text": "txt",
    "markdown": "md",
}
ALIASES = {"ctrf": "json-ctrf", "yml": "yaml", "txt": "text", "md": "markdown"}


# Preserve existing flags and expose repeatable format/destination pairs.
def add_options(parser):
    group = parser.getgroup("context")
    group.addoption(
        "--context-schedule",
        choices=("native", "duration", "failure", "fixture"),
        default="native",
        help="Opt-in historical test ordering or fixture affinity",
    )
    group.addoption(
        "--context-adaptive-workers",
        action="store_true",
        help="Use historical workload size to choose xdist -n auto workers",
    )
    group.addoption(
        "--context-max-workers",
        type=int,
        default=8,
        help="Upper bound for adaptive worker selection",
    )
    group.addoption(
        "--context-affinity",
        action="append",
        default=[],
        help="Reusable fixture name to group with --context-schedule fixture",
    )
    group.addoption(
        "--context-worker-stats",
        metavar="PATH",
        help="Write process-local worker utilization and peak memory JSON",
    )
    group.addoption(
        "--context-returns",
        action="store_true",
        default=None,
        help="Capture bounded actual return values (sensitive)",
    )
    group.addoption(
        "--context-mocks",
        action="store_true",
        default=None,
        help="Capture native unittest.mock assertion evidence (sensitive)",
    )
    group.addoption(
        "--context-dependencies",
        action="store_true",
        default=None,
        help="Include bounded local import dependencies",
    )
    group.addoption(
        "--context-compact",
        action="store_true",
        default=None,
        help="Deduplicate independent JSONL evidence",
    )
    group.addoption(
        "--context-metrics",
        action="store_true",
        default=None,
        help="Measure failure processing and flush latency",
    )
    group.addoption(
        "--context-revision",
        action="store_true",
        default=None,
        help="Include Git revision and working-tree state",
    )
    group.addoption(
        "--context",
        action="store_true",
        default=None,
        help="Stream agent failure context as JSONL to stdout",
    )
    group.addoption(
        "--context-format", default=None, help="Report format: " + ", ".join(FORMATS)
    )
    group.addoption(
        "--context-file",
        default=None,
        help="Output path, stdout (default), - or stderr",
    )
    group.addoption(
        "--context-output",
        action="append",
        default=None,
        metavar="FORMAT=DEST",
        help="Repeatable output; DEST is path, stdout, - or stderr",
    )
    group.addoption(
        "--context-inventory",
        action="store_true",
        default=None,
        help="Export selected test IDs from native collection",
    )
    group.addoption(
        "--context-cache-history",
        action="store_true",
        default=None,
        help="Store failure identities using pytest cache",
    )
    group.addoption(
        "--context-warnings",
        action="store_true",
        default=None,
        help="Include bounded native pytest warnings",
    )
    group.addoption(
        "--context-history",
        metavar="PATH",
        default=None,
        help="Compare with and update a failure history file",
    )
    group.addoption(
        "--context-live",
        action="store_true",
        default=None,
        help="Show compact failures immediately",
    )
    group.addoption(
        "--context-no-source",
        action="store_true",
        default=None,
        help="Exclude function source",
    )
    group.addoption(
        "--context-no-streams",
        action="store_true",
        default=None,
        help="Exclude captured output",
    )
    group.addoption(
        "--context-args",
        action="store_true",
        default=None,
        help="Capture bounded function arguments (sensitive)",
    )
    group.addoption(
        "--context-locals",
        action="store_true",
        default=None,
        help="Include bounded local scalar values (sensitive)",
    )
    group.addoption(
        "--context-verbosity",
        choices=("minimal", "standard", "full"),
        default=None,
        help="Diagnostic detail level",
    )
    group.addoption(
        "--context-profile",
        default=None,
        help="Named report profile from pyproject.toml",
    )
    group.addoption(
        "--context-include",
        default=None,
        help="Comma-separated diagnostic fields to include",
    )
    group.addoption(
        "--context-exclude",
        default=None,
        help="Comma-separated diagnostic fields to exclude",
    )
    group.addoption(
        "--context-redact",
        action="store_true",
        default=None,
        help="Enable best-effort diagnostic redaction",
    )
    group.addoption(
        "--context-redact-fields",
        default=None,
        help="Comma-separated sensitive name fragments",
    )
    group.addoption(
        "--context-redact-pattern",
        action="append",
        default=None,
        help="Repeatable regular expression for evidence redaction",
    )
    group.addoption(
        "--context-max-event-bytes",
        type=int,
        default=None,
        help="Maximum compact JSONL bytes per failure event",
    )
    group.addoption(
        "--context-max-chars",
        type=int,
        default=None,
        help="Maximum characters per text field",
    )


# Normalize aliases and reject overlapping destinations before opening files.
def outputs(config):
    explicit = config.getoption("context_output")
    fmt = config.getoption("context_format")
    dest = config.getoption("context_file")
    if explicit and (fmt is not None or dest is not None):
        raise pytest.UsageError(
            "use --context-output or --context-format/--context-file, not both"
        )
    pairs = []
    for value in explicit:
        name, sep, target = value.partition("=")
        if not sep or not target:
            raise pytest.UsageError("--context-output requires FORMAT=DEST")
        pairs.append((name, target))
    if not explicit:
        pairs.append(("jsonl" if fmt is None else fmt, dest))
    result = []
    seen = set()
    for name, target in pairs:
        name = ALIASES.get(name.lower(), name.lower())
        if name not in FORMATS:
            raise pytest.UsageError(f"unknown context format: {name}")
        target = "stdout" if target in (None, "-") else target
        if not target:
            raise pytest.UsageError("context destination must not be empty")
        if target not in ("stdout", "stderr"):
            target = (Path(config.invocation_params.dir) / target).resolve()
        if target in seen:
            raise pytest.UsageError(f"duplicate context destination: {target}")
        seen.add(target)
        result.append((name, target))
    return result


# Explicit output options also opt into the plugin.
def enabled(config):
    return (
        config.getoption("context_format") is not None
        or config.getoption("context_file") is not None
        or config.getoption("context_max_event_bytes") is not None
        or any(
            config.getoption(name)
            for name in (
                "context",
                "context_output",
                "context_live",
                "context_history",
                "context_inventory",
                "context_cache_history",
                "context_warnings",
                "context_returns",
                "context_mocks",
                "context_dependencies",
                "context_compact",
                "context_metrics",
                "context_revision",
                "context_include",
                "context_exclude",
                "context_max_event_bytes",
                "context_redact",
                "context_redact_fields",
                "context_redact_pattern",
            )
        )
    )


# Apply presets without overriding explicit per-field exclusions or limits.
def apply_verbosity(config):
    level = config.getoption("context_verbosity")
    if config.getoption("context_max_chars") is None:
        config.option.context_max_chars = {
            "minimal": 800,
            "standard": 4000,
            "full": 16000,
        }[level]
    if level == "minimal":
        config.option.context_no_source = True
        config.option.context_no_streams = True


# Bound frame count separately from per-field character limits.
def frame_limit(config):
    return {"minimal": 1, "standard": 8, "full": 24}[
        config.getoption("context_verbosity")
    ]


# Explicit report selection enables only the requested sensitive collectors.
def apply_fields(config):
    from .processors.fields import parse_fields

    try:
        include = parse_fields(config.getoption("context_include"))
        exclude = parse_fields(config.getoption("context_exclude")) or set()
    except ValueError as exc:
        raise pytest.UsageError(str(exc)) from exc
    if include is not None:
        config.option.context_args = (
            config.option.context_args or "arguments" in include
        )
        config.option.context_locals = (
            config.option.context_locals or "locals" in include
        )
        if "source" not in include:
            config.option.context_no_source = True
    for name in ("returns", "mocks", "dependencies"):
        if include is not None and name in include:
            setattr(config.option, "context_" + name, True)
        if name in exclude:
            setattr(config.option, "context_" + name, False)
    if "source" in exclude:
        config.option.context_no_source = True
    if "arguments" in exclude:
        config.option.context_args = False
    if "locals" in exclude:
        config.option.context_locals = False
    config.stash[FIELDS] = (include, exclude)
