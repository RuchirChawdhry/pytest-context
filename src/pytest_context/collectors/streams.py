"""Preserve captured output with its pytest phase."""

from ..processors.budget import clip


# Avoid mixing setup, call and teardown streams into a single opaque string.
def streams(report, limit):
    return [
        {"section": name, "text": clip(text, limit)}
        for name, text in report.sections
        if text
    ][:12]
