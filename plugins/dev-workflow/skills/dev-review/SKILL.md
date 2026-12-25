---
name: dev-review
description: Review code and tests on request or before push or PR.
---

# Code Review

During validation of an authorized implementation, fix verified issues directly. For review-only requests, report findings without editing; the fix actions below apply only within an authorized implementation.

## Choose the Review Target Once

Choose one target and pass the identical complete target to every reviewer:
uncommitted work (staged, unstaged and untracked), the merge-base diff against
the resolved base branch, or one named commit. For work that will become a PR,
use the complete prospective PR diff: the base branch diff plus any uncommitted
and untracked files.

Inventory untracked files explicitly. Do not mutate the index merely to expose them. Paste their content into Claude reviewer prompts when practical; for Codex reviewers, name the paths and require direct inspection.

Prepare only:

- **Goal**: one sentence describing the intended outcome
- **Constraints**: hard requirements
- **Target**: target type/ref, complete changed-file list, diff or inspection instructions, and untracked paths
- **Review Inputs**: standards/documentation paths from repository guidance
- **Sibling paths**: the closest existing code paths you know for what the change does, as a codebase fact; reviewers may find closer ones
- **Proof**: what was run to verify the change, at which revision, with the observed result and links, including temporary tests since deleted; state results only, no conclusions

Do not include solution rationale, rejected alternatives, or the author's expected findings. Preserve independent judgment.

## Size Ledger

For work that will become a PR, record added and removed lines per kind when
review starts and again at the final head: for each PR and, in a
stack, for the combined diff from the stack's base. Keep the first record in
task context with the merge-risk baseline until the PR closes.

Each file belongs to the first kind that matches:

1. **generated**: lockfiles, generated code and snapshots, vendored files
2. **tests**: tests, fixtures, test harnesses and helpers
3. **docs**: documentation; agent instructions that define behavior, such as
   skills and prompts, are source
4. **source**: everything else

Count with `git diff --numstat -z -M <merge-base> <head>`; for an uncommitted
target, leave out `<head>` and count each untracked file's lines as added. A
kind's growth is its added lines at the final head minus those in the first
record, as a share of the first record.

## Scale to Risk

The merge-risk level sets the review budget when the work has one: a high-risk
plan's baseline, or the diff rating once it exists. Until then the tier chosen
by `dev-check`, or chosen now, stands in. The tier always sets `dev-check`'s
scope.

| Level (tier) | Initial reviewers | Fresh final gates |
| --- | --- | --- |
| **low** (tiny) | 1: broad correctness, plus quality when tests or material contracts change | at most one, only when a blocking fix changed behavior |
| **typical** (normal) | 2–3: broad correctness plus 1–2 relevant specialists; a rated level takes the low end | at most one, only when review produced blocking fixes |
| **high**, **very_high** (high-risk) | 5: broad correctness plus four independent risk-focused specialists | at least one, at most two |

- A prose-only tiny change that alters no material contract skips the panel,
  since `dev-sync` reviews prose. Every other panel includes the broad review.
- Work that `dev-check` rated high-risk for auth, data migrations or public
  APIs keeps the high-risk panel whatever its level.
- When the diff rating calls for a bigger panel than the one that ran, with or
  without a plan, run only the added slots before the final gate.

Choose specialists from structural-and-lean, quality, applicable repository-specific reviewers (first when their declared trigger matches), and the change's own risks. High-risk work includes both structural-and-lean and quality unless a stronger repository-specific risk displaces one. Focus directs attention; every reviewer examines the complete target.

Whenever the target adds, changes, or removes tests, or changes a material contract without touching tests, include the quality reviewer at every tier for its test-value verdicts; it cannot be displaced then. Once the PR has its verdicts, tests alone no longer require this reviewer.

## Merge Risk

When the change will be published as a PR, run the `merge-risk` skill's diff
mode on the same target after the initial panel's fixes are in, before the final
gate; it does not count toward the panel. That skill governs re-rating, drift
and the risk checklist. Only its reviewer receives the plan's baseline profile.

## Internal Reviewer Contracts

The contracts are `structural-lean-reviewer.md`, `quality-reviewer.md` and the
fallback `correctness-reviewer.md` in this skill's `references/`. Beside them,
`comparison-bar.md` is the parity bar for every code reviewer in the panel and
final gates except structural-and-lean. The correctness and quality contracts
load it; paste its content into every other one's prompt (Codex
sessions, `$review-agent`, repository-specific reviewers).

Resolve their absolute paths. Every delegated specialist must read its complete contract before reviewing and fail closed: if it cannot be read, stop and report the path/error instead of performing a generic review.

## Host Adapters

Read and apply the shared sub-agent model policy at
`../../references/sub-agent-model-policy.md` to every review sub-agent launch.

### Claude Code

- Launch the plugin's thin `dev-structural-lean-reviewer` and `dev-quality-reviewer` agents when those focuses are selected; their wrappers load the canonical references through `${CLAUDE_PLUGIN_ROOT}`.
- Launch applicable project custom reviewers declared by repository guidance.
- Use independent Codex sessions, started as `collaborating-with-codex` describes, for broad correctness or additional Codex-focused perspectives. Put the exact target-inspection instructions, goal, constraints, Review Inputs, sibling paths, the comparison bar, untracked paths, and focus in the prompt, and do not use review modes with a preset target (uncommitted, base, commit), which may silently ignore it. If Codex is unavailable, state the fallback and give the required broad review and each focused slot without a plugin agent (such as security or observability) its own fresh `dev-correctness-reviewer`, with the focus in its prompt.
- Paste the actual diff into Claude reviewer prompts because the read-only agents may not have shell access. For very large targets, include the complete file list/stat plus risky hunks and require direct reads of every remaining changed file.

