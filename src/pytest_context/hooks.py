"""Capture the final pytest outcome and retain failure-first evidence."""

from collections import Counter, defaultdict
from time import monotonic_ns, time_ns

import pytest

from .collectors.agentic import attribution, dependencies, mock_evidence, revision
from .collectors.assertions import AssertionCapture
from .collectors.calls import CallCapture
from .collectors.exceptions import from_exception_info, report_error
from .collectors.fixtures import fixture_context, fixture_definition
from .collectors.inventory import batches
from .collectors.outcomes import category
from .collectors.outcomes import counts as outcome_counts
from .collectors.outcomes import update as update_outcome
from .collectors.parameters import parameters
from .collectors.streams import streams
from .collectors.subtests import Subtests, is_subtest
from .collectors.warnings import Warnings
from .models import Run
from .processors.budget import bound_event
from .processors.fields import project
from .processors.fingerprints import fingerprint, source_fingerprint
from .state import FIELDS, FIXTURE_FAILURES, REDACTOR
from .transport import decode, encode


class Reporter:
    # Keep session state isolated from other pytest invocations.
    def __init__(self, config, storage, history=None):
        self.config = config
        self.storage = storage
        self.history = history
        self.phases = {}
        self.run = Run()
        self.outcomes = {}
        self.categories = {}
        self.durations = defaultdict(float)
        self.collection_errors = 0
        self.deselected = 0
        self.inventory_written = False
        self.subtests = Subtests()
        self.warnings = Warnings(config)
        self.source_groups = defaultdict(int)
        self.collection_failures_seen = set()
        self.limit = config.getoption("context_max_chars")
        self.assertions = AssertionCapture(self.limit)
        self.calls = CallCapture(config)
        self.active_item = None
        self.revision = None
        self.metrics = config.getoption("context_metrics")
        self.flush_total = self.flush_max = self.flush_count = 0
        # Cache frequently-read options; getoption has measurable overhead.
        self._no_source = config.getoption("context_no_source")
        self._no_streams = config.getoption("context_no_streams")
        self._mocks = config.getoption("context_mocks")
        self._dependencies = config.getoption("context_dependencies")
        self._live = config.getoption("context_live")
        self._max_event_bytes = config.getoption("context_max_event_bytes")
        self._schedule = config.getoption("context_schedule", default="native")
        self._root = config.rootpath.resolve()

    # Record run metadata before collection starts.
    def pytest_sessionstart(self, session):
        if self.storage is None:
            return
        metadata = {}
        if self.config.getoption("context_revision"):
            self.revision = revision(self.config.rootpath)
            if self.revision:
                metadata["revision"] = self.revision
        self.storage.write(
            self.run.event(
                "run_start",
                **metadata,
                pytest=pytest.__version__,
                runner={
                    "name": "pytest",
                    "version": pytest.__version__,
                    "language": "python",
                },
                timestamp_ms=time_ns() // 1_000_000,
            )
        )

    # Capture real comparison operands without changing pytest's native explanation.
    @pytest.hookimpl(tryfirst=True)
    def pytest_assertrepr_compare(self, config, op, left, right):
        self.assertions.observe(op, left, right)

    # Scope observed fixture setup errors to the active pytest item.
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_protocol(self, item, nextitem):
        self.active_item = item
        item.stash[FIXTURE_FAILURES] = []
        try:
            return (yield)
        finally:
            self.active_item = None

    # Observe real fixture setup through the native hook; never call a fixture twice.
    @pytest.hookimpl(wrapper=True)
    def pytest_fixture_setup(self, fixturedef, request):
        try:
            return (yield)
        except BaseException:
            if self.active_item is not None:
                failures = self.active_item.stash[FIXTURE_FAILURES]
                if len(failures) < 8:
                    failures.append(
                        fixture_definition(fixturedef, self._root, self.limit)
                    )
            raise

    # Observe returned project calls without replacing pytest's test execution.
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_call(self, item):
        with self.calls.phase(item):
            return (yield)

    # Capture live exception details before frame objects disappear.
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        try:
            if report.failed and call.excinfo is not None:
                exc = call.excinfo.value
                report.context_error = from_exception_info(call.excinfo, self.config)
                fixture_info = fixture_context(
                    item, item.stash.get(FIXTURE_FAILURES, []), self.limit
                )
                if fixture_info["requested"] or fixture_info.get("setup_failures"):
                    report.context_error["fixtures"] = fixture_info
                param = parameters(item, self.config)
                if param is not None:
                    report.context_error["parameters"] = param
                assertion = self.assertions.consume(
                    exc,
                    report.context_error["message"],
                    include_source=not self._no_source,
                )
                if assertion is not None:
                    report.context_error["assertion"] = assertion
                if self._mocks and isinstance(exc, AssertionError):
                    mock = mock_evidence(exc, self.limit)
                    if mock:
                        report.context_error["mock"] = mock
                if report.when == "call":
                    report.context_error["call_capture"] = self.calls.status
                    report.context_error["related_calls"] = self.calls.evidence()
                if self._dependencies:
                    report.context_error["dependencies"] = dependencies(
                        report.context_error, self.config.rootpath
                    )
        finally:
            self.assertions.clear()
            if report.when == "call":
                self.calls.clear()
        return report

    # Wrap native serialization; preserve the native report type and other plugins' data.
    @pytest.hookimpl(wrapper=True)
    def pytest_report_to_serializable(self, report):
        return encode(report, (yield))

    # Native deserialization also reconstructs SubtestReport on the controller.
    @pytest.hookimpl(wrapper=True)
    def pytest_report_from_serializable(self, data):
        return decode((yield), data)

    # Track test outcomes by node ID, counting teardown failures only once.
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_logreport(self, report):
        if self.storage is None:
            return
        if is_subtest(report):
            context = self.subtests.observe(report, self.limit)
            if self.history is not None:
                self.phases[(report.nodeid, report.when, context["id"])] = (
                    report.outcome
                )
            if report.failed:
                self.outcomes[report.nodeid] = "failed"
                self.failure(report, report.when, subtest=context)
            return
        self.durations[report.nodeid] += report.duration
        native_category = category(report, self.config)
        if report.outcome not in ("passed", "failed", "skipped"):
            return
        aggregate = self.subtests.aggregate(report)
        if self.history is not None:
            self.phases[(report.nodeid, report.when)] = (
                "passed" if aggregate else report.outcome
            )
        update_outcome(
            self.categories, report.nodeid, "failed" if aggregate else native_category
        )
        if aggregate:
            self.outcomes[report.nodeid] = "failed"
            return
        current = self.outcomes.get(report.nodeid)
        if report.failed:
            self.outcomes[report.nodeid] = "failed"
            self.failure(report, report.when, native_category=native_category)
        elif current != "failed" and (report.skipped or report.when == "call"):
            self.outcomes[report.nodeid] = "skipped" if report.skipped else "passed"

    # Pytest and xdist forward filtered warning records through this historic hook.
    def pytest_warning_recorded(self, warning_message, when, nodeid, location):
        if self.storage is not None:
            self.warnings.record(warning_message, when, nodeid)

    # Count actual deselections from pytest's native selection plugins.
    def pytest_deselected(self, items):
        self.deselected += len(items)

    # Emit selected inventory only on explicit request and only once per run.
    def write_inventory(self, nodeids, deselected=None):
        if (
            self.storage is None
            or self.inventory_written
            or not self.config.getoption("context_inventory")
        ):
            return
        self.inventory_written = True
        for batch in batches(nodeids, deselected):
            self.storage.write(self.run.event("inventory", **batch))

    # In serial runs pytest's completed collection is authoritative.
    def pytest_collection_finish(self, session):
        if self.config.getoption("numprocesses", default=None) not in (None, 0, "0"):
            return
        if self.storage is not None and self.config.getoption("context_inventory"):
            self.write_inventory(
                [item.nodeid for item in session.items], self.deselected
            )

    # xdist reports the ordered collection from each worker; publish once.
    @pytest.hookimpl(optionalhook=True)
    def pytest_xdist_node_collection_finished(self, node, ids):
        self.write_inventory(ids)

    # Attach native collection crash locations before distributed serialization.
    @pytest.hookimpl(wrapper=True)
    def pytest_make_collect_report(self, collector):
        report = yield
        if report.failed:
            report.context_error = report_error(report, self.limit)
        return report

    # Report broken imports and other collection failures independently.
    def pytest_collectreport(self, report):
        if self.storage is None:
            return
        if self.history is not None:
            self.phases[(report.nodeid, "collection")] = report.outcome
        if report.failed:
            key = (report.nodeid, str(report.longrepr))
            if key in self.collection_failures_seen:
                return
            self.collection_failures_seen.add(key)
            self.collection_errors += 1
            self.failure(report, "collection")

    # Emit every failed phase immediately; grouping never drops occurrences.
    def failure(self, report, phase, subtest=None, native_category=None):
        started = monotonic_ns() if self.metrics else 0
        error = getattr(report, "context_error", None) or report_error(
            report, self.limit
        )
        nodeid = report.nodeid
        if self._schedule == "fixture" and phase != "collection":
            from .scheduling import canonical_nodeid

            nodeid = canonical_nodeid(nodeid, loadgroup=True)
        origin = attribution(error, nodeid)
        if origin:
            error["attribution"] = origin
        group = fingerprint(nodeid, phase, error)
        self.run.failures += 1
        self.run.groups[group] = self.run.groups.get(group, 0) + 1
        payload = {
            "nodeid": nodeid,
            "phase": phase,
            "fingerprint": group,
            "first_failure": self.run.failures == 1,
            "error": error,
            "rerun": {
                "argv": ["uv", "run", "pytest", "--context"]
                + (["--", nodeid] if nodeid else [])
            },
        }
        if self.revision:
            payload["revision"] = self.revision
        if self.metrics:
            payload["latency"] = {"controller_processing_ns": 0}
        if native_category is not None:
            payload["outcome"] = native_category
        if subtest is not None:
            payload["subtest"] = subtest
        worker = getattr(report, "worker_id", None)
        if worker is not None:
            payload["worker_id"] = worker
        source_group = source_fingerprint(phase, error)
        if source_group:
            payload["source_fingerprint"] = source_group
            self.source_groups[source_group] += 1
        if not self._no_streams:
            payload["streams"] = streams(report, self.limit)
        event = self.run.event("failure", **payload)
        event = project(event, *self.config.stash[FIELDS])
        if self.config.stash[REDACTOR] is not None:
            event = self.config.stash[REDACTOR].event(event)
        if "latency" in event:
            event["latency"]["controller_processing_ns"] = monotonic_ns() - started
        event = bound_event(event, self._max_event_bytes)
        if self.metrics:
            before_write = monotonic_ns()
            self.storage.write(event)
            elapsed = monotonic_ns() - before_write
            self.flush_count += 1
            self.flush_total += elapsed
            self.flush_max = max(self.flush_max, elapsed)
        else:
            self.storage.write(event)
        if self.history is not None:
            self.history.observe(event)
        if self._live:
            from .renderers.text import failure_text

            terminal = self.config.pluginmanager.getplugin("terminalreporter")
            if terminal:
                terminal.write_line(failure_text(event))

    # Preserve pytest's exit status and distinguish failed tests from failed phases.
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_sessionfinish(self, session, exitstatus):
        result = yield
        if self.storage is None:
            return
        counts = Counter(self.outcomes.values())
        extra = (
            {"delta": self.history.finish(self.phases, int(exitstatus))}
            if self.history is not None
            else {}
        )
        extra.update(self.warnings.summary(self.config.stash[REDACTOR]))
        extra["outcomes"] = outcome_counts(self.categories)
        if self.metrics:
            extra["latency"] = {
                "failure_writes": self.flush_count,
                "write_total_ns": self.flush_total,
                "write_max_ns": self.flush_max,
            }
        if any(self.subtests.counts.values()):
            extra["subtests"] = dict(self.subtests.counts)
        self.storage.write(
            self.run.event(
                "run_end",
                timestamp_ms=time_ns() // 1_000_000,
                exit_code=int(exitstatus),
                collected=session.testscollected,
                passed=counts["passed"],
                failed=counts["failed"],
                skipped=counts["skipped"],
                collection_errors=self.collection_errors,
                failure_events=self.run.failures,
                groups=self.run.groups,
                source_groups=dict(self.source_groups),
                **extra,
            )
        )

        self.storage.finish(self.outcomes, self.durations)
        return result
