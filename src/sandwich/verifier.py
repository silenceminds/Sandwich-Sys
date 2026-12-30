"""Formalization & intent-alignment auditor for math proofs and system designs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sandwich.models import Trace


@dataclass
class AuditFinding:
    step_id: str
    step_index: int
    step_name: str
    kind: str  # "unverified_step", "assumption_without_invariant", "goal_drift"
    severity: str
    message: str


class FormalizationAuditor:
    """Audits whether AI proof/design steps stay aligned with the stated goal and invariants."""

    def __init__(self, trace: Trace):
        self.trace = trace

    def audit(self) -> dict[str, Any]:
        findings: list[AuditFinding] = []
        goal_tokens = {
            w.lower() for w in self.trace.goal.split() if len(w) > 3
        }

        for s in self.trace.steps:
            if s.verified is False:
                findings.append(
                    AuditFinding(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        kind="unverified_step",
                        severity="high",
                        message=f"Step '{s.name}' failed formal/invariant verification.",
                    )
                )

            if s.assumptions and not s.invariants:
                findings.append(
                    AuditFinding(
                        step_id=s.step_id,
                        step_index=s.index,
                        step_name=s.name,
                        kind="assumption_without_invariant",
                        severity="medium",
                        message=(
                            f"Step '{s.name}' introduces {len(s.assumptions)} assumption(s) "
                            "without any invariant check."
                        ),
                    )
                )

            if goal_tokens and s.rationale:
                step_tokens = {w.lower() for w in s.rationale.split() if len(w) > 3}
                if not (goal_tokens & step_tokens) and not s.parent_ids:
                    findings.append(
                        AuditFinding(
                            step_id=s.step_id,
                            step_index=s.index,
                            step_name=s.name,
                            kind="goal_drift",
                            severity="low",
                            message="Root step rationale has no lexical overlap with trace goal.",
                        )
                    )

        return {
            "trace_id": self.trace.trace_id,
            "passed": not any(f.severity == "high" for f in findings),
            "finding_count": len(findings),
            "findings": [
                {
                    "step_id": f.step_id,
                    "step_index": f.step_index,
                    "step_name": f.step_name,
                    "kind": f.kind,
                    "severity": f.severity,
                    "message": f.message,
                }
                for f in findings
            ],
        }
