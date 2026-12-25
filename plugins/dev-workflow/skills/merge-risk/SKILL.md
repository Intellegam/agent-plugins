---
name: merge-risk
description: Rate PR plans and diffs. Write and refresh PR cards.
---

# Merge Risk

Rate each PR's diff once, and high-risk work also on the plan, as the baseline
for drift. Skip branch promotions, which carry already-reviewed work.

## Reviewer

The canonical contract is `references/merge-risk-reviewer.md`. Read the shared
sub-agent model policy at `../../references/sub-agent-model-policy.md` before
launching it. Launch the `dev-merge-risk-reviewer` agent in Claude Code or a
`spawn_agent` worker given the contract's resolved absolute path in Codex, under
the same target, read-only, no-delegation and fail-closed rules as
`dev-review`'s Host Adapters.

Use a fresh reviewer for each rating. Give it the mode, the goal, the task
source (issue, report, or request text) and any check results for the assessed
commit, which it cannot fetch itself. It never receives the author's argument
that the change is safe, the proportionality gate's output or the size ledger.

## 1. Plan Mode

Only for work in `dev-check`'s high-risk tier, and not when a parent agent owns
the PR: before implementing, run the reviewer in plan mode with the plan text.
Weigh any safer approach it names where that costs little, and include its
profile in any plan consultation. The profile you implement against is the
baseline; keep it in task context, across compaction and handoff, until the PR
closes.

## 2. Diff Mode

Give the reviewer the same complete target the review panel gets, diffed
against the merge base, with the baseline when there is one; nothing needs to be
committed yet. Finish the checks due so far, include their results and say if
the full suite is still due.
Handle drift within the review budget: lower a drifted item, or keep it, with
one line for the card's drift table either way.

The card names commits. When the change is committed, record that commit as
`head`, the merge base as `base` and the base branch as `target`, unless the
committed diff adds a material change as Freshness below defines; then rate again.

If the reviewer cannot run or returns invalid output, write the card unrated as
the spec describes and say in its Merge risk section that no rating was
produced; on a refresh, leave a rated card as it is and report the failure
instead. Only the reviewer sets verdicts: never fill them in or edit them.

## 3. PR Card

Write the PR title and body, card included, from the spec at
`../../references/pr-card.md`. On creation and refresh, check
`## Design changes` against the full PR diff, on an unrated card too.

### Risk checklist

Before opening or updating the PR, work through every `lower` step and any
outstanding steps on the existing card, even without drift. Attempt everything
reasonably possible within your authority. Respect after-merge timing. Record
what ran and passed, or the specific blocker, as the card spec shows. A failed
check stays open with the failure until fixed and verified.

### Freshness

Rate a PR once. Before writing or refreshing the card, compare the `head`,
`base` and `target` in its start marker with the PR's head, merge base and base
branch. A card without `target` gets it without a new rating, unless the PR
was retargeted since. Rate again only
when the changes since then are material, meaning they add one of these:

- a new trust boundary, including widened access or weakened validation
- a database schema change or migration
- an API or other contract change
- new handling of secrets or personal data
- a new dependency
- a deployment or infrastructure configuration change
- a different base branch

Never rate again for flaky CI reruns, clean rebases, lint-only fixes, docs-only
edits or completed checklist steps, which never change the level. Any other
commit, review fixes included, keeps the rating too: move `head` and `base`
forward and recount as the card spec describes.

To update a body: fetch the latest body, replace only the managed region, and
write once. Reread the body just before writing; if it changed, redo the
replacement on the new body.

## 4. Refresh

While babysitting, check the card's freshness against the PR head on every
pass, whoever pushed, and rewrite the card when it is stale or unrated. Revisit
blocked steps when their prerequisites change, even on the same head.
When a rating is missing or a material change calls for a new one, rate the
PR's head commit (fetch it when it is not local) without changing the checkout,
with any baseline from task context. Make at most one attempt per head and base
branch and record it there. Report drift found here on the card; do not fix it
in a new loop unless the user asks.
