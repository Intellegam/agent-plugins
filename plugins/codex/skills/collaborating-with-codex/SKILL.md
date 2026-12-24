---
name: collaborating-with-codex
description: Consult Codex for independent plan validation or review. Use for material design decisions, trust-boundary changes, uncertain approaches, or an explicit request to consult Codex.
---

# Codex Collaboration Guidelines

Codex is an external AI agent that serves as a collaborative partner. Use it to stress-test your thinking, surface blind spots, and catch issues before they reach the user. To get the most value, let Codex reason independently — share context and constraints, not your conclusions. Critically evaluate its output — treat it as a second opinion, not an authority.

## Sessions

Use whatever tool you have to start or continue a Codex session: a connected MCP
server, T3 Code, or another session runner. Its own description defines the
parameters. On any of them:

- Run in the repository root, read-only unless the task needs more.
- Choose the model explicitly: Sol for implementation and scoped reviews, Astra for architecture. Set it again when resuming if the tool may not retain it.
- Continue the same session for follow-ups. Start parallel sessions for independent perspectives.
- Run in the background only when you have other work to do; otherwise wait for the result instead of polling.
- Tell the session not to delegate or consult other agents unless the task needs it.
- If no tool can reach Codex, say so. Never imply that Codex took part.

## Prompting Codex

Give Codex models such as GPT-6.3 a bounded brief:

- **Target:** one task per session, naming the files, lines, diff, or decision to examine. Avoid open-ended fishing such as "tell me what stands out".
- **Constraints up front:** scope, behavior that must not change, and evidence rules. Withhold your own conclusions to avoid anchoring.
- **Output contract:** the exact shape, length, and point at which to stop.

Use XML blocks when the prompt has multiple concerns, adding `<verification>` when Codex must check its own work:

```
<task>Diagnose why POST /api/upload returns 413 for files under the 10MB limit. Start at src/upload.ts:40.</task>
<grounding_rules>Only cite code paths you can trace. Mark inferences explicitly.</grounding_rules>
<output_contract>Return: root cause, evidence, and a fix recommendation.</output_contract>
```

## Scenarios

### Planning & Architecture

For material design choices, trust-boundary changes, or uncertain approaches,
validate the plan with Codex. Routine implementation choices do not require a
separate plan-review round:

1. **Form your own analysis first** — draft independently to avoid anchoring bias
2. **Get Codex's independent view** — share the problem context and constraints, let Codex form its own approach
3. **Compare the evidence** — follow up in the same session on substantive disagreements; resolve them with evidence or report the remaining decision

### Code Review

Use Codex for external correctness review of code changes. Name the exact target: uncommitted changes, a branch diff with its base, or a commit. Built-in review modes with a preset target may silently ignore your prompt; when you have instructions, use a custom-prompt mode or a normal session.
After receiving findings, critically evaluate each one — not every finding warrants action and codex could always make a mistake too. Distinguish quick patches from deeper architectural issues and prioritize accordingly.

## Write Access

Grant write access only when the task requires changes, or commands the read-only session cannot run. **Always define explicit boundaries in the prompt** — Codex will act on what it thinks is needed unless scoped otherwise.

Well-scoped prompt examples:

- "Run `uv run pytest tests/test_api.py` and report results. Only run tests, do not modify any code."
- "Implement `parse_config` in `src/config.py` per this spec: ... Only modify this file."

## Guidelines

- Synthesize conclusions — present a joint recommendation, not raw Codex output
- Match effort to complexity — skip Codex for simple, straightforward changes
