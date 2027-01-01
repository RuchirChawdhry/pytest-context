"""Capture real operands during pytest assertion rewriting, without reevaluation."""

import ast
import dis
import linecache
import math
import sys
from functools import lru_cache
from itertools import islice

import pytest

from ..processors.budget import clip

SCALARS = (str, int, float, bool, type(None))
MAX_ITEMS = 16
MAX_DEPTH = 3


# Cache raise instruction offsets per code object; disassembly is expensive.
@lru_cache(maxsize=4096)
def _raise_offsets(code):
    return frozenset(
        i.offset
        for i in dis.get_instructions(code)
        if i.opname in ("RAISE_VARARGS", "RERAISE")
    )


# Cache parsed ASTs per source file; parsing is expensive and files rarely change.
@lru_cache(maxsize=256)
def _parsed_source(filename):
    try:
        return ast.parse("".join(linecache.getlines(filename)))
    except (OSError, SyntaxError, ValueError):
        return None


# Cache raw source text alongside the parsed AST.
@lru_cache(maxsize=256)
def _source_text(filename):
    try:
        return "".join(linecache.getlines(filename))
    except (OSError, ValueError):
        return ""


# Render only exact builtin values; do not invoke application-defined repr.
def preview(value, limit, depth=0):
    kind = type(value)
    if kind in SCALARS or kind is bytes:
        try:
            return (
                clip(
                    repr(
                        value[:limit]
                        if kind in (str, bytes) and len(value) > limit
                        else value
                    ),
                    limit,
                )
                if kind not in (str, bytes) or len(value) <= limit
                else clip(repr(value[:limit]), limit - 16) + " [truncated]"
            )
        except (ValueError, OverflowError):
            return "<unrepresentable>"
    if depth >= MAX_DEPTH:
        return f"<{kind.__name__}: depth limit>"
    if kind is dict:
        parts = [
            f"{preview(k, limit, depth + 1)}: {preview(v, limit, depth + 1)}"
            for k, v in islice(value.items(), MAX_ITEMS)
        ]
        if len(value) > MAX_ITEMS:
            parts.append("...")
        return clip("{" + ", ".join(parts) + "}", limit)
    if kind in (list, tuple, set, frozenset):
        parts = [preview(v, limit, depth + 1) for v in islice(value, MAX_ITEMS)]
        if kind in (set, frozenset):
            parts.sort()
        if len(value) > MAX_ITEMS:
            parts.append("...")
        left, right = {
            list: ("[", "]"),
            tuple: ("(", ")"),
            set: ("{", "}"),
            frozenset: ("frozenset({", "})"),
        }[kind]
        if kind is tuple and len(value) == 1:
            parts[0] += ","
        if kind is set and not value:
            return "set()"
        return clip(left + ", ".join(parts) + right, limit)
    return f"<{kind.__name__}: opaque>"


# Keep values native where representable in every supported machine format.
def operand(value, limit):
    kind = type(value)
    result = {"type": kind.__name__, "repr": preview(value, limit)}
    if (
        kind is bool
        or (kind is int and -(2**63) <= value < 2**63)
        or kind is float
        and math.isfinite(value)
        or kind is str
        and len(value) <= limit
    ):
        result["value"] = value
    return result


# Compare only exact scalar operands, avoiding overloaded equality methods.
def scalar_difference(left, right):
    return type(left) in SCALARS and type(right) in SCALARS and left != right


# Report bounded key/index-level differences for common equality assertions.
def differences(op, left, right, limit):
    if op != "==":
        return []
    changes = []
    if type(left) is dict and type(right) is dict:
        if len(left) > MAX_ITEMS or len(right) > MAX_ITEMS:
            return []
        if not all(type(key) in SCALARS for key in left) or not all(
            type(key) in SCALARS for key in right
        ):
            return []
        for key in left:
            if key not in right:
                changes.append(
                    {
                        "kind": "left_only",
                        "key": operand(key, limit),
                        "left": operand(left[key], limit),
                    }
                )
            elif scalar_difference(left[key], right[key]):
                changes.append(
                    {
                        "kind": "changed",
                        "key": operand(key, limit),
                        "left": operand(left[key], limit),
                        "right": operand(right[key], limit),
                    }
                )
        for key in right:
            if key not in left:
                changes.append(
                    {
                        "kind": "right_only",
                        "key": operand(key, limit),
                        "right": operand(right[key], limit),
                    }
                )
    elif type(left) in (list, tuple) and type(right) is type(left):
        for index, (a, b) in enumerate(islice(zip(left, right), MAX_ITEMS)):
            if scalar_difference(a, b):
                changes.append(
                    {
                        "kind": "changed",
                        "index": index,
                        "left": operand(a, limit),
                        "right": operand(b, limit),
                    }
                )
        if len(left) != len(right):
            changes.append(
                {"kind": "length", "left_length": len(left), "right_length": len(right)}
            )
    return changes[:MAX_ITEMS]


