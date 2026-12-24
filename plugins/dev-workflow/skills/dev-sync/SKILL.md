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

The contract is `references/sync-reviewer.md` beside this skill. Read it completely before a self-check. Fail closed: whoever applies it stops and reports the path and error if it cannot be loaded, rather than perform a generic review.

- **Claude Code**: launch the `dev-sync-reviewer` agent with the goal, complete target, and Review Inputs.
- **Codex**: `spawn_agent` a read-only worker, told not to delegate, with the resolved absolute contract path to read first, goal, exact target, changed and untracked paths, and Review Inputs. It inspects the shared checkout directly.

If delegation is unavailable, perform the same contract directly and state the fallback. Apply clear findings within the requested scope.

## Recheck After Edits

Once review and sync edits are finished, run all Required Checks plus newly matching Situational Checks on the final revision, unless they already passed on it. When only prose changed since they passed, rerun just the checks that read prose. Do not commit post-check edits without validation.

Then run `dev-review`'s Proportionality Gate before any commit, push or PR.
