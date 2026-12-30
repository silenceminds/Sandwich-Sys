"""Token usage and thinking-process waste monitoring for Sandwich."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sandwich.models import Trace


@dataclass
class WasteHotspot:
    step_id: str
    step_index: int
    step_name: str
    thinking_mode: str
    wasted_tokens: int
    reason: str


class TokenMonitor:
    """Monitors token consumption, thinking-mode breakdown, and where tokens were wasted."""

    def __init__(self, trace: Trace):
        self.trace = trace

    def analyze(self) -> dict[str, Any]:
        total_input = 0
        total_output = 0
        total_thinking = 0
        total_wasted = 0
        by_mode: dict[str, dict[str, int]] = {}
        hotspots: list[WasteHotspot] = []

        for s in self.trace.steps:
            tu = s.token_usage
            if tu is None:
                continue

            total_input += tu.input_tokens
            total_output += tu.output_tokens
            total_thinking += tu.thinking_tokens

            mode = tu.thinking_mode or "direct"
            bucket = by_mode.setdefault(
                mode,
                {"steps": 0, "input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "total_tokens": 0},
            )
            bucket["steps"] += 1
            bucket["input_tokens"] += tu.input_tokens
            bucket["output_tokens"] += tu.output_tokens
            bucket["thinking_tokens"] += tu.thinking_tokens
            bucket["total_tokens"] += tu.total_tokens

            # Compute wasted tokens and reasons
            step_wasted = tu.wasted_tokens
            reasons: list[str] = []

            if s.verified is False:
                step_wasted = max(step_wasted, tu.output_tokens + tu.thinking_tokens)
                reasons.append("Step failed verification (dead-end work)")
            elif mode in ("backtracking", "tool_retry"):
                step_wasted = max(step_wasted, tu.output_tokens + tu.thinking_tokens)
                reasons.append(f"Redundant '{mode}' step")

            if tu.output_tokens > 0 and tu.thinking_tokens > 3 * tu.output_tokens:
                excess = tu.thinking_tokens - (3 * tu.output_tokens)
                step_wasted = max(step_wasted, excess)
                reasons.append(
                    f"Excessive thinking overhead ({tu.thinking_tokens} thinking vs {tu.output_tokens} output)"
                )

            if step_wasted > 0:
                total_wasted += step_wasted
                hotspots.append(
                    WasteHotspot(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        thinking_mode=mode,
                        wasted_tokens=step_wasted,
                        reason="; ".join(reasons) if reasons else "Explicitly marked as wasted tokens",
                    )
                )

        total_tokens = total_input + total_output + total_thinking
        waste_ratio = round(total_wasted / total_tokens, 4) if total_tokens > 0 else 0.0

        return {
            "trace_id": self.trace.trace_id,
            "total_tokens": total_tokens,
            "input_tokens": total_input,
            "output_tokens": total_output,
            "thinking_tokens": total_thinking,
            "wasted_tokens": total_wasted,
            "waste_ratio": waste_ratio,
            "by_thinking_mode": by_mode,
            "waste_hotspots": [
                {
                    "step_id": h.step_id,
                    "step_index": h.step_index,
                    "step_name": h.step_name,
                    "thinking_mode": h.thinking_mode,
                    "wasted_tokens": h.wasted_tokens,
                    "reason": h.reason,
                }
                for h in hotspots
            ],
        }
