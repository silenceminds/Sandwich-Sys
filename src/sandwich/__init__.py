"""Sandwich: AI step-decision explainability, provenance, and counterfactual analysis SDK."""

from sandwich.adapters import AgentAdapter, LLMAdapter, SearchTreeAdapter
from sandwich.analyzer import Anomaly, SandwichAnalyzer, StepExplanation
from sandwich.models import Alternative, ContextAttribution, StepKind, StepRecord, TokenUsage, Trace
from sandwich.monitor import TokenMonitor, WasteHotspot
from sandwich.storage import load_trace, save_trace, trace_from_json, trace_to_json
from sandwich.tracer import SandwichTracer
from sandwich.verifier import AuditFinding, FormalizationAuditor
from sandwich.visualizer import render_html, save_html

__all__ = [
    "AgentAdapter",
    "Alternative",
    "Anomaly",
    "AuditFinding",
    "ContextAttribution",
    "FormalizationAuditor",
    "LLMAdapter",
    "SandwichAnalyzer",
    "SandwichTracer",
    "SearchTreeAdapter",
    "StepExplanation",
    "StepKind",
    "StepRecord",
    "TokenMonitor",
    "TokenUsage",
    "Trace",
    "WasteHotspot",
    "load_trace",
    "render_html",
    "save_html",
    "save_trace",
    "trace_from_json",
    "trace_to_json",
]
