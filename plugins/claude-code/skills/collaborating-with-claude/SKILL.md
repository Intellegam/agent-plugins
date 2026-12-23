---
name: collaborating-with-claude
description: How to consult Claude Code as a second-opinion agent. Use before brainstorming with Claude (aliases @claude, @claude-code), validating a plan, requesting an external code review, or starting any Claude session. Form your own analysis first and treat disagreement as signal.
---

# Claude Code Collaboration Guidelines

Claude Code is an external AI agent that serves as a collaborative partner. Use
it to stress-test your thinking, surface blind spots, and catch issues before
they reach the user. You remain the primary agent and own the task; Claude
supplies an independent critique, not task ownership. Critically evaluate its
output — treat it as a second opinion, not an authority.

Claude usually runs as the *operator's own* Claude Code, with their
configuration, plugins, skills, and connected tools. It does **not** see your
conversation, your instructions, or your tool results — pass the task
constraints and evidence explicitly in the prompt.

## Sessions

Use whatever tool you have to start or continue a Claude session: a connected MCP
server, T3 Code, or another session runner. Its own description defines the
parameters. On any of them:

- Run in the repository root, so Claude loads the right project's configuration.
- Choose the model explicitly: Fable for planning and discussion that need a
  top-tier perspective, Opus for bounded implementation and reviews. Set it
  again when resuming if the tool may not retain it, and check which model
  served the session when the tool reports it.
- Implement in a separate session with the agreed plan, file scope, and
  validation requirements. Keep the planning session for follow-ups.
- Run independent perspectives in parallel. Do useful local work meanwhile,
  collect each final result before synthesizing, and cancel sessions you no
  longer need.
- Tell the session not to delegate or consult other agents unless the task needs
  it.
- If no tool can reach Claude, say so. Never imply that Claude took part.

## Code review

Ask for reviews with a structured prompt. Read-only Claude may have **no
shell**, so it cannot run `git diff` itself: paste the diff into the prompt, or
name the exact files and the comparison context. Do not grant write access
merely so Claude can run git commands.

Ask for structured findings: ordered by severity, with file/line evidence, and
claims labeled verified vs. inferred. Example:

```
<task>Review this diff for correctness issues. Diff:
[paste git diff output]
</task>
<output_contract>Findings ordered by severity with file:line evidence.
Label each claim verified (you read the code) or inferred. No fixes unless asked.</output_contract>
<grounding_rules>Only cite code paths you can trace in the repo. </grounding_rules>
```

After receiving findings, evaluate each one critically — Claude can be wrong
too. Verify claims against the code before acting.

## Prompting Claude

- **Brief Opus 5.6 by outcome:** state a concise goal, success criteria, and key constraints. Let it choose the approach; don't script step-by-step instructions.
- **Structure only when needed:** use XML blocks (`<task>`, `<output_contract>`, `<grounding_rules>`, `<verification>`) when the prompt has multiple concerns.
- **Avoid anchoring:** share context and constraints, not your conclusions. Compare views afterwards.
- Don't mix unrelated tasks in one session — split them.

## Read-only vs. writable

Default to read-only. It may not cover the operator's connected tools, which can
have side effects: when it matters, prohibit external actions in the prompt.
Check that a resumed session still has the access you expect.

Keep Claude read-only while you are editing files yourself; two agents
mutating the same tree concurrently is asking for conflicts. Grant write access
only for a clear need, and always bound it in the prompt: which files may
change, which commands may run.

Well-scoped writable prompts:

- "Run `npm test` and report results. Only run tests, do not modify any code."
- "Implement `parseConfig` in `src/config.js` per this spec: ... Only modify this file."

## Guidelines

- Form your own analysis first, then consult — independent perspectives are the point
- Treat disagreement as signal: when Claude's view conflicts with yours, resolve it with evidence, not seniority
- Start a fresh session at meaningful task or topic boundaries, with a short
  handoff when it needs prior conclusions; continue one only for tightly
  related follow-ups
- Synthesize conclusions — present a joint recommendation, not raw Claude output
- Match effort to complexity — skip the consult for trivial changes