# Cache whether a code object belongs to pytest's assertion-rewritten frames.
@lru_cache(maxsize=4096)
def _is_assertion_frame(code):
    return any(name.startswith("@py_assert") for name in code.co_varnames)


# Capture the native hook's call stack, including rewritten user frames.
def assertion_sites():
    frame = sys._getframe(1)
    candidates = []
    while frame is not None:
        code = frame.f_code
        if code.co_name == "_call_reprcompare":
            caller = frame.f_back
            if caller is not None:
                candidates.append((caller, caller.f_lineno, caller.f_lasti))
        if ("@pytest_ar" in frame.f_globals or _is_assertion_frame(code)) and not any(
            site[0] is frame for site in candidates
        ):
            candidates.append((frame, frame.f_lineno, frame.f_lasti))
        frame = frame.f_back
    return candidates


# Use source spans as corroboration, not an assumption about pytest bytecode lines.
def assert_span(frame, line):
    tree = _parsed_source(frame.f_code.co_filename)
    if tree is None:
        return None
    return next(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Assert)
            and node.lineno <= line <= (node.end_lineno or node.lineno)
        ),
        None,
    )


# A prior raise in the same frame belongs to a caught assertion, not this failure.
def same_assertion(frame, observed_line, observed_offset, tb):
    if tb.tb_lasti <= observed_offset:
        return False
    if any(
        observed_offset < offset < tb.tb_lasti
        for offset in _raise_offsets(frame.f_code)
    ):
        return False
    span = assert_span(frame, tb.tb_lineno)
    if span is not None:
        # Rewritten helper calls can carry synthetic line numbers.
        return True
    # Some rewritten instructions do not have usable source positions.
    return observed_line == tb.tb_lineno and observed_line > 0


# Recognize pytest's native Approx family without invoking comparison again.
def approx_evidence(left, right, limit):
    if isinstance(right, pytest.Approx):
        approx, actual, side = right, left, "right"
    elif isinstance(left, pytest.Approx):
        approx, actual, side = left, right, "left"
    else:
        return None
    expected = approx.expected
    result = {
        "side": side,
        "expected": operand(expected, limit),
        "actual": operand(actual, limit),
        "nan_ok": bool(approx.nan_ok),
    }
    for name in ("rel", "abs"):
        value = getattr(approx, name, None)
        if value is not None:
            result[name] = operand(value, limit)
    if type(actual) in (int, float) and type(expected) in (int, float):
        try:
            difference = abs(actual - expected)
            if math.isfinite(difference):
                result["absolute_difference"] = (
                    difference
                    if type(difference) is float or difference < 2**63
                    else float(difference)
                )
            if expected != 0:
                relative = difference / abs(expected)
                if math.isfinite(relative):
                    result["relative_difference"] = relative
        except (OverflowError, ValueError):
            pass
    return result


# Snapshot real operands immediately, before mutable application objects change.
def comparison(op, left, right, explanations, limit):
    result = {
        "operator": op,
        "left": operand(left, limit),
        "right": operand(right, limit),
    }
    for explanation in explanations or ():
        if (
            explanation
            and isinstance(explanation, (list, tuple))
            and all(isinstance(line, str) for line in explanation)
        ):
            result["pytest_explanation"] = clip("\n".join(explanation), limit)
            break
    approx = approx_evidence(left, right, limit)
    if approx is not None:
        result["approx"] = approx
    changes = differences(op, left, right, limit)
    if changes:
        result["differences"] = changes
    return result


class AssertionCapture:
    # Keep only bounded transient evidence, scoped to the current pytest phase.
    def __init__(self, limit):
        self.limit = limit
        self.pending = []

    # Observe the hook without replacing pytest's or other plugins' explanation.
    def observe(self, op, left, right):
        sites = assertion_sites()
        if sites:
            self.pending.append((sites, comparison(op, left, right, (), self.limit)))
            self.pending = self.pending[-8:]

    # Attach only comparisons belonging to the terminal assertion traceback frame.
    def consume(self, exc, message, include_source=True):
        try:
            if not isinstance(exc, AssertionError):
                return None
            tb = exc.__traceback__
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next
            matches = [
                record
                for sites, record in self.pending
                if tb is not None
                and any(
                    frame is tb.tb_frame and same_assertion(frame, line, offset, tb)
                    for frame, line, offset in sites
                )
            ]
            result = {
                "kind": "comparison" if matches else "assertion",
                "explanation": message,
            }
            if tb is not None and include_source:
                span = assert_span(tb.tb_frame, tb.tb_lineno)
                if span is not None:
                    source = _source_text(tb.tb_frame.f_code.co_filename)
                    expression = ast.get_source_segment(source, span.test)
                    if expression:
                        result["expression"] = clip(expression, self.limit)
            if matches:
                result["comparisons"] = matches
            return result
        finally:
            self.pending.clear()

    # Never leak caught assertions into subsequent test phases.
    def clear(self):
        self.pending.clear()
