"""Observe bounded project calls with selective CPython monitoring."""

import dis
import inspect
import sys
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
from threading import get_ident

from .arguments import arguments, snapshot_operand
from .frames import relative
from .source import function_source

MAX_RECENT = 16
MAX_REPORT = 8
MAX_CACHE = 4096
SUSPENDING = inspect.CO_GENERATOR | inspect.CO_COROUTINE | inspect.CO_ASYNC_GENERATOR


class CallCapture:
    # Keep classification across tests but never retain live frames or runtime values across tests.
    def __init__(self, config):
        self.config = config
        self.root = config.rootpath.resolve()
        self.limit = config.getoption("context_max_chars")
        self.recent = OrderedDict()
        self.direct = OrderedDict()
        self.paths = {}
        self.production = {}
        self.test_path = None
        self.test_code = None
        self.include_args = config.getoption("context_args")
        self.no_source = config.getoption("context_no_source")
        self.status = "disabled"
        self.include_returns = config.getoption("context_returns")
        self.active = {}
        self.return_offsets = {}
        self.values = {}
        self.monitor = getattr(sys, "monitoring", None)
        self.tool = None
        self.local_codes = set()
        self.thread = None
        self.global_returns = False

    # Resolve each filename once, including excluded third-party code.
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
            if len(self.paths) >= MAX_CACHE:
                self.paths.clear()
            self.paths[filename] = path
        return self.paths[filename]

    # Classify once per code object; the current test path is checked separately.
    def production_path(self, code):
        if code not in self.production:
            path = None if code.co_name.startswith("<") else self.project_path(code)
            if path:
                p = Path(path)
                if (
                    p.name == "conftest.py"
                    or any(part in ("tests", "test") for part in p.parts)
                    or p.name.startswith("test_")
                    or p.stem.endswith("_test")
                ):
                    path = None
            if len(self.production) >= MAX_CACHE:
                self.production.clear()
            self.production[code] = path
        path = self.production[code]
        return path if path != self.test_path else None

    # Retain the latest snapshot of each distinct code object.
    def remember(self, records, code, path, snapshot):
        records[code] = (path, snapshot)
        records.move_to_end(code)
        if len(records) > MAX_RECENT:
            records.popitem(last=False)

    # Materialize entry values while the frame is live, even if the test later passes.
    def entry(self, frame, path):
        code = frame.f_code
        caller = frame.f_back
        caller_path = self.project_path(caller.f_code) if caller is not None else None
        direct = caller is not None and (
            caller.f_code is self.test_code or caller_path == self.test_path
        )
        snapshot = {}
        if self.include_args:
            snapshot["arguments_at_entry"] = arguments(frame, self.limit, self.values)
        if caller_path:
            snapshot["caller"] = {
                "file": caller_path,
                "function": caller.f_code.co_name,
                "line": caller.f_lineno,
            }
        if self.include_returns:
            if code.co_flags & SUSPENDING:
                snapshot["return_status"] = "suspending_function"
            elif len(self.active) < 256:
                snapshot["return_status"] = "not_observed"
                self.active[id(frame)] = snapshot
                if self.tool is not None and code not in self.local_codes:
                    self.enable_returns(code)
            else:
                snapshot["return_status"] = "capture_limit"
        self.remember(self.recent, code, path, snapshot)
        if direct:
            self.remember(self.direct, code, path, snapshot)

    # Enable return callbacks only on observed production code; bound the local-event set.
    def enable_returns(self, code):
        if self.global_returns:
            return
        events = self.monitor.events
        if len(self.local_codes) >= MAX_CACHE:
            # Rare very large tests still retain returns without an unbounded code set.
            self.global_returns = True
            self.monitor.set_events(
                self.tool, self.monitor.get_events(self.tool) | events.PY_RETURN
            )
            return
        self.monitor.set_local_events(self.tool, code, events.PY_RETURN)
        self.local_codes.add(code)

    # Reject non-project events before looking up a live frame.
    def monitored_start(self, code, offset, *unused):
        path = self.production_path(code)
        if path and get_ident() == self.thread:
            frame = sys._getframe(1)
            if frame.f_code is code:
                self.entry(frame, path)

    # Native return and unwind events distinguish actual None returns from exceptions.
    def monitored_return(self, code, offset, value):
        if self.production_path(code) and get_ident() == self.thread:
            frame = sys._getframe(1)
            if frame.f_code is code:
                self.finish_return(frame, value, True)

    # An exceptional exit consumes only the matching active frame.
    def monitored_unwind(self, code, offset, exception):
        if self.production_path(code) and get_ident() == self.thread:
            frame = sys._getframe(1)
            if frame.f_code is code:
                self.finish_return(frame, None, False)

    # The fallback retains profiling semantics on older Python or occupied monitoring IDs.
    def observe(self, frame, event, arg):
        if event == "return":
            if self.include_returns:
                self.observe_return(frame, arg)
        elif event == "call":
            path = self.production_path(frame.f_code)
            if path:
                self.entry(frame, path)

    # Profile returns also fire on exceptional exits; inspect the opcode only on fallback.
    def observe_return(self, frame, value):
        if id(frame) not in self.active:
            return
        code = frame.f_code
        if code not in self.return_offsets:
            if len(self.return_offsets) >= MAX_CACHE:
                self.return_offsets.clear()
            self.return_offsets[code] = {
                instruction.offset
                for instruction in dis.get_instructions(code)
                if instruction.opname in ("RETURN_VALUE", "RETURN_CONST")
            }
        self.finish_return(frame, value, frame.f_lasti in self.return_offsets[code])

    # Cache only exact immutable scalar previews; mutable values are freshly observed.
    def finish_return(self, frame, value, returned):
        snapshot = self.active.pop(id(frame), None)
        if snapshot is None:
            return
        if returned:
            snapshot["return_status"] = "returned"
            snapshot["returned"] = snapshot_operand(
                value, min(self.limit, 300), self.values
            )
        else:
            snapshot["return_status"] = "unwound_or_unknown"

    # Release evidence and scalar previews between tests.
    def clear(self):
        self.recent.clear()
        self.direct.clear()
        self.active.clear()
        self.values.clear()

    # Use an unclaimed non-reserved tool ID without evicting debuggers or coverage tools.
    def claim_monitor(self):
        if self.monitor is None:
            return None
        for tool in (3, 4):
            if self.monitor.get_tool(tool) is None:
                try:
                    self.monitor.use_tool_id(tool, "pytest-context")
                except ValueError:
                    continue
                return tool
        return None

    # Unregister only our callbacks, clear local instrumentation, and release the tool ID.
    def release_monitor(self):
        monitor, tool = self.monitor, self.tool
        if tool is None:
            return
        events = monitor.events
        monitor.set_events(tool, 0)
        for code in self.local_codes:
            monitor.set_local_events(tool, code, 0)
        for event in (
            events.PY_START,
            events.PY_RESUME,
            events.PY_THROW,
            events.PY_RETURN,
            events.PY_UNWIND,
        ):
            monitor.register_callback(tool, event, None)
        self.local_codes.clear()
        self.global_returns = False
        monitor.free_tool_id(tool)
        self.tool = None

    # Monitor the actual call phase, restoring all instrumentation even on exceptional exit.
    @contextmanager
    def phase(self, item):
        self.clear()
        self.test_path = relative(str(item.path), self.root)
        self.test_code = getattr(getattr(item, "function", None), "__code__", None)
        if self.no_source and not self.include_args and not self.include_returns:
            self.status = "disabled"
            yield
            return
        if sys.getprofile() is not None:
            self.status = "existing_profiler"
            yield
            return
        self.tool = self.claim_monitor()
        self.status = "observed"
        if self.tool is not None:
            self.thread = get_ident()
            events = self.monitor.events
            mask = events.PY_START | events.PY_RESUME | events.PY_THROW
            try:
                for event in (events.PY_START, events.PY_RESUME, events.PY_THROW):
                    self.monitor.register_callback(
                        self.tool, event, self.monitored_start
                    )
                if self.include_returns:
                    self.monitor.register_callback(
                        self.tool, events.PY_RETURN, self.monitored_return
                    )
                    self.monitor.register_callback(
                        self.tool, events.PY_UNWIND, self.monitored_unwind
                    )
                    mask |= events.PY_UNWIND
                self.monitor.set_events(self.tool, mask)
                yield
            finally:
                self.release_monitor()
            return
        callback = self.observe
        sys.setprofile(callback)
        try:
            yield
        finally:
            if sys.getprofile() is callback:
                sys.setprofile(None)

    # Materialize source only for retained, ranked failure evidence.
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
                if not self.no_source:
                    record.update(function_source(code, self.limit))
                record.update(snapshot)
                result.append(record)
                if len(result) == MAX_REPORT:
                    return result
        return result
