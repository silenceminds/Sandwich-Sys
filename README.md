# Sandwich

Sandwich helps you see **why** an AI took a specific step when solving a hard problem—like a math proof, a system architecture design, or an agent workflow.

Instead of guessing what happened inside a long AI run, Sandwich records each step, the reason it was chosen over other options, where a proof or design broke, and where the model wasted tokens.

## What Sandwich Does

- **Explains every step**: Shows what the AI chose, what other options it rejected, and what inputs drove the choice.
- **Separates Observed Evidence from Reconstructed Rationale**:
  - **Observed decision evidence**: Information actually recorded during execution (explicit rationales, context attributions, scores, alternatives, assumptions).
  - **Reconstructed rationale**: A plausible post-hoc explanation inferred afterward when no rationale was recorded. A reconstructed explanation **cannot** establish an AI model's actual hidden internal reasoning, and Sandwich labels it explicitly as post-hoc.
- **Pinpoints proof & design failures**: If a math proof or system design fails at the end, Sandwich traces backward to find the exact earlier step that caused it.
- **Monitors token waste**: Tracks how many tokens were spent in each thinking mode (like chain-of-thought or backtracking) and highlights where tokens were wasted on failed or redundant steps.
- **Exports an interactive HTML report**: Generates a single HTML file you can open in any browser to inspect the timeline.
- **Redacts secrets**: Automatically strips API keys, bearer tokens, and passwords from saved traces.

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from sandwich import (
    Alternative,
    ContextAttribution,
    SandwichAnalyzer,
    SandwichTracer,
    StepKind,
    TokenMonitor,
    TokenUsage,
    save_html,
    save_trace,
)

tracer = SandwichTracer(name="math_proof", goal="Prove convergence")

with tracer.step(
    name="choose_test",
    kind=StepKind.MATH_PROOF_STEP,
    chosen_action="ratio_test",
    confidence=0.90,
    score=0.92,
) as step:
    step.assumptions.append("All terms are positive")
    step.attributions.append(
        ContextAttribution(source="problem", content="Factorial in denominator", weight=0.95)
    )
    step.alternatives.append(
        Alternative(action="integral_test", score=0.40, reason_rejected="Harder to integrate")
    )
    step.token_usage = TokenUsage(
        input_tokens=120,
        output_tokens=60,
        thinking_tokens=150,
        thinking_mode="chain_of_thought",
    )
    step.verified = True

# 1. See why the AI chose this step
analyzer = SandwichAnalyzer(tracer.trace)
print(analyzer.infer_hidden_rationale(step.step_id))

# 2. Check if any step failed and find the root cause
print(analyzer.localize_failure())

# 3. Check token usage and wasted tokens
print(TokenMonitor(tracer.trace).analyze())

# 4. Save JSON trace and interactive HTML viewer
save_trace(tracer.trace, "trace.json")
save_html(tracer.trace, "trace.html")
```

## Command-Line Tool

You can inspect any saved JSON trace from the terminal:

```bash
sandwich inspect trace.json --html trace.html
```
