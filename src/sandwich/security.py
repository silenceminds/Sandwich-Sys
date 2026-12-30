"""Security utilities for Sandwich: secret redaction and input sanitization."""

from __future__ import annotations

import re
from typing import Any

from sandwich.models import Trace

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(ghp_[A-Za-z0-9]{20,})\b"), "[REDACTED_GITHUB_TOKEN]"),
    (
        re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"]?([^\s'\",}]+)['\"]?"),
        r"\1=[REDACTED]",
    ),
]


def redact_text(text: str) -> str:
    """Redact common API keys, tokens, and passwords from text."""
    result = text
    for pattern, replacement in _SECRET_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_obj(obj: Any) -> Any:
    """Recursively redact secrets in dicts, lists, and strings."""
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [redact_obj(item) for item in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    return obj


def sanitize_trace(trace: Trace) -> Trace:
    """Redact secrets across all steps, attributions, inputs, and outputs in a Trace."""
    trace.goal = redact_text(trace.goal)
    trace.metadata = redact_obj(trace.metadata)
    for step in trace.steps:
        step.chosen_action = redact_text(step.chosen_action)
        step.rationale = redact_text(step.rationale)
        step.inputs = redact_obj(step.inputs)
        step.outputs = redact_obj(step.outputs)
        step.metadata = redact_obj(step.metadata)
        for attr in step.attributions:
            attr.content = redact_text(attr.content)
        for alt in step.alternatives:
            alt.action = redact_text(alt.action)
            alt.reason_rejected = redact_text(alt.reason_rejected)
    return trace
