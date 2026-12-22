---
name: babysit-pr
description: Triage CI, reviews and comments after opening or updating a PR (after any tour), or on request, until the PR closes or needs a user decision.
---

# Babysit PR

Requires authenticated `gh` and Python 3.

## Load the host adapter

Resolve this skill's announced base directory, then read exactly one adapter
completely before acting:

- Claude Code: `references/claude-code.md`
- OpenAI Codex: `references/codex.md`

The adapter defines only how this host owns the waiter and attributes replies.
This file is the sole source of behavioral policy. If the host cannot be
identified or the adapter cannot be read, stop and report the problem; do not
guess or silently fall back.

Read every applicable `AGENTS.md` and `CLAUDE.md`. Use triage notes from
whichever guidance file defines the **Dev Workflow Plugin** section.

## Process

### 1. Establish scope, arm, then fetch

Resolve the current PR and verify all of these before mutating anything:

```bash
pr=$(gh pr view --json number -q .number)
gh pr view "$pr" --json author,isCrossRepository,headRefName,baseRefName
gh api user --jq .login
```

- Stop on an author mismatch unless the user explicitly authorized this PR.
- Cross-repository PRs are unsupported because the scripts resolve the current
  repository. Stop if `isCrossRepository` is true.
- Never push to the base branch. Fixes go only to the PR head branch.

**Arm first, fetch second.** Start the retained one-shot waiter exactly as the
host adapter specifies:

```bash
cd <repo-root> && python3 "<skill-base>/scripts/await_pr_event.py" "$pr"
```

Retain its task/process handle. An untracked background process is not a
waiter. A non-zero exit means monitoring failed, never that the PR is quiet.
Wait until the process emits `armed` before fetching PR state; this confirms
its baseline exists and closes the launch-versus-fetch race.
Keep exactly one waiter. Before replacing an armed waiter—for example directly
after a push—terminate it through the host adapter unless its event has already
been consumed, then arm the replacement before fetching again.
If the waiter cannot be armed or its handle retained, stop and report that
event-driven monitoring is unavailable; do not substitute in-turn polling.

After arming, fetch all current state:

```bash
python3 "<skill-base>/scripts/fetch_open_threads.py" "$pr"
gh pr checks "$pr"
gh pr view "$pr" --json state,mergeable,mergeStateStatus,reviewDecision,latestReviews,comments,reactionGroups,headRefOid,isDraft
```

While this pass's `isDraft` is true, only refresh the card and run step 3,
committing and pushing its fixes under step 2's commit and push rules, then
return to the waiter. Leave feedback unclassified and unanswered and do not
assess readiness until the PR is marked ready.

The waiter first emits `armed`, then emits one terminal event and exits:

- `review-activity` — reviews changed
- `review-thread-activity` — inline review-thread replies or resolution changed
- `conversation-activity` — top-level PR comments changed
- `reaction` — PR reactions changed; Codex may use 👍 as an all-clear
- `new-head` — a commit was pushed
- `ci-failure` — a check entered a failing bucket
- `ci-concluded` — all checks concluded
- `merge-state` — mergeability, review-decision or draft state changed
- `pr-closed` — merged or closed
- `quiet` — no event for 30 minutes; reassess, but do not treat silence as approval

Every event except `pr-closed` re-enters this step: re-arm first, then fetch and
triage. On `pr-closed`, stop the waiter and report the final state.

When the PR body has a PR card, refresh it on each pass as the `merge-risk`
skill's Refresh step describes, including newly unblocked risk checks.

### 2. Verify and classify findings

Findings, automated or human, are hypotheses: read the cited code, verify
each with the methods in `dev-review`'s Collect, Verify, and Classify section,
then take only the matching action below. If you can neither prove nor disprove
one, leave the code unchanged and report it as unverified.

| Class | Meaning | Action |
| --- | --- | --- |
| `already-addressed` | A prior commit fixed a stale claim | Reply with commit/test evidence |
| `false-alarm` | The claim does not match reality | Reply with empirical disproof |
| `real-fix` | Bug that blocks under `dev-review`'s Blocking Bar | Fix and verify (a test only under the material-contract bar); batch with other fixes; push once; reply with evidence |
| `optional` | Advisory under that bar, or a style-only suggestion | Leave the code; reply that it is optional and why |
| `judgment-call` | Product tradeoff that fixing a blocking finding depends on, or a question only the user can answer | Ask the user; keep thread open; stop until decided |

Use the PR card's level for the bar; `dev-review` says how to treat an unrated
one, which includes a card whose rating misses a material change. When a new
rating raises the level, judge earlier `optional` findings again, including
resolved threads (`fetch_open_threads.py --all`).

Batch fixes into one commit and one push per pass so reviewers rerun
once against the combined change. Before that push, run `dev-check` on the
fixes; a fix that changes behavior also gets one fresh read-only correctness
review of the fix. Immediately replace the waiter after pushing
and before fetching the new head's state.

When `mergeStateStatus` is `DIRTY`, merge the base branch into the PR branch,
resolve the conflict, run `dev-check`, and push. Stop for the user only when
the resolution is a product decision.

Immediately before every commit and push, refetch the PR head/base names and
verify that local `HEAD` is attached to the PR head branch, is not the base
branch, and still tracks a remote for this repository. Stop on any mismatch.
Push explicitly to the verified remote and ref, for example
`git push "$remote" "HEAD:refs/heads/$head"`; never rely on an implicit push
destination during a long-lived task.

### 3. Diagnose CI before retrying

