"""Best-effort evidence redaction before any report or live rendering."""

import re
from copy import deepcopy

DEFAULT_FIELDS = ("password", "passwd", "token", "secret", "api_key", "credential")
MARKER = "[redacted]"
DEFAULT_PATTERNS = (
    r"(?i)\bBearer\s+[A-Za-z0-9._~+/\-]+=*",
    r"""(?i)\b(?:password|passwd|api[_-]?key|token|secret|credential)\s*[:=]\s*(?:"[^"\r\n]*"|'[^'\r\n]*'|[^\s,;}\]]+)""",
)


class Redactor:
    # Compile local, user-specified patterns once before the test session.
    def __init__(self, fields=None, patterns=()):
        self.fields = tuple(f.casefold() for f in (fields or DEFAULT_FIELDS))
        self.patterns = tuple(re.compile(p) for p in (*DEFAULT_PATTERNS, *patterns))

    # Keep structural keys and operand shapes usable by every renderer.
    def clean(self, value):
        if isinstance(value, str):
            for pattern in self.patterns:
                value = pattern.sub(MARKER, value)
            return value
        if isinstance(value, list):
            return [self.clean(item) for item in value]
        if isinstance(value, dict):
            return {key: self.clean(item) for key, item in value.items()}
        return value

    # Field rules target captured named values; schema keys are not renamed.
    def named_values(self, value):
        if isinstance(value, list):
            for item in value:
                self.named_values(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key in (
                    "locals",
                    "arguments_at_entry",
                    "arguments_at_failure",
                    "values",
                    "kwargs",
                ) and isinstance(item, dict):
                    for name, captured in item.items():
                        if any(field in name.casefold() for field in self.fields):
                            item[name] = (
                                {
                                    "type": captured.get("type", "redacted"),
                                    "repr": MARKER,
                                }
                                if isinstance(captured, dict)
                                else MARKER
                            )
                else:
                    self.named_values(item)

    # Keep node IDs, fingerprints and test outcome identity stable; redact evidence.
    def event(self, event):
        if event.get("event") != "failure":
            return event
        result = deepcopy(event)
        self.named_values(result["error"])
        result["error"] = self.clean(result["error"])
        if "subtest" in result:
            subtest = result["subtest"]
            for name in subtest["parameters"]:
                if any(field in name.casefold() for field in self.fields):
                    subtest["parameters"][name] = MARKER
            result["subtest"] = self.clean(subtest)
        if "streams" in result:
            result["streams"] = self.clean(result["streams"])
        return result
