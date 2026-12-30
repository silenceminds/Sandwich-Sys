"""SDK instrumentation for recording AI decision steps."""

from __future__ import annotations

from contextlib import contextmanager
from functools import wraps
import time
from typing import Any, Callable, Iterator

from sandwich.models import Alternative, ContextAttribution, StepKind, StepRecord, Trace


class SandwichTracer:
    """Records AI decision steps, rationales, context attributions, and alternatives."""

    def __init__(self, name: str = "ai_trace", goal: str = "", metadata: dict[str, Any] | None = None):
        self.trace = Trace(name=name, goal=goal, metadata=metadata or {})
        self._active_stack: list[str] = []

    @contextmanager
    def step(
        self,
        name: str,
        kind: StepKind = StepKind.CUSTOM,
        chosen_action: str = "",
        rationale: str = "",
        confidence: float | None = None,
        score: float | None = None,
        parent_ids: list[str] | None = None,
        inputs: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Iterator[StepRecord]:
        """Context manager to record a single decision step with automatic timing and parent linking."""
        resolved_parents = list(parent_ids) if parent_ids is not None else (
            [self._active_stack[-1]] if self._active_stack else (
                [self.trace.steps[-1].step_id] if self.trace.steps else []
            )
        )
        record = StepRecord(
            kind=kind,
            name=name,
            chosen_action=chosen_action or name,
            rationale=rationale,
            confidence=confidence,
            score=score,
            parent_ids=resolved_parents,
            inputs=inputs or {},
            metadata=metadata or {},
        )
        self.trace.add_step(record)
        self._active_stack.append(record.step_id)
        start = time.perf_counter()
        try:
            yield record
        finally:
            record.duration_ms = round((time.perf_counter() - start) * 1000.0, 3)
            if self._active_stack and self._active_stack[-1] == record.step_id:
                self._active_stack.pop()

    def log_step(
        self,
        name: str,
        kind: StepKind = StepKind.CUSTOM,
        chosen_action: str = "",
        rationale: str = "",
        confidence: float | None = None,
        score: float | None = None,
        parent_ids: list[str] | None = None,
        attributions: list[ContextAttribution] | None = None,
        alternatives: list[Alternative] | None = None,
        inputs: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        duration_ms: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> StepRecord:
        """Directly log a completed decision step."""
        resolved_parents = list(parent_ids) if parent_ids is not None else (
            [self.trace.steps[-1].step_id] if self.trace.steps else []
        )
        record = StepRecord(
            kind=kind,
            name=name,
            chosen_action=chosen_action or name,
            rationale=rationale,
            confidence=confidence,
            score=score,
            parent_ids=resolved_parents,
            attributions=attributions or [],
            alternatives=alternatives or [],
            inputs=inputs or {},
            outputs=outputs or {},
            duration_ms=duration_ms,
            metadata=metadata or {},
        )
        return self.trace.add_step(record)

    def trace_step(
        self,
        name: str | None = None,
        kind: StepKind = StepKind.CUSTOM,
        rationale: str = "",
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator to instrument a Python function as a Sandwich decision step."""
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            step_name = name or fn.__name__

            @wraps(fn)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                with self.step(
                    name=step_name,
                    kind=kind,
                    rationale=rationale,
                    inputs={"args": repr(args), "kwargs": repr(kwargs)},
                ) as rec:
                    result = fn(*args, **kwargs)
                    rec.outputs = {"result": repr(result)}
                    return result

            return wrapper

        return decorator
