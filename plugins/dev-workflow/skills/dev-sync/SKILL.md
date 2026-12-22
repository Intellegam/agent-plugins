---
name: dev-sync
description: Prune and sync prose after review or on request.
---

# Prose Hygiene and Sync

## Scale to Risk

Use the level `dev-review` worked to, or its tier when there is none. Cover the
complete target, including its comments and docstrings.

- **Tiny/normal** (level low or typical): apply the canonical contract yourself in the main session. Do not launch a sub-agent.
- **High-risk** (level high or very high): delegate one read-only review.

Read and apply the shared sub-agent model policy at
`../../references/sub-agent-model-policy.md` when delegating a sync review.

## Canonical Sync Contract

The non-invokable reviewer contract is `references/sync-reviewer.md` adjacent to this skill. Read it completely before a self-check; for a delegated review, resolve its absolute path and require the reviewer to do the same. Fail closed: if the reference cannot be loaded, stop and report the path/error rather than perform a generic review.

### Claude Code adapter

Launch the thin `dev-sync-reviewer` agent with the goal, complete target, and Review Inputs. Its wrapper loads the canonical reference through `${CLAUDE_PLUGIN_ROOT}`.

### Codex adapter

Use `spawn_agent` with a read-only/no-delegation task. Pass the resolved absolute sync-reference path, goal, exact target, changed and untracked paths, and Review Inputs. Let it inspect the shared checkout directly.

If delegation is unavailable, perform the same contract directly and state the fallback.

Apply clear findings within the requested scope.

## Recheck After Edits

If review or sync changes any file after the last `dev-check`, rerun all Required Checks plus newly matching Situational Checks. Do not commit post-check edits without validation.

## Commit/Push/PR

Run `dev-review`'s Proportionality Gate first. Push only to feature branches, never to the default or protected branches;
force-push only with `--force-with-lease`. After creating a PR, handle the top-level Code Tour phase and continue to
`babysit-pr`; tour publication has its own authorization boundary.
