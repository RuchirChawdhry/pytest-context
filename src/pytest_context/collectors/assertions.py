"""Capture real operands during pytest assertion rewriting, without reevaluation."""
import ast
import dis
import linecache
import math
import sys
from itertools import islice
from ..processors.budget import clip

SCALARS = (str, int, float, bool, type(None))
MAX_ITEMS = 16
MAX_DEPTH = 3


# Render only exact builtin values; do not invoke application-defined repr.
def preview(value, limit, depth=0):
    kind = type(value)
    if kind in SCALARS or kind is bytes:
        try:
            return clip(repr(value[:limit] if kind in (str, bytes) and len(value) > limit else value), limit) if kind not in (str, bytes) or len(value) <= limit else clip(repr(value[:limit]), limit - 16) + " [truncated]"
        except (ValueError, OverflowError):
            return "<unrepresentable>"
    if depth >= MAX_DEPTH:
        return f"<{kind.__name__}: depth limit>"
    if kind is dict:
        parts = [f"{preview(k, limit, depth + 1)}: {preview(v, limit, depth + 1)}"
                 for k, v in islice(value.items(), MAX_ITEMS)]
        if len(value) > MAX_ITEMS:
            parts.append("...")
        return clip("{" + ", ".join(parts) + "}", limit)
    if kind in (list, tuple, set, frozenset):
        parts = [preview(v, limit, depth + 1) for v in islice(value, MAX_ITEMS)]
        if kind in (set, frozenset):
            parts.sort()
        if len(value) > MAX_ITEMS:
            parts.append("...")
        left, right = {list: ("[", "]"), tuple: ("(", ")"), set: ("{", "}"),
                       frozenset: ("frozenset({", "})")}[kind]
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
    if kind is bool or (kind is int and -(2**63) <= value < 2**63):
        result["value"] = value
    elif kind is float and math.isfinite(value):
        result["value"] = value
    elif kind is str and len(value) <= limit:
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
        if not all(type(key) in SCALARS for key in left) or not all(type(key) in SCALARS for key in right):
            return []
        for key in left:
            if key not in right:
                changes.append({"kind": "left_only", "key": operand(key, limit),
                                "left": operand(left[key], limit)})
            elif scalar_difference(left[key], right[key]):
                changes.append({"kind": "changed", "key": operand(key, limit),
                                "left": operand(left[key], limit), "right": operand(right[key], limit)})
        for key in right:
            if key not in left:
                changes.append({"kind": "right_only", "key": operand(key, limit),
                                "right": operand(right[key], limit)})
    elif type(left) in (list, tuple) and type(right) is type(left):
        for index, (a, b) in enumerate(islice(zip(left, right), MAX_ITEMS)):
            if scalar_difference(a, b):
                changes.append({"kind": "changed", "index": index,
                                "left": operand(a, limit), "right": operand(b, limit)})
        if len(left) != len(right):
            changes.append({"kind": "length", "left_length": len(left), "right_length": len(right)})
    return changes[:MAX_ITEMS]


# Associate a comparison with the rewritten assertion's actual calling frame.
def assertion_site():
    frame = sys._getframe(1)
    while frame:
        if (frame.f_globals.get("__name__") == "_pytest.assertion.rewrite"
                and frame.f_code.co_name == "_call_reprcompare"):
            caller = frame.f_back
            if caller is not None:
                return caller, caller.f_lineno, caller.f_lasti
            return None
        frame = frame.f_back
    return None


# Match the actual assertion, not a caught comparison earlier in the same frame.
def same_assertion(frame, observed_line, failure_line, observed_offset, failure_offset):
    if observed_offset >= failure_offset:
        return False
    # Pytest's generated instructions may have different line mappings across versions.
    # A prior raise between the comparison hook and the terminal raise is not evidence
    # for this exception, even if both statements occupy the same source line.
    if any(ins.opname in ("RAISE_VARARGS", "RERAISE")
           for ins in dis.get_instructions(frame.f_code)
           if observed_offset < ins.offset < failure_offset):
        return False
    if observed_line == failure_line:
        return True
    try:
        tree = ast.parse("".join(linecache.getlines(frame.f_code.co_filename)))
    except (OSError, SyntaxError, ValueError):
        return False
    return any(isinstance(node, ast.Assert)
               and node.lineno <= failure_line <= (node.end_lineno or node.lineno)
               for node in ast.walk(tree))


# Snapshot real operands immediately, before mutable application objects change.
def comparison(op, left, right, explanations, limit):
    result = {"operator": op, "left": operand(left, limit), "right": operand(right, limit)}
    for explanation in explanations or ():
        if explanation and isinstance(explanation, (list, tuple)) and all(isinstance(line, str) for line in explanation):
            result["pytest_explanation"] = clip("\n".join(explanation), limit)
            break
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
    def observe(self, op, left, right, explanations):
        site = assertion_site()
        if site is not None:
            frame, line, offset = site
            self.pending.append((frame, line, offset, comparison(op, left, right, explanations, self.limit)))
            self.pending = self.pending[-8:]

    # Attach only comparisons belonging to the terminal assertion traceback frame.
    def consume(self, exc, message):
        try:
            if not isinstance(exc, AssertionError):
                return None
            tb = exc.__traceback__
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next
            matches = [record for frame, line, offset, record in self.pending
                       if tb is not None and frame is tb.tb_frame
                       and same_assertion(frame, line, tb.tb_lineno, offset, tb.tb_lasti)]
            result = {"kind": "comparison" if matches else "assertion",
                      "explanation": message}
            if matches:
                result["comparisons"] = matches
            return result
        finally:
            self.pending.clear()

    # Never leak caught assertions into subsequent test phases.
    def clear(self):
        self.pending.clear()
