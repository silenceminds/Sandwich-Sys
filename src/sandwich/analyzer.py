"""Analysis engine for step rationale, dependency graphs, counterfactuals, and anomalies."""

from __future__ import annotations

from dataclasses import dataclass, field
import statistics
from typing import Any

from sandwich.models import StepRecord, Trace


@dataclass
class Anomaly:
    step_id: str
    step_index: int
    step_name: str
    kind: str
    severity: str  # "low", "medium", "high"
    message: str


@dataclass
class StepExplanation:
    step_id: str
    index: int
    name: str
    chosen_action: str
    rationale: str
    rationale_source: str  # "observed" (recorded during execution) or "reconstructed" (inferred post-hoc)
    observed_rationale: str | None
    reconstructed_rationale: str | None
    epistemic_note: str
    confidence: float | None
    score: float | None
    top_attributions: list[dict[str, Any]] = field(default_factory=list)
    alternatives_comparison: list[dict[str, Any]] = field(default_factory=list)
    upstream_steps: list[dict[str, Any]] = field(default_factory=list)


class SandwichAnalyzer:
    """Analyzes a Sandwich Trace to explain why specific steps were taken."""

    def __init__(self, trace: Trace):
        self.trace = trace

    def explain_step(self, step_id: str) -> StepExplanation:
        step = self.trace.get_step(step_id)
        if step is None:
            raise ValueError(f"Step '{step_id}' not found in trace '{self.trace.trace_id}'")

        sorted_attrs = sorted(step.attributions, key=lambda a: a.weight, reverse=True)
        top_attrs = [a.to_dict() for a in sorted_attrs]

        alts_comp = []
        for alt in step.alternatives:
            margin = None
            if step.score is not None and alt.score is not None:
                margin = round(step.score - alt.score, 4)
            alts_comp.append({
                "action": alt.action,
                "score": alt.score,
                "score_margin": margin,
                "reason_rejected": alt.reason_rejected,
            })

        upstream = []
        for pid in step.parent_ids:
            parent = self.trace.get_step(pid)
            if parent:
                upstream.append({
                    "step_id": parent.step_id,
                    "index": parent.index,
                    "name": parent.name,
                    "chosen_action": parent.chosen_action,
                })

        has_observed = bool(step.rationale.strip())
        observed = step.rationale.strip() if has_observed else None
        reconstructed = None if has_observed else self.infer_hidden_rationale(step_id)

        return StepExplanation(
            step_id=step.step_id,
            index=step.index,
            name=step.name,
            chosen_action=step.chosen_action,
            rationale=observed if observed is not None else (reconstructed or ""),
            rationale_source="observed" if has_observed else "reconstructed",
            observed_rationale=observed,
            reconstructed_rationale=reconstructed,
            epistemic_note=(
                "Observed decision evidence recorded during execution."
                if has_observed
                else "Reconstructed post-hoc from observed evidence; does not establish the AI model's actual hidden internal reasoning."
            ),
            confidence=step.confidence,
            score=step.score,
            top_attributions=top_attrs,
            alternatives_comparison=alts_comp,
            upstream_steps=upstream,
        )

    def build_dependency_graph(self) -> dict[str, Any]:
        nodes = [
            {
                "id": s.step_id,
                "index": s.index,
                "label": s.name,
                "kind": s.kind.value,
                "chosen_action": s.chosen_action,
                "confidence": s.confidence,
                "score": s.score,
            }
            for s in self.trace.steps
        ]
        edges = []
        for s in self.trace.steps:
            for pid in s.parent_ids:
                edges.append({"source": pid, "target": s.step_id})
        return {"nodes": nodes, "edges": edges}

    def get_downstream_steps(self, step_id: str) -> list[StepRecord]:
        """Find all steps that transitively depend on the given step_id."""
        children_map: dict[str, list[str]] = {}
        for s in self.trace.steps:
            for pid in s.parent_ids:
                children_map.setdefault(pid, []).append(s.step_id)

        visited: set[str] = set()
        queue = list(children_map.get(step_id, []))
        downstream: list[StepRecord] = []
        while queue:
            curr_id = queue.pop(0)
            if curr_id in visited:
                continue
            visited.add(curr_id)
            rec = self.trace.get_step(curr_id)
            if rec:
                downstream.append(rec)
                queue.extend(children_map.get(curr_id, []))
        return sorted(downstream, key=lambda r: r.index)

    def counterfactual_compare(self, step_id: str, alternative_action: str) -> dict[str, Any]:
        """Compare the chosen step against a specific alternative ('what-if' analysis)."""
        step = self.trace.get_step(step_id)
        if step is None:
            raise ValueError(f"Step '{step_id}' not found")

        matched_alt = next(
            (a for a in step.alternatives if a.action == alternative_action), None
        )
        if matched_alt is None:
            raise ValueError(
                f"Alternative '{alternative_action}' not found on step '{step_id}'"
            )

        score_delta = None
        if step.score is not None and matched_alt.score is not None:
            score_delta = round(matched_alt.score - step.score, 4)

        downstream = self.get_downstream_steps(step_id)
        return {
            "step_id": step.step_id,
            "step_name": step.name,
            "chosen_action": step.chosen_action,
            "chosen_score": step.score,
            "counterfactual_action": matched_alt.action,
            "counterfactual_score": matched_alt.score,
            "score_delta": score_delta,
            "reason_rejected": matched_alt.reason_rejected,
            "impacted_downstream_steps": [
                {"step_id": d.step_id, "index": d.index, "name": d.name}
                for d in downstream
            ],
        }

    def detect_anomalies(
        self,
        confidence_threshold: float = 0.5,
        score_margin_threshold: float = 0.05,
    ) -> list[Anomaly]:
        """Detect potential decision anomalies across the trace."""
        anomalies: list[Anomaly] = []
        durations = [s.duration_ms for s in self.trace.steps if s.duration_ms is not None]
        median_dur = statistics.median(durations) if durations else None

        for s in self.trace.steps:
            if not s.rationale.strip():
                anomalies.append(
                    Anomaly(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        kind="missing_rationale",
                        severity="low",
                        message="Step has no recorded rationale.",
                    )
                )

            if s.confidence is not None and s.confidence < confidence_threshold:
                anomalies.append(
                    Anomaly(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        kind="low_confidence",
                        severity="high" if s.confidence < 0.3 else "medium",
                        message=f"Low confidence ({s.confidence:.2f} < {confidence_threshold:.2f}).",
                    )
                )

            if s.score is not None:
                for alt in s.alternatives:
                    if alt.score is not None:
                        margin = s.score - alt.score
                        if margin < 0:
                            anomalies.append(
                                Anomaly(
                                    step_id=s.step_id,
                                    step_index=s.index,
                                    step_name=s.name,
                                    kind="suboptimal_choice",
                                    severity="high",
                                    message=(
                                        f"Alternative '{alt.action}' had higher score "
                                        f"({alt.score:.3f} > {s.score:.3f})."
                                    ),
                                )
                            )
                        elif margin < score_margin_threshold:
                            anomalies.append(
                                Anomaly(
                                    step_id=s.step_id,
                                    step_index=s.index,
                                    step_name=s.name,
                                    kind="narrow_margin",
                                    severity="medium",
                                    message=(
                                        f"Narrow score margin ({margin:.3f}) over "
                                        f"alternative '{alt.action}'."
                                    ),
                                )
                            )

            if median_dur and s.duration_ms is not None and s.duration_ms > 2.5 * median_dur:
                anomalies.append(
                    Anomaly(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        kind="latency_outlier",
                        severity="low",
                        message=f"Duration {s.duration_ms:.1f}ms is >2.5x median ({median_dur:.1f}ms).",
                    )
                )

        return anomalies

    def infer_hidden_rationale(self, step_id: str) -> str:
        """Reconstruct a plausible post-hoc explanation from observed evidence when no rationale was recorded.

        Note: A reconstructed rationale does not establish the AI model's actual hidden internal reasoning.
        """
        step = self.trace.get_step(step_id)
        if step is None:
            raise ValueError(f"Step '{step_id}' not found")

        if step.rationale.strip():
            return f"Observed rationale: {step.rationale.strip()}"

        clues: list[str] = []
        if step.attributions:
            top = max(step.attributions, key=lambda a: a.weight)
            clues.append(
                f"Primary driver was '{top.source}' (weight={top.weight:.2f}): {top.content}"
            )
        if step.alternatives:
            best_alt = max(
                step.alternatives,
                key=lambda a: a.score if a.score is not None else float("-inf"),
            )
            if step.score is not None and best_alt.score is not None:
                margin = step.score - best_alt.score
                clues.append(
                    f"Preferred '{step.chosen_action}' (score={step.score:.3f}) over "
                    f"'{best_alt.action}' (score={best_alt.score:.3f}, margin={margin:+.3f})"
                )
            else:
                clues.append(
                    f"Selected '{step.chosen_action}' over {len(step.alternatives)} alternative(s)"
                )
        if step.assumptions:
            clues.append(f"Relied on assumptions: {', '.join(step.assumptions)}")

        if not clues:
            return f"No observed rationale or decision evidence recorded for '{step.chosen_action}'."
        return "Reconstructed rationale (post-hoc, not observed internal reasoning): " + "; ".join(clues) + "."

    def localize_failure(self) -> dict[str, Any]:
        """Trace backward from a failed final step to pinpoint the earliest root-cause step."""
        failed_steps = [s for s in self.trace.steps if s.verified is False]
        if not failed_steps:
            return {"failed": False, "root_cause_step": None, "failure_chain": []}

        # Walk backward from the last failed step through its parent chain
        target = failed_steps[-1]
        chain: list[StepRecord] = []
        visited: set[str] = set()
        queue = [target.step_id]

        while queue:
            curr_id = queue.pop(0)
            if curr_id in visited:
                continue
            visited.add(curr_id)
            rec = self.trace.get_step(curr_id)
            if rec:
                chain.append(rec)
                for pid in rec.parent_ids:
                    queue.append(pid)

        chain.sort(key=lambda r: r.index)
        # Earliest step in the causal chain that failed verification or had unverified/risky assumptions
        root_cause = next(
            (s for s in chain if s.verified is False),
            chain[0] if chain else target,
        )

        return {
            "failed": True,
            "final_failed_step": {
                "step_id": target.step_id,
                "index": target.index,
                "name": target.name,
            },
            "root_cause_step": {
                "step_id": root_cause.step_id,
                "index": root_cause.index,
                "name": root_cause.name,
                "chosen_action": root_cause.chosen_action,
                "assumptions": root_cause.assumptions,
                "invariants": root_cause.invariants,
                "rationale": self.infer_hidden_rationale(root_cause.step_id),
            },
            "failure_chain": [
                {"step_id": s.step_id, "index": s.index, "name": s.name, "verified": s.verified}
                for s in chain
            ],
        }