### Codex

- Use `spawn_agent` for the initial fan-out. Keep reviewers read-only and tell them not to delegate.
- For broad correctness reviews, explicitly require the built-in `$review-agent` contract. Give the exact uncommitted/base/commit target, Review Inputs, sibling paths, the comparison bar, and untracked paths.
- For structural-and-lean and quality specialists, pass the resolved absolute internal-reference path and require fail-closed loading before inspection.
- Launch applicable project `.codex/agents/*.toml` reviewers by their declared names. Those wrappers must load their one canonical repository contract.
- Let reviewers inspect the shared checkout directly; do not paste the full diff unless filesystem access is unavailable.

If a named mechanism is unavailable on the current host, use its closest read-only delegation mechanism while preserving the same contract, target, and independence. Report the fallback rather than implying a reviewer participated.

## Collect, Verify, and Classify

Reviewer findings are hypotheses. Before fixing a behavioral claim, prove or disprove it through code tracing, a reproducing snippet, or a targeted test.

| Class | Meaning | Action |
| --- | --- | --- |
| **already-addressed** | Existing code/test already covers it | Note and skip |
| **false-alarm** | Claim does not match verified behavior | Skip |
| **real-fix** | Defect that blocks under the bar below | Fix directly; add a regression test only when it passes the repository's testing standards, or the workflow's test bar when it declares none |
| **accepted-limit** | Real defect whose fix the comparison bar does not require | Leave the code; report the limit and the remedy's cost |
| **optional** | Advisory under the bar below, or a subjective trade-off | Leave the code; report it as optional |

Verify `beyond-parity` tags and sibling and cost claims like any other claim.

Before fixing or reviewing further, inspect findings as a set. If several cluster around the same abstraction, data flow, or repeatedly patched area, stop patch stacking: name the root cause, evaluate a structural fix, and prefer deletion/refactoring when tests already pass.

### Blocking Bar

The merge-risk level decides which verified findings block the PR.

- **low, typical**: P0 and P1 correctness or security findings, and a P2 only
  with a concrete input or state that a test, a reproducer or a traced path
  proves to fail and that is reachable today: through current callers, tests,
  configuration, external input or a runtime failure, or because a requirement
  names it. A state that needs future code or an unused setting is advisory,
  including a gap in a new lint rule that no current code hits. Quality and
  structural findings are advisory at any priority; one that proves such a
  failure is judged as a correctness finding.
- **high**, **very_high**: every verified defect.

Everything else is advisory: it needs no fix, final gate or user decision. When
the diff rating comes back higher than assumed, judge the advisory findings
again under its bar.

### Test-Value Verdicts

Get the quality contract's test-value verdicts at most once per PR and keep
them in task context. Once the PR is open, note the verdicts and any
question asked below its card, so a new session reuses them. Act on them
yourself. Apply delete and merge verdicts on added tests before the PR is
called ready, or name the material failure that only the kept test catches.
Later passes reuse them, and tests
changed since get a self-check against the same contract. Where repository
guidance, such as a `writing-tests` skill, requires the user to decide about
tests, put every open test decision into one question per PR. Apply the answer
to the rest of the PR; without one, keep the tests as they are, report the open
decision and do not ask again.

## Bounded Re-Review

Do not rerun the full panel after every fix.

1. Send a bounded follow-up to the reviewer that found a fixed issue and ask it to verify only the affected changed files plus its prior finding. In Codex, use `followup_task` when available.
2. After all fixes, when the budget above calls for a final gate, run a **fresh broad correctness review** of the complete updated target: a new Codex session on Claude Code, falling back explicitly to `dev-correctness-reviewer` when Codex is unavailable, or a fresh sub-agent with `$review-agent` on Codex.
3. Allow at most the budget's fresh final gates after the initial panel; targeted follow-ups do not count toward this ceiling. Stop earlier when a final review has no blocking findings; its advisory findings are reported as optional. If the last allowed gate still has blocking findings, or its fixes would need another gate, stop and present the residual findings and root-cause concern to the user.

## Report and Continue

Report fixes, open decisions, root-cause concerns, reviewers and fallbacks, and the final gate's result. Continue to `dev-sync`, then the Proportionality Gate, unless the user requested review only.

## Proportionality Gate

After `dev-sync` and before a PR is called ready, make one subtraction pass
over each PR's final diff and, for a stack, over the combined diff. Its cuts do
not reopen the review loop.

- **Who**: a self-check against the structural-and-lean contract's Pass 2.
  Launch an independent structural-and-lean reviewer, as Host Adapters
  describe, for a stack's combined diff, attributing each finding to its PR,
  and for a non-tiny PR whose source or tests grew more than about 20% during
  review.
- **Test value**: when the final diff adds, changes or removes tests, apply
  Test-Value Verdicts, getting them now if no reviewer gave them. Fill a
  missed-risk gap only under the `real-fix` test rule above.
- **Act**: cut each concrete excess or justify keeping it in one line, fix
  prose the cuts make false, and rerun the checks the cuts affect. A cut to
  trust-boundary or security code gets a bounded follow-up from the final-gate
  reviewer. When a cut changes behavior on an open PR, refresh its card under
  the `merge-risk` skill's Freshness rule.
- **Design changes**: check the draft or open PR's `## Design changes` against
  the final diff using `../../references/pr-card.md`. Flag missing decisions
  and unsupported claims, including an inaccurate “None” line.
- **Size**: record the final ledger. When test lines exceed source lines, or
  source or tests grew more than about 20% during review, explain each kind's
  size in one sentence and justify each added test by the failure only it
  detects.

Report the cuts with the lines they removed, what was kept and why, both ledger
records, and the explanations the size rule asked for.
