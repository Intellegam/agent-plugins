# Agent Plugins

When online docs disagree with the installed Codex CLI, trust the CLI.
Verify structural changes with a local marketplace install.

- Update the corresponding `.mcp.json` pin when adopting a new MCP server release.
- Apply `plugins/dev-workflow/references/sub-agent-model-policy.md` to sub-agent delegation inside and outside the plugin.
- Any change under `plugins/<name>/`, except its top-level `README.md` and `tests/`, must bump the plugin's version above the PR merge base in every `plugins/<name>/.*-plugin/plugin.json` and in `.claude-plugin/marketplace.json`; installed copies are cached by version.

## Required Checks

Run the three suites in [plugins.yml](.github/workflows/plugins.yml) with
`PLUGIN_BASE` set to the PR merge base. Without it the cache check skips.
