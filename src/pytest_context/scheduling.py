"""Opt-in scheduling and telemetry on top of native pytest and xdist."""

import hashlib
import json
import math
import os
import sys
from pathlib import Path
from time import perf_counter

import pytest

CACHE_KEY = "context/schedule-v1"
MAX_HISTORY = 20000
WIRE_KEY = "pytest_context_schedule_v1"
STATS_KEY = "pytest_context_worker_stats_v1"


# Bound and validate cache input; old, malformed or absent data is a cold start.
def clean_history(data):
    if not isinstance(data, dict):
        return {}
    result = {}
    for key, row in list(data.items())[-MAX_HISTORY:]:
        if not isinstance(key, str) or not isinstance(row, dict):
            continue
        seconds = row.get("seconds")
        if (
            type(seconds) not in (int, float)
            or not math.isfinite(seconds)
            or seconds < 0
        ):
            continue
        result[key] = {
            "seconds": float(seconds),
            "failed": row.get("failed") is True,
            "runs": min(1000000, max(1, row.get("runs", 1)))
            if type(row.get("runs", 1)) is int
            else 1,
        }
    return result


# Strip only xdist's loadgroup suffix, never an @ inside a parameter ID.
def canonical_nodeid(nodeid, loadgroup=False):
    if loadgroup and nodeid.rfind("@") > nodeid.rfind("]"):
        return nodeid.rsplit("@", 1)[0]
    return nodeid


# Use the same selection signature before worker startup and at session finish.
def selection(config):
    return [
        *map(str, config.args),
        str(config.getoption("keyword", default="")),
        str(config.getoption("markexpr", default="")),
        str(config.getoption("lf", default=False)),
    ]


# Read the native cache before pytest_configure when xdist asks for worker count.
def cache_snapshot(config):
    if config.getoption("cacheclear", default=False):
        return {}
    cache = getattr(config, "cache", None)
    if cache is not None:
        data = cache.get(CACHE_KEY, {})
    elif config.pluginmanager.hasplugin("cacheprovider"):
        try:
            directory = Path(
                os.path.expandvars(os.path.expanduser(str(config.getini("cache_dir"))))
            )
            path = config.rootpath / directory / "v" / CACHE_KEY
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {}
    else:
        return {}
    return data if isinstance(data, dict) else {}


# Favor long work first; failure mode places previous failures before other tests.
def priority(nodeid, history, mode):
    row = history.get(nodeid, {})
    return (
        -int(mode == "failure" and row.get("failed", False)),
        -row.get("seconds", 0.0),
        nodeid,
    )


# Estimate useful parallelism from the previous complete matching selection.
def recommended_workers(snapshot, signature, cpu, cap):
    limit = max(1, min(cpu, cap))
    last = snapshot.get("last")
    if not isinstance(last, dict) or last.get("selection") != signature:
        return min(2, limit)
    seconds, count = last.get("seconds"), last.get("count")
    if (
        type(seconds) not in (int, float)
        or not math.isfinite(seconds)
        or seconds < 0
        or type(count) is not int
        or count < 1
    ):
        return min(2, limit)
    # Aim for at least two seconds of historical test work per process.
    return max(1, min(limit, count, math.ceil(seconds / 2)))


# Honor native explicit environment overrides; xdist applies its own maxprocesses cap.
def auto_workers(config):
    if not config.getoption("context_adaptive_workers", default=False):
        return None
    if os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS"):
        return None
    cpu = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    return recommended_workers(
        cache_snapshot(config),
        selection(config),
        cpu,
        config.getoption("context_max_workers"),
    )


# xdist 3.8 writes the legacy _nodeid, which pytest 9.2 no longer reads.
# Remove once the released xdist supports structured NodeId (pytest issue #15303).
def restore_loadgroup_ids(items):
    for item in items:
        wanted = vars(item).get("_nodeid")
        current = item.nodeid
        if (
            isinstance(wanted, str)
            and wanted.startswith(current + "@")
            and list(item.iter_markers("xdist_group"))
            and hasattr(item, "_id")
        ):
            from _pytest.nodeid import coerce_node_id

            item._id = coerce_node_id(wanted)


