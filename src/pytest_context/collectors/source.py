"""Bounded, revision-aware source extraction shared by traceback and observed calls."""

import inspect
import linecache
import os
from functools import lru_cache
from hashlib import blake2b
from pathlib import Path

from ..processors.budget import clip

REVISIONS = {}


# Cache clipped source by code and on-disk revision; never cache live frames.
@lru_cache(maxsize=1024)
def extract(code, revision, limit):
    try:
        lines, start = inspect.getsourcelines(code)
        return clip("".join(lines), limit), start
    except (OSError, TypeError, IndexError):
        return None


# Invalidate linecache even for same-size edits with restored modification times.
def function_source(code, limit):
    filename = code.co_filename
    try:
        path = os.path.abspath(filename)
        info = os.stat(path)
        revision = (
            path,
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
            # Windows ctime records creation, so restored mtime can hide edits.
            blake2b(Path(path).read_bytes(), digest_size=16).digest()
            if os.name == "nt"
            else None,
        )
    except (OSError, ValueError):
        # Generated or loader-provided sources may change without a filesystem revision.
        result = extract.__wrapped__(code, None, limit)
    else:
        if REVISIONS.get(filename) != revision:
            if len(REVISIONS) >= 1024:
                REVISIONS.clear()
                extract.cache_clear()
            REVISIONS[filename] = revision
            linecache.cache.pop(filename, None)
        result = extract(code, revision, limit)
    if result is None:
        return {}
    text, start = result
    return {"source": text, "source_start": start}
