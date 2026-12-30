"""Adapters for ingesting LLM, autonomous agent, and RL/search-tree traces into Sandwich."""

from __future__ import annotations

from typing import Any

from sandwich.models import Alternative, ContextAttribution, StepKind, StepRecord, Trace


class LLMAdapter:
    """Converts LLM chain-of-thought and tool-call logs into a Sandwich Trace."""

    @staticmethod
    def from_events(
        events: list[dict[str, Any]],
        name: str = "llm_trace",
        goal: str = "",
    ) -> Trace:
        trace = Trace(name=name, goal=goal)
        prev_id: str | None = None

        for ev in events:
            ev_type = ev.get("type", "reasoning")
            kind = StepKind.TOOL_CALL if ev_type == "tool_call" else StepKind.LLM_REASONING

            attributions = [
                ContextAttribution(
                    source=a.get("source", "prompt"),
                    content=a.get("content", ""),
                    weight=float(a.get("weight", 1.0)),
                )
                for a in ev.get("attributions", [])
            ]
            if not attributions and ev.get("prompt"):
                attributions.append(
                    ContextAttribution(source="prompt", content=str(ev["prompt"]), weight=1.0)
                )

            alternatives = [
                Alternative(
                    action=alt.get("action", ""),
                    score=alt.get("score"),
                    reason_rejected=alt.get("reason_rejected", ""),
                )
                for alt in ev.get("alternatives", [])
            ]

            step = StepRecord(
                kind=kind,
                name=ev.get("name", ev.get("tool", ev_type)),
                chosen_action=ev.get("chosen_action", ev.get("action", "")),
                rationale=ev.get("rationale", ev.get("thought", "")),
                confidence=ev.get("confidence"),
                score=ev.get("score"),
                parent_ids=[prev_id] if prev_id else [],
                attributions=attributions,
                alternatives=alternatives,
                inputs=ev.get("inputs", {}),
                outputs=ev.get("outputs", {}),
                duration_ms=ev.get("duration_ms"),
                metadata=ev.get("metadata", {}),
            )
            trace.add_step(step)
            prev_id = step.step_id

        return trace


class AgentAdapter:
    """Converts autonomous agent step-by-step action logs (e.g., ReAct, LangChain) into a Trace."""

    @staticmethod
    def from_logs(
        logs: list[dict[str, Any]],
        name: str = "agent_trace",
        goal: str = "",
    ) -> Trace:
        trace = Trace(name=name, goal=goal)
        prev_id: str | None = None

        for entry in logs:
            attributions = []
            if entry.get("observation"):
                attributions.append(
                    ContextAttribution(
                        source="observation",
                        content=str(entry["observation"]),
                        weight=0.9,
                    )
                )
            if entry.get("memory"):
                attributions.append(
                    ContextAttribution(
                        source="memory",
                        content=str(entry["memory"]),
                        weight=0.7,
                    )
                )

            alternatives = [
                Alternative(
                    action=alt.get("action", ""),
                    score=alt.get("score"),
                    reason_rejected=alt.get("reason_rejected", ""),
                )
                for alt in entry.get("alternatives", [])
            ]

            step = StepRecord(
                kind=StepKind.AGENT_ACTION,
                name=entry.get("tool", entry.get("action", "agent_step")),
                chosen_action=str(entry.get("action", "")),
                rationale=str(entry.get("thought", entry.get("rationale", ""))),
                confidence=entry.get("confidence"),
                score=entry.get("score"),
                parent_ids=[prev_id] if prev_id else [],
                attributions=attributions,
                alternatives=alternatives,
                inputs=entry.get("action_input", {}),
                outputs={"observation": entry.get("observation", "")},
                duration_ms=entry.get("duration_ms"),
                metadata=entry.get("metadata", {}),
            )
            trace.add_step(step)
            prev_id = step.step_id

        return trace


class SearchTreeAdapter:
    """Converts RL / planning search trees (e.g., MCTS, A*) into a Sandwich Trace."""

    @staticmethod
    def from_nodes(
        nodes: list[dict[str, Any]],
        name: str = "search_tree_trace",
        goal: str = "",
    ) -> Trace:
        trace = Trace(name=name, goal=goal)
        id_map: dict[str, str] = {}

        for node in nodes:
            ext_id = str(node.get("id", len(trace.steps)))
            ext_parent = node.get("parent_id")
            parent_ids = [id_map[str(ext_parent)]] if ext_parent is not None and str(ext_parent) in id_map else []

            attributions = []
            if node.get("state"):
                attributions.append(
                    ContextAttribution(source="state", content=str(node["state"]), weight=1.0)
                )
            if node.get("heuristic") is not None:
                attributions.append(
                    ContextAttribution(
                        source="heuristic",
                        content=f"h={node['heuristic']}",
                        weight=0.8,
                    )
                )

            alternatives = [
                Alternative(
                    action=str(sib.get("action", "")),
                    score=sib.get("score", sib.get("ucb")),
                    reason_rejected=sib.get("reason_rejected", "Lower UCB/heuristic score"),
                )
                for sib in node.get("siblings", [])
            ]

            step = StepRecord(
                kind=StepKind.SEARCH_NODE,
                name=str(node.get("name", node.get("action", f"node_{ext_id}"))),
                chosen_action=str(node.get("action", "")),
                rationale=str(node.get("rationale", f"Selected with score={node.get('score')}")),
                confidence=node.get("confidence"),
                score=node.get("score", node.get("value")),
                parent_ids=parent_ids,
                attributions=attributions,
                alternatives=alternatives,
                inputs={"state": node.get("state")},
                outputs={"visits": node.get("visits"), "value": node.get("value")},
                metadata=node.get("metadata", {}),
            )
            trace.add_step(step)
            id_map[ext_id] = step.step_id

        return trace
