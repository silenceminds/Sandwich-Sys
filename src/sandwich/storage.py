"""JSON persistence and serialization for Sandwich traces."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sandwich.models import Alternative, ContextAttribution, StepKind, StepRecord, TokenUsage, Trace


def _step_from_dict(data: dict[str, Any]) -> StepRecord:
    raw_tu = data.get("token_usage")
    token_usage = None
    if isinstance(raw_tu, dict):
        token_usage = TokenUsage(
            input_tokens=int(raw_tu.get("input_tokens", 0)),
            output_tokens=int(raw_tu.get("output_tokens", 0)),
            thinking_tokens=int(raw_tu.get("thinking_tokens", 0)),
            wasted_tokens=int(raw_tu.get("wasted_tokens", 0)),
            thinking_mode=str(raw_tu.get("thinking_mode", "direct")),
        )
    return StepRecord(
        step_id=data["step_id"],
        index=data.get("index", 0),
        kind=StepKind(data.get("kind", "custom")),
        name=data.get("name", ""),
        chosen_action=data.get("chosen_action", ""),
        rationale=data.get("rationale", ""),
        confidence=data.get("confidence"),
        score=data.get("score"),
        parent_ids=data.get("parent_ids", []),
        attributions=[
            ContextAttribution(**a) for a in data.get("attributions", [])
        ],
        alternatives=[
            Alternative(**alt) for alt in data.get("alternatives", [])
        ],
        inputs=data.get("inputs", {}),
        outputs=data.get("outputs", {}),
        assumptions=data.get("assumptions", []),
        invariants=data.get("invariants", []),
        verified=data.get("verified"),
        token_usage=token_usage,
        duration_ms=data.get("duration_ms"),
        timestamp=data.get("timestamp", ""),
        metadata=data.get("metadata", {}),
    )


MAX_TRACE_BYTES = 50 * 1024 * 1024  # 50 MB DoS cap
MAX_STEPS = 100_000


def _validate_path(path: str | Path) -> Path:
    s = str(path)
    if "\x00" in s:
        raise ValueError("Invalid path: null byte detected")
    return Path(s).resolve()


def trace_to_json(trace: Trace, indent: int = 2) -> str:
    """Serialize a Trace to a JSON string."""
    return json.dumps(trace.to_dict(), indent=indent)


def trace_from_json(raw: str) -> Trace:
    """Deserialize a Trace from a JSON string with size and structure validation."""
    if len(raw.encode("utf-8")) > MAX_TRACE_BYTES:
        raise ValueError(f"Trace JSON exceeds maximum allowed size ({MAX_TRACE_BYTES} bytes)")
    data = json.loads(raw)
    if not isinstance(data, dict) or "trace_id" not in data:
        raise ValueError("Invalid trace JSON: expected object with 'trace_id'")
    raw_steps = data.get("steps", [])
    if not isinstance(raw_steps, list) or len(raw_steps) > MAX_STEPS:
        raise ValueError(f"Invalid or oversized steps list (max {MAX_STEPS})")
    return Trace(
        trace_id=str(data["trace_id"]),
        name=str(data.get("name", "unnamed_trace")),
        goal=str(data.get("goal", "")),
        steps=[_step_from_dict(s) for s in raw_steps],
        metadata=data.get("metadata", {}),
    )


def save_trace(trace: Trace, path: str | Path) -> Path:
    """Save a Trace to a JSON file."""
    out = _validate_path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(trace_to_json(trace), encoding="utf-8")
    return out


def load_trace(path: str | Path) -> Trace:
    """Load a Trace from a JSON file with size guard."""
    target = _validate_path(path)
    if target.stat().st_size > MAX_TRACE_BYTES:
        raise ValueError(f"Trace file exceeds maximum allowed size ({MAX_TRACE_BYTES} bytes)")
    return trace_from_json(target.read_text(encoding="utf-8"))
