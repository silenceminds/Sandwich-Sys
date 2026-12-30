"""Interactive self-contained HTML trace timeline & rationale viewer for Sandwich."""

from __future__ import annotations

import html
import json
from pathlib import Path

from sandwich.analyzer import SandwichAnalyzer
from sandwich.models import Trace


def render_html(trace: Trace) -> str:
    """Render a self-contained interactive HTML dashboard for a Sandwich Trace."""
    analyzer = SandwichAnalyzer(trace)
    anomalies = analyzer.detect_anomalies()
    payload = {
        "trace": trace.to_dict(),
        "graph": analyzer.build_dependency_graph(),
        "anomalies": [
            {
                "step_id": a.step_id,
                "kind": a.kind,
                "severity": a.severity,
                "message": a.message,
            }
            for a in anomalies
        ],
    }
    # Prevent </script> breakout and HTML injection inside inline script
    data_json = (
        json.dumps(payload)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    safe_title = html.escape(trace.name)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Sandwich — {safe_title}</title>
  <style>
    :root {{
      --bg: #0f172a; --panel: #1e293b; --border: #334155;
      --text: #f8fafc; --muted: #94a3b8; --accent: #38bdf8;
      --warn: #f59e0b; --danger: #ef4444; --ok: #10b981;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
      background: var(--bg); color: var(--text); display: flex; flex-direction: column; height: 100vh;
    }}
    header {{
      padding: 14px 20px; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; background: #0b1120;
    }}
    header h1 {{ margin: 0; font-size: 18px; }}
    header .goal {{ color: var(--muted); font-size: 13px; margin-top: 2px; }}
    .main {{ display: grid; grid-template-columns: 360px 1fr; flex: 1; overflow: hidden; }}
    .timeline {{ border-right: 1px solid var(--border); overflow-y: auto; padding: 12px; }}
    .step-card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      padding: 10px 12px; margin-bottom: 10px; cursor: pointer; transition: border-color 0.15s;
    }}
    .step-card:hover, .step-card.active {{ border-color: var(--accent); }}
    .step-meta {{ display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }}
    .step-title {{ font-weight: 600; margin: 4px 0; font-size: 14px; }}
    .badge {{
      display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 10px; font-weight: 600;
      background: #0284c7; color: white; margin-right: 4px;
    }}
    .badge.warn {{ background: var(--warn); color: #000; }}
    .badge.danger {{ background: var(--danger); color: #fff; }}
    .detail {{ padding: 20px; overflow-y: auto; }}
    .section {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      padding: 14px 16px; margin-bottom: 14px;
    }}
    .section h3 {{ margin: 0 0 10px 0; font-size: 14px; color: var(--accent); text-transform: uppercase; letter-spacing: 0.04em; }}
    .bar-bg {{ background: #0f172a; height: 6px; border-radius: 3px; overflow: hidden; margin-top: 4px; }}
    .bar-fill {{ background: var(--accent); height: 100%; }}
    pre {{ background: #0b1120; padding: 10px; border-radius: 6px; overflow-x: auto; font-size: 12px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>🥪 Sandwich Trace Inspector — <span id="trace-name"></span></h1>
      <div class="goal" id="trace-goal"></div>
    </div>
    <div id="trace-stats" style="font-size:13px; color: var(--muted);"></div>
  </header>
  <div class="main">
    <div class="timeline" id="timeline"></div>
    <div class="detail" id="detail"><p style="color:var(--muted)">Select a step to inspect why the AI took it.</p></div>
  </div>
  <script>
    const DATA = {data_json};
    const steps = DATA.trace.steps;
    const anomaliesByStep = {{}};
    for (const a of DATA.anomalies) {{
      (anomaliesByStep[a.step_id] = anomaliesByStep[a.step_id] || []).push(a);
    }}
    document.getElementById("trace-name").textContent = DATA.trace.name;
    document.getElementById("trace-goal").textContent = DATA.trace.goal ? "Goal: " + DATA.trace.goal : "";
    document.getElementById("trace-stats").textContent = `${{steps.length}} steps · ${{DATA.anomalies.length}} anomalies`;

    const timeline = document.getElementById("timeline");
    const detail = document.getElementById("detail");

    function esc(val) {{
      return String(val ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }}

    function selectStep(step, cardEl) {{
      document.querySelectorAll(".step-card").forEach(c => c.classList.remove("active"));
      if (cardEl) cardEl.classList.add("active");
      const anoms = anomaliesByStep[step.step_id] || [];
      detail.innerHTML = `
        <div class="section">
          <h3>Step #${{esc(step.index)}}: ${{esc(step.name)}}</h3>
          <p><strong>Chosen Action:</strong> <code>${{esc(step.chosen_action)}}</code></p>
          <p><strong>Observed Rationale:</strong> ${{step.rationale ? esc(step.rationale) : "<em>No observed rationale recorded during execution</em>"}}</p>
          <p style="font-size:12px;color:var(--muted)">
            Kind: ${{esc(step.kind)}} · Confidence: ${{esc(step.confidence ?? "N/A")}} · Score: ${{esc(step.score ?? "N/A")}} · Duration: ${{esc(step.duration_ms ?? "N/A")}} ms
          </p>
          ${{anoms.length ? `<div style="margin-top:8px">${{anoms.map(a => `<span class="badge ${{a.severity === 'high' ? 'danger' : 'warn'}}">${{esc(a.kind)}}: ${{esc(a.message)}}</span>`).join(" ")}}</div>` : ""}}
        </div>
        <div class="section">
          <h3>Context Attributions (${{step.attributions.length}})</h3>
          ${{step.attributions.length ? step.attributions.map(a => `
            <div style="margin-bottom:10px">
              <div style="display:flex;justify-content:space-between;font-size:12px">
                <strong>${{esc(a.source)}}</strong><span>weight: ${{esc(a.weight)}}</span>
              </div>
              <div class="bar-bg"><div class="bar-fill" style="width:${{Math.min(100, Math.max(0, Number(a.weight) * 100))}}%"></div></div>
              <div style="font-size:12px;color:var(--muted);margin-top:4px">${{esc(a.content)}}</div>
            </div>
          `).join("") : "<p style='color:var(--muted);font-size:13px'>No attributions recorded.</p>"}}
        </div>
        <div class="section">
          <h3>Alternatives Considered (${{step.alternatives.length}})</h3>
          ${{step.alternatives.length ? step.alternatives.map(alt => `
            <div style="margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--border)">
              <div><strong>${{esc(alt.action)}}</strong> <span style="color:var(--muted);font-size:12px">(score: ${{esc(alt.score ?? "N/A")}})</span></div>
              <div style="font-size:12px;color:var(--muted)">Rejected: ${{esc(alt.reason_rejected || "N/A")}}</div>
            </div>
          `).join("") : "<p style='color:var(--muted);font-size:13px'>No alternatives recorded.</p>"}}
        </div>
        <div class="section">
          <h3>Inputs & Outputs</h3>
          <pre>${{esc(JSON.stringify({{inputs: step.inputs, outputs: step.outputs}}, null, 2))}}</pre>
        </div>
      `;
    }}

    steps.forEach((s, idx) => {{
      const card = document.createElement("div");
      card.className = "step-card";
      const anoms = anomaliesByStep[s.step_id] || [];
      card.innerHTML = `
        <div class="step-meta"><span>#${{esc(s.index)}} · ${{esc(s.kind)}}</span><span>${{s.confidence !== null ? "conf " + esc(s.confidence) : ""}}</span></div>
        <div class="step-title">${{esc(s.name)}}</div>
        <div>
          ${{anoms.map(a => `<span class="badge ${{a.severity === 'high' ? 'danger' : 'warn'}}">${{esc(a.kind)}}</span>`).join("")}}
        </div>
      `;
      card.onclick = () => selectStep(s, card);
      timeline.appendChild(card);
      if (idx === 0) selectStep(s, card);
    }});
  </script>
</body>
</html>
"""


def save_html(trace: Trace, output_path: str | Path) -> Path:
    """Write the interactive HTML trace viewer to disk."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(trace), encoding="utf-8")
    return path
