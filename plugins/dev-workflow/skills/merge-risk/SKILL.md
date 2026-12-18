---
name: merge-risk
description: Rate PR plans and diffs. Write and refresh PR cards.
---

# Merge Risk

An independent reviewer rates merge risk twice: once on the plan, before code
exists, and once on the diff. The first rating becomes the baseline; the second
shows whether the work got riskier than planned. The result opens the PR body as
the PR card.

Use it for every PR except branch promotions, which carry already-reviewed
work. Tiny changes skip plan mode but still get a diff rating and a card.

## Reviewer

The canonical contract is `references/merge-risk-reviewer.md`. Read the shared
sub-agent model policy at `../../references/sub-agent-model-policy.md` before
launching it.

- **Claude Code**: launch the `dev-merge-risk-reviewer` agent and pass the
  target as `dev-review`'s Claude Code adapter does: it has no shell.
- **Codex**: `spawn_agent` a read-only worker with an explicit permitted model;
  pass the resolved absolute contract path and the exact diff target, and
  require fail-closed loading. Tell it not to delegate.

Use a fresh reviewer for each rating. Give it the mode, the goal, and the task
source (issue, report, or request text). It never receives the author's
argument that the change is safe, the proportionality gate's output or the size
ledger. It cannot fetch CI itself: include check results for the assessed
commit, when any exist. Its rating is a hand-off to
you, never stored as data in the PR.

## 1. Plan Mode

After drafting a plan and before implementing, run the reviewer in plan mode
with the plan text. This rating is separate from the optional plan
consultation; skip it when a parent agent owns the PR. Weigh any safer approach
it names where that costs little, and include its profile in any plan
consultation. The profile you implement against is the baseline; keep it in
task context, across compaction and handoff, until the PR closes.

## 2. Diff Mode

Give the reviewer the same complete target the review panel gets, diffed
against the merge base, with the baseline; nothing needs to be committed yet.
Handle drift within the review budget: lower a drifted item, or
keep it with a one-line reason for the card's drift table. A better design can
justify more risk.

The card names commits. When the change is committed, record that commit as
`head` and the merge base as `base` if the committed diff equals the rated one
or differs only as Freshness below allows; otherwise rate again.

If the reviewer cannot run or returns invalid output, write the card unrated as
the spec describes and say in its Merge risk section that no rating was
produced; on a refresh, leave a rated card as it is and report the failure
instead. Never fill in verdicts yourself.

Only the reviewer sets verdicts; never edit its rows to look better.

## 3. PR Card

The main agent writes the PR title and body, card included, from the spec at
`../../references/pr-card.md`; the reviewer supplies only the rating. Write the
card when opening the PR. On creation and refresh, check `## Design changes`
against the full PR diff and put it immediately before Touches. Include it
even on an unrated card without Touches.

### Risk checklist

Before opening or updating the PR, work through every `lower` step and any
outstanding steps on the existing card, even without drift. Attempt everything
reasonably possible within your authority. Respect after-merge timing. Record
what ran and passed, or the specific blocker, as the card spec shows. A failed
check stays open with the failure until fixed and verified.

If completed steps materially lower risk, give the new evidence to a fresh
diff reviewer before publishing. Use its rating throughout the card and Linear
block. Work through any new steps too. Reuse valid evidence and never request
another rating for the same results.

### Freshness

Before writing or refreshing the card, compare the assessed `head`
and `base` (recorded in the card's start marker) with the PR's head and merge
base. A new merge base from retargeting
or a base merge that changes the diff needs a new rating. If any commit since
the assessed head changes behavior (review fixes included), rerun diff mode
first. Only when the commits since change no behavior (docs, comments, a clean
rebase) and the rating's areas still cover every changed file may the writer
move `head` and `base` forward without a new rating.
When CI fails on the assessed head, rate it again once, with the failure among
the check results, and note in task context that this head was re-rated.

To update a body: fetch the latest body, replace only the managed region, and
write once. Reread the body just before writing; if it changed, redo the
replacement on the new body.

## 4. Refresh

While babysitting, check the card's freshness against the PR head on every
pass, whoever pushed, and rewrite the card when it is stale, unrated, or CI
failed on its head as Freshness describes. Revisit blocked steps when their
prerequisites change and update the checklist even on the same head. Record
one rating attempt per head and merge base in task context, except for the
one CI re-rating and new material checklist evidence above.
Rate the PR's head commit (fetch it when it is not local) without changing
the checkout, with the baseline from task context.
Without that baseline (a new session, or work that skipped plan
mode), rate without one. Drift found here is reported on the
card, not fixed in a new loop, unless the user asks.
