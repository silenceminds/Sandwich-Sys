"""Core data models for Sandwich AI step-decision explainability."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import uuid


class StepKind(str, Enum):
    LLM_REASONING = "llm_reasoning"
    TOOL_CALL = "tool_call"
    AGENT_ACTION = "agent_action"
    SEARCH_NODE = "search_node"
    RL_POLICY = "rl_policy"
    MATH_PROOF_STEP = "math_proof_step"
    ARCHITECTURE_DECISION = "architecture_decision"
    CUSTOM = "custom"


@dataclass
class Alternative:
    """A candidate action or reasoning path that was considered but not chosen."""

    action: str
    score: float | None = None
    reason_rejected: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "score": self.score,
            "reason_rejected": self.reason_rejected,
            "metadata": self.metadata,
        }


@dataclass
class ContextAttribution:
    """A piece of context (prompt, observation, memory, state) that influenced a step."""

    source: str
    content: str
    weight: float = 1.0  # 0.0 to 1.0 importance/attribution weight
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "content": self.content,
            "weight": self.weight,
            "metadata": self.metadata,
        }


@dataclass
class TokenUsage:
    """Tracks token consumption and thinking-process style for a single step."""

    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    wasted_tokens: int = 0
    thinking_mode: str = "direct"  # e.g. direct, chain_of_thought, tree_search, backtracking, tool_retry

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.thinking_tokens

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "thinking_tokens": self.thinking_tokens,
            "total_tokens": self.total_tokens,
            "wasted_tokens": self.wasted_tokens,
            "thinking_mode": self.thinking_mode,
        }


@dataclass
class StepRecord:
    """A single decision step taken by an AI system."""

    step_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    index: int = 0
    kind: StepKind = StepKind.CUSTOM
    name: str = ""
    chosen_action: str = ""
    rationale: str = ""
    confidence: float | None = None
    score: float | None = None
    parent_ids: list[str] = field(default_factory=list)
    attributions: list[ContextAttribution] = field(default_factory=list)
    alternatives: list[Alternative] = field(default_factory=list)
    inputs: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, Any] = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)
    invariants: list[str] = field(default_factory=list)
    verified: bool | None = None
    token_usage: TokenUsage | None = None
    duration_ms: float | None = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "index": self.index,
            "kind": self.kind.value if isinstance(self.kind, StepKind) else str(self.kind),
            "name": self.name,
            "chosen_action": self.chosen_action,
            "rationale": self.rationale,
            "confidence": self.confidence,
            "score": self.score,
            "parent_ids": self.parent_ids,
            "attributions": [a.to_dict() for a in self.attributions],
            "alternatives": [alt.to_dict() for alt in self.alternatives],
            "inputs": self.inputs,
            "outputs": self.outputs,
            "assumptions": self.assumptions,
            "invariants": self.invariants,
            "verified": self.verified,
            "token_usage": self.token_usage.to_dict() if self.token_usage else None,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }


@dataclass
class Trace:
    """A complete execution trace of AI decision steps."""

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = "unnamed_trace"
    goal: str = ""
    steps: list[StepRecord] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_step(self, step: StepRecord) -> StepRecord:
        step.index = len(self.steps)
        self.steps.append(step)
        return step

    def get_step(self, step_id: str) -> StepRecord | None:
        for s in self.steps:
            if s.step_id == step_id:
                return s
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "name": self.name,
            "goal": self.goal,
            "steps": [s.to_dict() for s in self.steps],
            "metadata": self.metadata,
        }