On a PR ready for review, handle feedback first. If a fix commit is needed,
push it instead of wasting a rerun on the old SHA.

For each failing GitHub Actions job, inspect job-level logs even while sibling
jobs still run: save `gh api repos/{owner}/{repo}/actions/jobs/<job-id>/logs` to
a file. If they are unavailable, use `gh run view <run-id> --log-failed` after
the run concludes. For non-GitHub providers, inspect the check's details URL and
report what is observable.

Classify each failure:

- `our-bug` — caused by this change: fix and verify; ask the user before a
  product decision.
- `flaky` — intermittent test or unrelated transient infrastructure: rerun.
- `external-dep` — transient dependency outside the PR: report and monitor.
- `infra` — credentials, configuration, or runner problem: report to the user.

Retry likely flaky failures at most three times per head SHA. Reset the budget
only when the head SHA changes. Preserve the count in task context and, after a
handoff or uncertain continuity, inspect workflow attempts before rerunning so
the budget cannot silently reset.

Before rerunning, inspect the workflow and dependent jobs. A job or dependency
that deploys to production, publishes, or otherwise mutates a production system
requires user approval. If the third retry still fails, stop as a
user-help-required blocker and report all attempts and evidence; do not re-arm
into an endless quiet loop.

### 4. Reply automatically; resolve deliberately

For every finding with a verified, clear disposition, reply automatically. Do
not ask for separate approval merely because the author is human. Prefix the
reply exactly as required by the host adapter and cite a commit SHA, test name,
reproducer, or counterexample.

```bash
python3 "<skill-base>/scripts/reply_and_resolve.py" "$THREAD_ID" "<attributed evidence-backed reply>"
```

For a top-level conversation comment or a review summary with no thread, post
the attributed disposition with `gh pr comment` instead.

- Bot-authored thread: reply and resolve.
- Human-authored thread: reply using `--no-resolve`; leave resolution to the
  maintainer.
- `judgment-call`: do not post a substantive answer before the user decides.
  Then reply with the resulting disposition under the same rules.

Before posting, check the existing thread or conversation so a resumed task
does not duplicate a reply that already landed.

If the same finding reappears after a reply, escalate to the user rather than
repeating the same response.

### 5. Assess all feedback and readiness

Inline review threads are only one feedback surface. On every pass inspect:

1. Open review threads from `fetch_open_threads.py`.
2. Latest review bodies, including `COMMENT` and `REQUEST_CHANGES` summaries.
3. Top-level conversation comments. Read all on the first pass; on later passes
   still ensure no older actionable comment was missed.
4. Reactions. Before treating 👍 as Codex's all-clear, query all reactions and
   confirm the review bot reacted with `+1` after the latest push:

   ```bash
   gh api --paginate "repos/{owner}/{repo}/issues/$pr/reactions?per_page=100" --jq '.[] | {content, created_at, login: .user.login}'
   ```

For the current head, report the external reviewer's state as one of:

- `reviewed-clean` or `reacted 👍`
- `findings`
- `not observed`: no response yet
- `unavailable`: it posted a usage-limit notice or a failed review summary, or
  stayed silent through a `quiet` event
- `none configured`

Only the first is a clean review. Silence, `quiet`, a usage-limit notice and a
failed summary are not, whatever finding flags the summary carries.

#### When the external reviewer is unavailable

1. Do not wait for it or reply to its notice. Post `@codex review` at most once
   per PR, only for silence, and never after a usage-limit notice unless the
   user asks.
2. Get one local broad correctness review of the complete PR diff, launched as
   `dev-review`'s Host Adapters and final gate describe: Codex first, then the
   stated fallback. When `dev-review` or an earlier pass already ran
   one, review only behavior changes in the current PR diff that no such review
   covered; skip it when there are none. Look for earlier reviews in task
   context, the PR body and its comments; one that does not say it was a broad
   correctness review does not count.
3. Classify its findings under section 2, record it once in a PR comment, and
   report the state as `unavailable, reviewed locally by <reviewer> at <SHA>`.
   With no blocking findings open, that satisfies the review condition here and
   in merge instructions, unless they or branch protection require the external
   review itself.
4. If no local review can run, or the external review itself is required, report
   `unavailable, not reviewed` or `unavailable, required` and stop for the user's
   decision.

A PR is a clean milestone only when:

- no blocking feedback remains unfixed, every finding has its reply, and no user
  decision is pending;
- the external reviewer's state is `reviewed-clean`, `reacted 👍`, `findings`,
  `none configured` or `unavailable, reviewed locally`;
- CI is successful, or the user explicitly accepted a non-blocking failure;
- `mergeable` is positively `MERGEABLE`, `mergeStateStatus` has no blocking
  state, and `reviewDecision` has no blocking review. `UNKNOWN` is not clean.

Being clean and mergeable is progress, not a stop condition while the PR
remains open, and not permission to merge unless the user's own instructions
allow it. Report the milestone with the PR's chat card and re-arm.

If the repository has no CI checks, the empty check set satisfies the CI gate,
but report `no checks configured` rather than claiming a successful check run.

### 6. Continue until terminal

Keep the skill active using the host adapter. Stop only when:

- the PR is merged or closed;
- a judgment call, infrastructure problem, missing review, or other blocker
  requires user help;
- the user explicitly asks to stop.

When stopping, terminate the retained waiter as specified by the host adapter.
Open the report with the PR's chat card (`../../references/pr-card.md`), then
report findings by class, commits pushed, replies made, unresolved threads and
why, CI, mergeability/review decision, and reviewer status for the current SHA.
