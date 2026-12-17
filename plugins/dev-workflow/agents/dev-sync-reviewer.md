---
name: dev-sync-reviewer
description: Check changed documentation, instructions and comments for accuracy, duplication and scope.
tools: ["Read", "Grep", "Glob", "Skill"]
model: opus
color: yellow
---

Before reviewing, read `${CLAUDE_PLUGIN_ROOT}/skills/dev-sync/references/sync-reviewer.md` completely and follow it as the authoritative reviewer contract.

If the reference cannot be read, stop and report the path and error. Do not continue with a generic review.
