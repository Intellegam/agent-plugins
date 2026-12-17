# Intellegam Agent Plugins

Internal agent plugins for the Intellegam workspace, shared across Claude Code
and OpenAI Codex where their extension surfaces overlap.

## Marketplace

**Name:** `intellegam-agent-plugins`

## Available Plugins

### codex

OpenAI Codex collaboration MCP server for brainstorming, plan validation, and code review with an external AI agent.

**Includes:**

- MCP server configuration (references `github:Intellegam/codex-mcp`)
- `collaborating-with-codex` skill with collaboration guidelines

### claude-code

The reverse direction: lets OpenAI Codex consult Claude Code as a second-opinion agent for brainstorming, plan validation, and code review, or delegate scoped implementation. Select the Fable, Opus, Sonnet, or Haiku family per session; results report the observed serving model. This is a **Codex plugin** (`.codex-plugin/`), not a Claude Code plugin — install it via the Codex marketplace below.

**Includes:**

- MCP server configuration (references `github:Intellegam/claude-code-mcp`, tag-pinned)
- `collaborating-with-claude` skill with collaboration guidelines for the Codex side

### dev-workflow

Cross-host org development workflow for Claude Code and Codex: a setup consultant plus contract-driven validation and branch-promotion workflows (checks → review → docs sync → PR follow-through).

**Includes:**

- SessionStart hook — injects a scope-aware six-phase workflow with conditional plan consultation, persistent completion, and explicit authorization boundaries in Claude Code and Codex and re-fires after compaction
- Claude-only SubagentStart matcher — injects the workflow into implementation-capable `general-purpose`/`claude` agents without affecting reviewers; generic Codex sub-agents are intentionally excluded
- `setup` skill — inspects a repo, recommends checks/reviewers with evidence, configures applicable `AGENTS.md`/`CLAUDE.md`, and generates thin Claude/Codex wrappers for recommended repo-specific reviewers
- `update-dependencies` skill — discovers package-manager domains, audits constraints and release impact, and performs risk-grouped updates using repository policy and checks
- `dev-check`, `dev-review`, `dev-sync` skills — cross-host, risk-tiered validation with 1/2–3/5 independent reviews, targeted re-review, up to two fresh broad final-gate cycles, finding-producing reviewers held to the closest existing code path's rigor, and a final proportionality gate that subtracts excess from the final diff and tracks size by source, tests, docs and generated files; a merge-risk level, when there is one, sets the review budget so low and typical changes stop sooner
- Optional Code Tour phase — after PR creation, delegates reviewer walkthroughs to the separately installed `code-tour` plugin. The skill can publish to GitHub's Artifacts tab and refresh the artifact on new review-ready revisions when requested.
- `merge-risk` skill — an independent reviewer rates merge risk (alignment, impact per package or area, verification, rollback, error detection) on the plan and again on the diff, steers implementation only when the work got riskier than planned, and supplies the rating for the PR card that the main agent writes from `plugins/dev-workflow/references/pr-card.md` (risk and priority pills, Problem/Fix/How, Mermaid visual, evidence, merge-risk table, size by kind with growth since the first review, a fold per touched area with an absolute size bar, and a Linear risk badge block) at the top of every PR body except branch promotions, plus a compact markdown chat card in the agent's replies
- `babysit-pr` skill — one shared event-driven PR policy plus non-invokable Claude Code/Codex host adapters; it verifies and automatically replies to clear feedback, watches reviews, comments, mergeability, pushes, and CI, and continues until the PR closes or needs a user decision
- `promote` skill — prepares, gates, and directly merges branch-promotion PRs once an explicitly requested promotion passes its gates (assessment and PR-only requests do not merge), then verifies the conditional release outcome from GitHub evidence
- One canonical internal reference per structural-and-lean, quality, merge-risk, correctness-fallback, and sync reviewer; Claude agents are thin wrappers and Codex sub-agents load the same references
- Explicit economical sub-agent selection, with Astra and Fable prohibited for review sub-agents unless the user authorizes that model for the review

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

Manual fallback without the plugin system: add the MCP server directly to `~/.codex/config.toml` — snippet in the [claude-code-mcp README](https://github.com/Intellegam/claude-code-mcp#installation).

## Versioning

**Claude Code plugins** — bump the version in both places and keep them in sync:

1. `plugins/<name>/.claude-plugin/plugin.json` - source of truth
2. `.claude-plugin/marketplace.json` - for discovery/updates

**Codex plugins** — only `plugins/<name>/.codex-plugin/plugin.json` carries a version; `.agents/plugins/marketplace.json` entries are unversioned.

**Dual-host plugins** — keep `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, and the Claude marketplace entry on the same release version.

Use semantic versioning (MAJOR.MINOR.PATCH). Plugin versions are their own release stream — a skill or config change still requires a plugin version bump, independent of the referenced MCP server's version.

## Documentation

- [Create plugins](https://code.claude.com/docs/en/plugins.md)
- [Plugins reference](https://code.claude.com/docs/en/plugins-reference.md)
- [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces.md)