# Choose a reusable fixture identity, scoped to its actual reuse boundary.
def affinity_key(item, requested):
    info = getattr(item, "_fixtureinfo", None)
    if info is None:
        return None
    keys = []
    indices = getattr(getattr(item, "callspec", None), "indices", {})
    for name in item.fixturenames:
        if requested and name not in requested:
            continue
        definitions = info.name2fixturedefs.get(name)
        if not definitions:
            continue
        fixture = definitions[-1]
        scope = fixture.scope
        if scope == "function" or (scope == "session" and not requested):
            continue
        # Avoid grouping all tests by third-party implicit fixtures.
        if not requested and not fixture.has_location:
            continue
        base = fixture.baseid
        module = item.nodeid.split("::", 1)[0]
        if scope == "class":
            boundary = item.parent.nodeid
        elif scope == "module":
            boundary = module
        elif scope == "package":
            boundary = base
        else:
            boundary = "session"
        key = (name, base, scope, boundary, indices.get(name, -1))
        keys.append(
            (
                requested.index(name) if requested else 0,
                {"session": 0, "package": 1, "module": 2, "class": 3}[scope],
                key,
            )
        )
    return min(keys)[-1] if keys else None


# Peak RSS is process-local; Windows reports peak working set, not committed memory.
def peak_rss_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        try:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(Counters),
                wintypes.DWORD,
            ]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            if psapi.GetProcessMemoryInfo(
                kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
            ):
                return counters.PeakWorkingSetSize
        except (AttributeError, OSError):
            pass
        return None
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform == "darwin":
            return int(peak)
        if sys.platform.startswith("linux"):
            return int(peak * 1024)
    except (ImportError, OSError):
        pass
    return None


class Scheduling:
    # All workers receive an identical controller snapshot; only the controller writes cache.
    def __init__(self, config):
        self.config = config
        self.worker = getattr(config, "workerinput", None)
        self.mode = config.getoption("context_schedule")
        self.adaptive = config.getoption("context_adaptive_workers")
        self.target = config.getoption("context_worker_stats")
        self.cache_enabled = self.mode != "native" or self.adaptive
        self.loadgroup = config.getoption(
            "dist", default=None
        ) == "loadgroup" or config.getoption("loadgroup", default=False)
        data = (
            self.worker.get(WIRE_KEY, {})
            if self.worker is not None
            else cache_snapshot(config)
        )
        self.history = clean_history(data.get("history", {}))
        self.previous = data.get("last")
        self.pending = {}
        self.completed = {}
        self.collected = None
        self.started = None
        self.active = 0.0
        self.executed = 0
        self.workers = {}
        self.distributed = False

    # Transfer one immutable history snapshot to all workers, including restarted ones.
    @pytest.hookimpl(optionalhook=True)
    def pytest_configure_node(self, node):
        self.distributed = True
        node.workerinput[WIRE_KEY] = {"history": self.history}

    # Mark affinity before xdist rewrites node IDs; order after native deselection.
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection_modifyitems(self, items):
        if self.mode == "fixture" and self.loadgroup:
            requested = self.config.getoption("context_affinity")
            for item in items:
                if list(item.iter_markers("xdist_group")):
                    continue
                key = affinity_key(item, requested)
                if key is not None:
                    digest = hashlib.sha256(repr(key).encode()).hexdigest()[:20]
                    item.add_marker(pytest.mark.xdist_group(name="pc-" + digest))
        result = yield
        if self.mode == "fixture" and self.loadgroup:
            restore_loadgroup_ids(items)
        if self.mode in ("duration", "failure", "fixture"):
            order = "duration" if self.mode == "fixture" else self.mode
            items.sort(
                key=lambda item: priority(
                    canonical_nodeid(item.nodeid, self.loadgroup), self.history, order
                )
            )
        return result

    # Record actual selected counts in serial or from the first xdist collection.
    def pytest_collection_finish(self, session):
        if self.worker is None and not self.distributed:
            self.collected = len(session.items)

    # Worker collections are identical; count each selected test only once.
    @pytest.hookimpl(optionalhook=True)
    def pytest_xdist_node_collection_finished(self, node, ids):
        self.collected = len(ids)

    # Use one process-local monotonic clock for session and active execution time.
    def pytest_sessionstart(self, session):
        self.started = perf_counter()

    # Count actual test protocols, including setup/teardown and reporter overhead.
    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item, nextitem):
        start = perf_counter()
        try:
            return (yield)
        finally:
            if self.target:
                self.active += perf_counter() - start
                self.executed += 1

    # Learn durations and failures from native phase reports, only after teardown.
    def pytest_runtest_logreport(self, report):
        if self.worker is not None or not self.cache_enabled:
            return
        if report.when not in ("setup", "call", "teardown") or isinstance(
            report, pytest.SubtestReport
        ):
            return
        key = canonical_nodeid(report.nodeid, self.loadgroup)
        row = self.pending.setdefault(key, {"seconds": 0.0, "failed": False})
        row["seconds"] += report.duration
        row["failed"] |= report.failed
        if report.when == "teardown":
            self.completed[key] = self.pending.pop(key)

    # Serialize only primitive process statistics through native xdist workeroutput.
    def statistics(self):
        elapsed = (
            max(0.0, perf_counter() - self.started) if self.started is not None else 0.0
        )
        return {
            "session_seconds": elapsed,
            "active_seconds": self.active,
            "utilization": min(1.0, self.active / elapsed) if elapsed else None,
            "tests": self.executed,
            "peak_rss_bytes": peak_rss_bytes(),
            "status": "completed",
        }

    # A crashed worker is represented explicitly rather than inventing memory data.
    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error):
        if not self.target:
            return
        self.workers[node.gateway.id] = getattr(node, "workeroutput", {}).get(
            STATS_KEY,
            {"status": "crashed" if error else "unavailable", "peak_rss_bytes": None},
        )

    # Preserve unexecuted history on fail-fast or filtered runs; learn only complete phases.
    def save_history(self, exitstatus):
        cache = getattr(self.config, "cache", None)
        if (
            cache is None
            or not self.cache_enabled
            or self.config.getoption("collectonly")
        ):
            return
        for key, row in self.completed.items():
            old = self.history.pop(key, None)
            self.history[key] = {
                "seconds": row["seconds"]
                if old is None
                else 0.5 * (old["seconds"] + row["seconds"]),
                "failed": row["failed"],
                "runs": 1 if old is None else min(1000000, old["runs"] + 1),
            }
        while len(self.history) > MAX_HISTORY:
            self.history.pop(next(iter(self.history)))
        last = self.previous
        if (
            int(exitstatus) in (0, 1)
            and self.collected
            and len(self.completed) == self.collected
        ):
            last = {
                "selection": selection(self.config),
                "seconds": sum(row["seconds"] for row in self.completed.values()),
                "count": self.collected,
            }
        cache.set(CACHE_KEY, {"history": self.history, "last": last})

    # Finalize metrics on each worker before xdist sends its workeroutput.
    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionfinish(self, session, exitstatus):
        if self.worker is not None:
            if self.target:
                self.config.workeroutput[STATS_KEY] = self.statistics()
            return
        self.save_history(exitstatus)
        if not self.target:
            return
        if not self.distributed:
            self.workers["serial"] = self.statistics()
        target = Path(self.config.invocation_params.dir) / self.target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "schema": 1,
                    "schedule": self.mode,
                    "requested_workers": self.config.getoption(
                        "numprocesses", default=0
                    ),
                    "controller_session_seconds": max(
                        0.0, perf_counter() - self.started
                    ),
                    "workers": self.workers,
                    "exit_code": int(exitstatus),
                    "utilization_basis": "test_protocol_seconds / worker_session_seconds",
                    "memory_basis": "process_peak_rss_or_windows_peak_working_set_bytes",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


