"""Command-line interface for Sandwich trace inspection and auditing."""

from __future__ import annotations

import argparse
import json
import sys

from sandwich.analyzer import SandwichAnalyzer
from sandwich.monitor import TokenMonitor
from sandwich.storage import load_trace
from sandwich.verifier import FormalizationAuditor
from sandwich.visualizer import save_html


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sandwich",
        description="Sandwich — AI step-decision explainability & proof/design auditor",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    inspect_p = sub.add_parser("inspect", help="Inspect a saved JSON trace")
    inspect_p.add_argument("trace_file", help="Path to trace JSON file")
    inspect_p.add_argument("--html", help="Optional path to export interactive HTML viewer")
    inspect_p.add_argument("--json", action="store_true", help="Output report as JSON")

    args = parser.parse_args(argv)

    if args.command == "inspect":
        trace = load_trace(args.trace_file)
        analyzer = SandwichAnalyzer(trace)
        anomalies = analyzer.detect_anomalies()
        failure = analyzer.localize_failure()
        audit = FormalizationAuditor(trace).audit()
        token_report = TokenMonitor(trace).analyze()

        report = {
            "trace": trace.name,
            "goal": trace.goal,
            "steps": len(trace.steps),
            "anomalies": [
                {"step": a.step_name, "kind": a.kind, "severity": a.severity, "message": a.message}
                for a in anomalies
            ],
            "failure_localization": failure,
            "formalization_audit": audit,
            "token_monitor": token_report,
        }

        if args.html:
            out = save_html(trace, args.html)
            report["html_exported"] = str(out)

        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Sandwich Trace: {trace.name} ({len(trace.steps)} steps)")
            if trace.goal:
                print(f"Goal: {trace.goal}")
            print(f"Anomalies: {len(anomalies)} | Audit Passed: {audit['passed']}")
            if failure["failed"]:
                rc = failure["root_cause_step"]
                print(f"Root-Cause Failure: Step #{rc['index']} '{rc['name']}' -> {rc['rationale']}")
            if args.html:
                print(f"HTML Viewer saved to: {args.html}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
