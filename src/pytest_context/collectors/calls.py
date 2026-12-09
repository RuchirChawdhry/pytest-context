"""Observe bounded, distinct project calls inside pytest's native call phase."""

import dis
import inspect
import sys
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

from .arguments import arguments
from .assertions import operand
from .frames import relative
from .source import function_source

MAX_RECENT = 16
MAX_REPORT = 8


class CallCapture:
    # Separate direct calls from other calls so noisy helpers cannot displace them.
    def __init__(self, config):
        self.config = config
        self.root = config.rootpath.resolve()
        self.limit = config.getoption("context_max_chars")
        self.recent = OrderedDict()
        self.direct = OrderedDict()
        self.paths = {}
        self.test_path = None
        self.test_code = None
        self.include_args = config.getoption("context_args")
        self.status = "disabled"
        self.include_returns = config.getoption("context_returns")
        self.active = {}
        self.return_offsets = {}

    # Reject interpreter-generated filenames before resolving any real paths.
    def project_path(self, code):
        filename = code.co_filename
        if not filename or filename.startswith("<"):
            return None
        if filename not in self.paths:
            candidate = Path(filename)
            path = (
                relative(filename, self.root)
                if candidate.is_absolute() or candidate.is_file()
                else None
            )
            if path and (
                not (self.root / path).is_file()
                or any(
                    part in (".venv", "venv", "site-packages", "pytest_context")
                    for part in Path(path).parts
                )
            ):
                path = None
            if len(self.paths) >= 4096:
                self.paths.clear()
            self.paths[filename] = path
        return self.paths[filename]

    # Retain the latest snapshot of each distinct code object, with bounded memory.
    def remember(self, records, code, path, snapshot):
        records[code] = (path, snapshot)
        records.move_to_end(code)
        if len(records) > MAX_RECENT:
            records.popitem(last=False)

    # Observe actual entries; direct calls are given a separate retention budget.
    def observe(self, frame, event, arg):
        if event == "return":
            if self.include_returns:
                self.observe_return(frame, arg)
            return
        if event != "call":
            return
        code = frame.f_code
        if code.co_name.startswith("<"):
            return
        path = self.project_path(code)
        if not path or path == self.test_path or Path(path).name == "conftest.py":
            return
        if (
            any(part in ("tests", "test") for part in Path(path).parts)
            or Path(path).name.startswith("test_")
            or Path(path).stem.endswith("_test")
        ):
            return
        caller = frame.f_back
        direct = caller is not None and (
            caller.f_code is self.test_code
            or self.project_path(caller.f_code) == self.test_path
        )
        snapshot = {}
        if self.include_args:
            snapshot["arguments_at_entry"] = arguments(frame, self.limit)
        if caller is not None:
            caller_path = self.project_path(caller.f_code)
            if caller_path:
                snapshot["caller"] = {
                    "file": caller_path,
                    "function": caller.f_code.co_name,
                    "line": caller.f_lineno,
                }
        if self.include_returns:
            # Frames are never retained. Suspensions are not ordinary returns.
            flags = (
                inspect.CO_GENERATOR | inspect.CO_COROUTINE | inspect.CO_ASYNC_GENERATOR
            )
            if code.co_flags & flags:
                snapshot["return_status"] = "suspending_function"
            elif len(self.active) < 256:
                snapshot["return_status"] = "not_observed"
                self.active[id(frame)] = snapshot
            else:
                snapshot["return_status"] = "capture_limit"
        self.remember(self.recent, code, path, snapshot)
        if direct:
            self.remember(self.direct, code, path, snapshot)

    # Profile return events also fire on exceptional exits; inspect the opcode.
    def observe_return(self, frame, value):
        snapshot = self.active.pop(id(frame), None)
        if snapshot is None:
            return
        code = frame.f_code
        if code not in self.return_offsets:
            if len(self.return_offsets) >= 4096:
                self.return_offsets.clear()
            self.return_offsets[code] = {
                instruction.offset
                for instruction in dis.get_instructions(code)
                if instruction.opname in ("RETURN_VALUE", "RETURN_CONST")
            }
        if frame.f_lasti in self.return_offsets[code]:
            snapshot["return_status"] = "returned"
            snapshot["returned"] = operand(value, min(self.limit, 300))
        else:
            snapshot["return_status"] = "unwound_or_unknown"

    # Reset both retention buffers between tests.
    def clear(self):
        self.recent.clear()
        self.direct.clear()
        self.active.clear()

    # Never replace an already installed profiler.
    @contextmanager
    def phase(self, item):
        self.clear()
        self.test_path = relative(str(item.path), self.root)
        self.test_code = getattr(getattr(item, "function", None), "__code__", None)
        if (
            self.config.getoption("context_no_source")
            and not self.include_args
            and not self.include_returns
        ):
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

    # Prefer direct calls, then fill the remaining budget with recent distinct calls.
    def evidence(self):
        result = []
        seen = set()
        for records, direct in ((self.direct, True), (self.recent, False)):
            for code in reversed(records):
                if code in seen:
                    continue
                seen.add(code)
                path, snapshot = records[code]
                record = {
                    "file": path,
                    "function": code.co_name,
                    "line": code.co_firstlineno,
                    "direct_test_call": direct,
                }
                if not self.config.getoption("context_no_source"):
                    record.update(function_source(code, self.limit))
                record.update(snapshot)
                result.append(record)
                if len(result) == MAX_REPORT:
                    return result
        return result
