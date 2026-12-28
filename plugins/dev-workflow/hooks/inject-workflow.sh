#!/usr/bin/env bash
# Inject the shared workflow on session start in Claude Code and Codex. Both
# hosts fire SessionStart after compaction. The Claude-specific SubagentStart
# matcher intentionally excludes generic Codex sub-agents.
# Claude Code adds plain stdout to context only for SessionStart, so the
# SubagentStart hook passes `subagent-start` to get additionalContext JSON.
# Neither host expands variables in hook output, so fill in the plugin root here.
cat > /dev/null  # drain stdin
root=$(CDPATH= cd "$(dirname "$0")/.." && pwd) || exit 1
text=$(cat "$root/references/sub-agent-model-policy.md" "$root/hooks/dev-workflow.md" && printf x) || exit 1
text=${text%x}
placeholder='${CLAUDE_PLUGIN_ROOT}'
text=${text//"$placeholder"/"$root"}
if [ "${1:-}" != subagent-start ]; then
  printf '%s' "$text"
  exit 0
fi
text=${text//\\/\\\\}
text=${text//\"/\\\"}
text=${text//$'\n'/\\n}
text=${text//$'\r'/\\r}
text=${text//$'\t'/\\t}
printf '{"hookSpecificOutput":{"hookEventName":"SubagentStart","additionalContext":"%s"}}\n' "$text"
