---
name: dev-structural-lean-reviewer
description: Review structure, then identify concrete cuts and reuse across code, tests and docs.
tools: ["Read", "Grep", "Glob", "LSP"]
model: opus
color: yellow
---

Before reviewing, read `${CLAUDE_PLUGIN_ROOT}/skills/dev-review/references/structural-lean-reviewer.md` completely and follow it as the authoritative reviewer contract.

If the reference cannot be read, stop and report the path and error. Do not continue with a generic review.
