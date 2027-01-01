"""Apply pytest's traceback hiding and project-aware frame selection."""

from functools import lru_cache
from pathlib import Path


# Pytest's own frame wrapper understands callable __tracebackhide__.
def hidden_frames(excinfo):
    hidden = set()
    for entry in excinfo.traceback:
        try:
            if entry.ishidden(excinfo):
                hidden.add((entry.frame.raw, entry.lineno + 1))
        except Exception:  # noqa: BLE001, S112 - user traceback-hiding hook may fail
            # Diagnostics must not turn a test failure into an internal error.
            continue
    return hidden


# Cache path part classification; paths repeat heavily across failures.
@lru_cache(maxsize=8192)
def _is_external_path(path):
    return any(part in (".venv", "venv", "site-packages") for part in Path(path).parts)


# Exclude common installed dependency locations inside the project root.
def project_frame(path):
    return path is not None and not _is_external_path(path)


# Keep the outer project entry and innermost failure frames when shortening.
def select_frames(entries, limit):
    if len(entries) <= limit:
        return entries
    return [entries[0], *entries[-(limit - 1) :]] if limit > 1 else entries[-1:]
