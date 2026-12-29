# Intellegam Agent Plugins

Internal agent plugins for the Intellegam workspace, shared across Claude Code
and OpenAI Codex where their extension surfaces overlap.

## Marketplace

**Name:** `intellegam-agent-plugins`

## Available Plugins

### codex

Consult OpenAI Codex as an external AI agent for brainstorming, plan validation, and code review.

**Includes:**

- MCP server configuration (references `github:Intellegam/codex-mcp`)
- `collaborating-with-codex` skill with collaboration guidelines

### claude-code

The reverse direction: lets OpenAI Codex consult Claude Code as a second-opinion agent for brainstorming, plan validation, and code review, or delegate scoped implementation. Select the Fable, Opus, Sonnet, or Haiku family per session; results report the observed serving model. This is a **Codex plugin** (`.codex-plugin/`), not a Claude Code plugin — install it via the Codex marketplace below.

**Includes:**

- MCP server configuration (references `github:Intellegam/claude-code-mcp`, tag-pinned)
- `collaborating-with-claude` skill with collaboration guidelines for the Codex side

### dev-workflow

Cross-host org development workflow for Claude Code and Codex: a setup consultant plus contract-driven validation and branch-promotion workflows (checks → review → prose hygiene and sync → PR follow-through).

Each [skill](plugins/dev-workflow/skills), [agent](plugins/dev-workflow/agents) and [hook](plugins/dev-workflow/hooks) documents its own behavior.

Repos declare commands, situational checks, standards docs, repo-specific reviewers, and an optional pointer to normal promotion-policy documentation in applicable `AGENTS.md`/`CLAUDE.md`; run `/dev-workflow:setup` in Claude Code or `$dev-workflow:setup` in Codex to onboard a repo.

### code-tour

Cross-host agent-generated visual PR walkthroughs. An agent authors a `tour.tsx` — free JSX for narrative and diagrams — but **never writes code**: every snippet is a reference into a raw `pr.diff`, resolved at build time, so hallucinated diff content is structurally impossible. `bun run build` bundles everything into a single offline `tour.html` that also serves as a line-level review surface.

**Includes:**

- `code-tour` skill — delegates tour creation to a fresh worker when available, delivers the offline file, and optionally uses the host's explicitly authorized publishing route
- `code-tour-author` agent — Claude Code's packaged fresh-context authoring worker; Codex uses an equivalent fresh `spawn_agent` worker from the shared skill
- `tour-viewer` — the reference components (`Tour`, `Section`, `Diff`, `Annotation`, `Graph`), diff parsing/slicing, the `@pierre/diffs` render + review layer (line/range comments, local persistence, agent-prompt and `gh api` review export), and the single-file build pipeline

Ask Claude Code, Codex, or ChatGPT Work to "create a code tour for PR N", or invoke the `code-tour` skill directly.

## Claude Code installation

Add the marketplace to your project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "intellegam-agent-plugins": {
      "source": {
        "source": "github",
        "repo": "intellegam/agent-plugins"
      }
    }
  },
  "enabledPlugins": {
    "codex@intellegam-agent-plugins": true,
    "dev-workflow@intellegam-agent-plugins": true,
    "code-tour@intellegam-agent-plugins": true
  }
}
```

## Codex installation

The repo doubles as a Codex plugin marketplace (`.agents/plugins/marketplace.json`). Add it once:

```bash
codex plugin marketplace add Intellegam/agent-plugins
```

Then install `claude-code`, `dev-workflow`, and `code-tour` from the Plugins Directory in ChatGPT Work or Codex. The collaboration skill is `$claude-code:collaborating-with-claude`; workflow entrypoints are `$dev-workflow:setup`, `$dev-workflow:update-dependencies`, `$dev-workflow:dev-check`, `$dev-workflow:dev-review`, `$dev-workflow:dev-sync`, `$dev-workflow:merge-risk`, `$dev-workflow:babysit-pr`, and `$dev-workflow:promote`; code tours use `$code-tour:code-tour`.

Without the plugin, use any available Claude session runner, such as a connected MCP server or T3 Code.

## Documentation

- [Create plugins](https://code.claude.com/docs/en/plugins.md)
- [Plugins reference](https://code.claude.com/docs/en/plugins-reference.md)
- [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces.md)
