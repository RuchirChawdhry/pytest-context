"""Extract project traceback frames while the exception is still alive."""
import inspect
import linecache
from pathlib import Path
from ..processors.budget import clip


# Use project-relative paths and exclude external paths from normal frames.
def relative(filename, root):
    try:
        return Path(filename).resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        return None


# Avoid invoking arbitrary user-defined repr implementations.
def scalar_locals(frame, limit):
    result = {}
    for name, value in list(frame.f_locals.items())[:24]:
        if any(word in name.lower() for word in ("password", "secret", "token", "credential", "key")):
            result[name] = "[redacted]"
        elif type(value) in (str, int, float, bool, type(None)):
            try:
                result[name] = clip(repr(value), min(limit, 300))
            except ValueError:
                result[name] = "[unrepresentable]"
    return result


# Preserve the actual failing line even when the enclosing function is unavailable.
def frames(tb, root, config):
    result = []
    fallback = None
    limit = config.getoption("context_max_chars")
    while tb is not None:
        frame = tb.tb_frame
        filename = frame.f_code.co_filename
        path = relative(filename, root)
        line = tb.tb_lineno
        entry = {"file": path or Path(filename).name, "line": line,
                 "function": frame.f_code.co_name, "statement": clip(linecache.getline(filename, line).strip(), limit)}
        fallback = entry
        if path is not None and not any(p in Path(path).parts for p in (".venv", "venv", "site-packages")):
            if not config.getoption("context_no_source") and frame.f_code.co_name != "<module>":
                try:
                    source, start = inspect.getsourcelines(frame.f_code)
                    entry.update(source=clip("".join(source), limit), source_start=start)
                except (OSError, TypeError):
                    pass
            if config.getoption("context_locals"):
                entry["locals"] = scalar_locals(frame, limit)
            result.append(entry)
        tb = tb.tb_next
    return result[-8:] or ([fallback] if fallback else [])
