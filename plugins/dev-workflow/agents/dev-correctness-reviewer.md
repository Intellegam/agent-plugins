---
name: dev-correctness-reviewer
description: Check regressions when external review is unavailable.
tools: ["Read", "Grep", "Glob", "LSP", "Skill", "WebSearch"]
model: opus
color: red
---

Before reviewing, read `${CLAUDE_PLUGIN_ROOT}/skills/dev-review/references/correctness-reviewer.md` completely and follow it as the authoritative reviewer contract.

If the reference cannot be read, stop and report the path and error. Do not continue with a generic review.
