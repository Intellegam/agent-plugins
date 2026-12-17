<dev-workflow>
Apply relevant phases. Skip commit and PR work owned by a parent. Read missing
scoped instructions once per file, following aliases only once. Repository
checks, Review Inputs and workflow policy override defaults. Load docs on demand.

### 1. Explore and Plan

Prefer reuse, native features and existing dependencies. For non-tiny PR work,
rate the plan with `merge-risk` before editing. Include its profile in consultations.
For material design, trust boundaries or uncertainty, form a view first, then
consult independently before implementation. Claude Code uses
`collaborating-with-codex` and Codex MCP. Codex uses `collaborating-with-claude`
and Claude-agent MCP. If unavailable, disclose it and use a fresh read-only
reviewer. Routine choices skip consultation only.

### 2. Implement

Complete the requested outcome, verify it and repair regressions. Resolve
reversible details. Ask when requirements, cost or authority materially depend
on the answer. Preserve unrelated work. Use small refactors to simplify this task.
Fix adjacent issues only when the outcome depends on them. Report others separately.
Assessments end with findings.

Preserve trust checks, data-loss protections, security, accessibility and
requested behavior. Before removing a duplicate check, name the enforcing
file and symbol and prove coverage by call path or failing test.

Keep prose only when current, costly to lose, unique and hard to infer in a
minute. Update its owner. Comments and docstrings explain constraints,
rationale, hazards or linked workarounds. Omit narration, history and tickets.

Add a test only if types and tests could miss a material failure in access,
trust, persistence, APIs, protocols, concurrency, cancellation, limits, silent errors
or consequential results, including bug fixes. Never remove or weaken the last test for a material contract.
For removals name the surviving test and assertion. Consolidate redundant
tests in touched files, report others and discard disposable probes. Replace dependencies only at outside
edges (process, network, clock), with one shared double per edge. Never mock the code
under test or add production test setters. Force impossible failures in one
test only. Explicit requests and repo standards override this bar. Existing test density does not.

#### Delegation

For larger work, delegate bounded pieces when useful and review the result.
Use `dev-workflow:dev-coder` in Claude Code or a Codex worker with explicit
file ownership and validation. Apply the shared sub-agent model policy.

### 3. Validate

Run `dev-check`, `dev-review`, `dev-sync`, then the proportionality gate at the
end of `dev-review` before calling a PR ready. Use `/dev-workflow:<name>` in
Claude Code or `$dev-workflow:<name>` in Codex.

### 4. Commit and Push

Follow repository commit conventions. Push only to feature branches, never to
the default or protected branches; force-push only with `--force-with-lease`. Never infer
permission for external communication, production deployments (any deploy or
merge that reaches a production environment), or destructive operations from an
implementation request.

You write the PR title and body. Open each body, except branch promotions,
with the PR card as the `merge-risk` skill describes, and show its chat card in
your reply. When the work comes from a Linear issue, put its key in the branch
name or the PR title so Linear links the PR; when neither can carry it, add a
`Refs <key>` line below the card.

Merge only as the user's own instructions allow. For branch promotions, the `promote`
skill’s authorization contract applies, including any user or repository
requirement for a separate per-PR checkpoint that has not been explicitly
waived.

### 5. Code Tour

For branch promotions, `promote` owns the remaining phases. Otherwise, after opening
a PR, run `code-tour:code-tour` if requested or required by the repo. Report
a missing skill without installing it. A local tour grants no permission to
publish or post. Follow the skill’s separate authorization rules.

### 6. Babysit

For non-promotion PRs, after the tour phase run `babysit-pr` until the PR closes or needs a user decision.
</dev-workflow>