# Register only when scheduling or telemetry is explicitly requested.
def configure_scheduling(config):
    mode = config.getoption("context_schedule")
    adaptive = config.getoption("context_adaptive_workers")
    target = config.getoption("context_worker_stats")
    if config.getoption("context_max_workers") < 1:
        raise pytest.UsageError("--context-max-workers must be positive")
    if config.getoption("context_affinity") and mode != "fixture":
        raise pytest.UsageError(
            "--context-affinity requires --context-schedule fixture"
        )
    if mode == "native" and not adaptive and not target:
        return
    dist = config.getoption("dist", default="no")
    workers = config.getoption("numprocesses", default=0)
    is_worker = hasattr(config, "workerinput")
    if mode == "fixture" and not is_worker and (not workers or dist != "loadgroup"):
        raise pytest.UsageError(
            "fixture scheduling requires xdist -n N --dist loadgroup"
        )
    if (
        not is_worker
        and workers
        and mode in ("duration", "failure")
        and dist not in ("load", "worksteal")
    ):
        raise pytest.UsageError(
            "duration/failure scheduling requires --dist load or worksteal"
        )
    # xdist can also be explicitly registered by its module name.
    if (
        adaptive
        and not config.pluginmanager.hasplugin("xdist")
        and not config.pluginmanager.hasplugin("xdist.plugin")
    ):
        raise pytest.UsageError("--context-adaptive-workers requires pytest-xdist")
    config.pluginmanager.register(Scheduling(config), "context-scheduling")
