"""Observe recent project calls inside pytest's native call phase."""
from collections import deque
from contextlib import contextmanager
from pathlib import Path
import sys

from .frames import relative
from .arguments import arguments
from .source import function_source


class CallCapture:
    # Retain bounded code identities, not live frames or returned values.
    def __init__(self, config):
        self.config = config
        self.root = config.rootpath.resolve()
        self.limit = config.getoption("context_max_chars")
        self.recent = deque(maxlen=16)
        self.paths = {}
        self.test_path = None
        self.status = "disabled"

    # Cache path classification because profiling sees every Python call.
    def project_path(self, code):
        if code not in self.paths:
            path = (None if code.co_filename.startswith("<") else
                    relative(code.co_filename, self.root))
            if path and any(part in (".venv", "venv", "site-packages", "pytest_context") for part in Path(path).parts):
                path = None
            if len(self.paths) >= 2048:
                self.paths.clear()
            self.paths[code] = path
        return self.paths[code]

    # Record actual entry locations even when a function subsequently returns.
    def observe(self, frame, event, arg):
        if event != "call":
            return
        code = frame.f_code
        if code.co_name.startswith("<"):
            return
        path = self.project_path(code)
        if not path or path == self.test_path or Path(path).name == "conftest.py":
            return
        if any(part in ("tests", "test") for part in Path(path).parts) or Path(path).name.startswith("test_") or Path(path).stem.endswith("_test"):
            return
        snapshot = arguments(frame, self.limit) if self.config.getoption("context_args") else {}
        # Repeated calls must not evict unrelated production functions.
        for previous in tuple(self.recent):
            if previous[0] is code:
                self.recent.remove(previous)
                break
        self.recent.append((code, path, snapshot))

    # Never replace a debugger/profiler already active in this thread.
    @contextmanager
    def phase(self, item):
        self.recent.clear()
        self.test_path = relative(str(item.path), self.root)
        if self.config.getoption("context_no_source") and not self.config.getoption("context_args"):
            self.status = "disabled"
            yield
            return
        if sys.getprofile() is not None:
            self.status = "existing_profiler"
            yield
            return
        callback = self.observe
        self.status = "observed"
        sys.setprofile(callback)
        try:
            yield
        finally:
            if sys.getprofile() is callback:
                sys.setprofile(None)

    # Materialize only the most recent distinct functions after failure.
    def evidence(self):
        result = []
        seen = set()
        for code, path, snapshot in reversed(self.recent):
            if code in seen:
                continue
            seen.add(code)
            record = {"file": path, "function": code.co_name, "line": code.co_firstlineno}
            if not self.config.getoption("context_no_source"):
                record.update(function_source(code, self.limit))
            if self.config.getoption("context_args"):
                record["arguments_at_entry"] = snapshot
            result.append(record)
            if len(result) == 8:
                break
        return list(reversed(result))
