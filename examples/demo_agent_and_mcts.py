"""End-to-end example of using Sandwich to explain why an AI took each step."""

from sandwich import (
    Alternative,
    ContextAttribution,
    SandwichAnalyzer,
    SandwichTracer,
    StepKind,
    save_html,
)


def main() -> None:
    tracer = SandwichTracer(
        name="incident_triage_agent",
        goal="Diagnose and mitigate high API latency",
    )

    with tracer.step(
        name="inspect_metrics",
        kind=StepKind.TOOL_CALL,
        chosen_action="query_prometheus_p99",
        rationale="P99 latency spiked to 2.4s; need to isolate which service regressed.",
        confidence=0.91,
        score=0.88,
    ) as s1:
        s1.attributions.append(
            ContextAttribution(source="alert", content="API p99 > 2000ms for 5m", weight=0.95)
        )
        s1.alternatives.append(
            Alternative(
                action="restart_all_pods",
                score=0.35,
                reason_rejected="Destructive without root cause",
            )
        )

    with tracer.step(
        name="check_db_locks",
        kind=StepKind.AGENT_ACTION,
        chosen_action="run_pg_stat_activity",
        rationale="DB connection pool saturation observed in service logs.",
        confidence=0.84,
        score=0.82,
        parent_ids=[s1.step_id],
    ) as s2:
        s2.attributions.append(
            ContextAttribution(source="logs", content="Timeout acquiring DB connection", weight=0.9)
        )

    analyzer = SandwichAnalyzer(tracer.trace)
    print("Step 1 Explanation:", analyzer.explain_step(s1.step_id))
    print("Counterfactual:", analyzer.counterfactual_compare(s1.step_id, "restart_all_pods"))
    print("Anomalies:", analyzer.detect_anomalies())

    out = save_html(tracer.trace, "sandwich_trace.html")
    print(f"Saved interactive trace viewer to {out}")


if __name__ == "__main__":
    main()
