"""Report profiles only; pytest retains its own configuration and addopts."""

from typing import Literal

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

OPTIONS = {
    "enabled": ("context", bool),
    "format": ("context_format", str),
    "destination": ("context_file", str),
    "output": ("context_output", list),
    "history": ("context_history", str),
    "inventory": ("context_inventory", bool),
    "cache-history": ("context_cache_history", bool),
    "warnings": ("context_warnings", bool),
    "live": ("context_live", bool),
    "no-source": ("context_no_source", bool),
    "no-streams": ("context_no_streams", bool),
    "arguments": ("context_args", bool),
    "returns": ("context_returns", bool),
    "mocks": ("context_mocks", bool),
    "dependencies": ("context_dependencies", bool),
    "compact": ("context_compact", bool),
    "metrics": ("context_metrics", bool),
    "revision": ("context_revision", bool),
    "locals": ("context_locals", bool),
    "verbosity": ("context_verbosity", str),
    "max-chars": ("context_max_chars", int),
    "redact": ("context_redact", bool),
    "redact-fields": ("context_redact_fields", list),
    "redact-patterns": ("context_redact_pattern", list),
    "max-event-bytes": ("context_max_event_bytes", int),
    "include": ("context_include", list),
    "exclude": ("context_exclude", list),
}


# Register typed options through pytest 9.2's native configuration API.
def register_ini(parser):
    for key, (_, kind) in OPTIONS.items():
        ini_type = "linelist" if kind is list else kind
        if key == "verbosity":
            ini_type = Literal["minimal", "standard", "full"]
        parser.addini(
            "context_" + key.replace("-", "_"),
            f"pytest-context default: {key}",
            type=ini_type,
            default=None,
        )


# Native configuration supports pytest.toml, pyproject.toml, INI and -o overrides.
def native_defaults(config):
    result = {}
    for key in OPTIONS:
        value = config.getini("context_" + key.replace("-", "_"))
        if value is not None:
            result[key] = value
    return result


# Validate report-specific settings; do not reinterpret pytest's addopts.
def validate(values):
    if not isinstance(values, dict):
        raise ValueError("profile must be a table")  # noqa: TRY004 - preserve configuration error contract
    result = {}
    for key, value in values.items():
        if key not in OPTIONS:
            raise ValueError(f"unknown report setting: {key}")
        option, kind = OPTIONS[key]
        if type(value) is not kind or (
            kind is list and not all(isinstance(v, str) for v in value)
        ):
            raise ValueError(f"invalid value for {key}")
        if key == "verbosity" and value not in ("minimal", "standard", "full"):
            raise ValueError("invalid verbosity")
        result[option] = (
            ",".join(value) if key in ("include", "exclude", "redact-fields") else value
        )
    return result


# Merge defaults, the selected profile, then actual CLI/addopts values.
def apply_profiles(config):
    from .config import enabled

    name = config.getoption("context_profile")
    path = config.rootpath / "pyproject.toml"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        table = data.get("tool", {}).get("pytest-context", {})
        if not isinstance(table, dict):
            raise ValueError("tool.pytest-context must be a table")  # noqa: TRY004 - preserve configuration error contract
        profiles = table.get("profiles", {})
        if not isinstance(profiles, dict):
            raise ValueError("profiles must be a table")  # noqa: TRY004 - preserve configuration error contract
        settings = validate({k: v for k, v in table.items() if k != "profiles"})
        native = validate(native_defaults(config))
        if native.get("context_output"):
            settings.pop("context_format", None)
            settings.pop("context_file", None)
        if "context_format" in native or "context_file" in native:
            settings.pop("context_output", None)
        settings.update(native)
        if name is not None:
            if name not in profiles:
                raise ValueError(f"unknown context profile: {name}")
            chosen = validate(profiles[name])
            if chosen.get("context_output"):
                settings.pop("context_format", None)
                settings.pop("context_file", None)
            if "context_format" in chosen or "context_file" in chosen:
                settings.pop("context_output", None)
            settings.update(chosen)
        # Destination modes are mutually exclusive. Explicit CLI mode replaces profile mode.
        if config.getoption("context_output"):
            settings.pop("context_format", None)
            settings.pop("context_file", None)
        if (
            config.getoption("context_format") is not None
            or config.getoption("context_file") is not None
        ):
            settings.pop("context_output", None)
        if name is not None or enabled(config) or settings.get("context") is True:
            for key, value in settings.items():
                if config.getoption(key) is None:
                    setattr(config.option, key, value)
        # A profile is an explicit request, even if it contains only capture settings.
        if name is not None:
            config.option.context = True
        if config.option.context_output is None:
            config.option.context_output = []
        if config.option.context_verbosity is None:
            config.option.context_verbosity = "standard"
    except (OSError, ValueError, TypeError) as exc:
        raise pytest.UsageError(f"invalid pytest-context configuration: {exc}") from exc
