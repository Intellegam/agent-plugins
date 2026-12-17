<dev-workflow>
Apply relevant phases. Skip commit and PR work owned by a parent. Repository checks,
Review Inputs and workflow policy override defaults. Load missing scoped
guidance once per canonical file.

### 1. Explore and Plan

Rate a PR plan with `merge-risk` before editing only when the work is in
`dev-check`'s high-risk tier. Include the profile when consulting. For material
design choices, trust boundaries or uncertainty, form a view then consult independently before implementation. Claude Code uses
`collaborating-with-codex`; Codex uses `collaborating-with-claude`. Disclose outages and use a fresh read-only reviewer.

### 2. Implement

Ask when requirements, cost or authority materially depend on the answer.
Preserve unrelated work. Assessments end with findings. Fix adjacent issues only when necessary for
the requested outcome. Apply repo testing and documentation standards. Before
implementing, read `${CLAUDE_PLUGIN_ROOT}/references/implementation-bar.md`.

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
with the `merge-risk` PR card, including `## Design changes` before Touches.
Before opening or updating the PR, work through the card's risk checklist and
record evidence or blockers. Show its chat card in your reply. For Linear
work, put the issue key in the branch name or PR title so Linear links the PR.
If neither can carry it, add a `Refs <key>` line below the card.

Merge only as the user's own instructions allow. For branch promotions, the `promote`
skill’s authorization contract applies, including any user or repository
requirement for a separate per-PR checkpoint that has not been explicitly
waived. A reviewer's silence or usage-limit notice is not a clean review;
`babysit-pr` defines the fallback.

### 5. Code Tour

For branch promotions, `promote` owns the remaining phases. Otherwise, after opening
a PR, run `code-tour:code-tour` if requested or required by the repo. Report
a missing skill without installing it. A local tour grants no permission to
publish or post. Follow the skill’s separate authorization rules. A request to
publish a Code Tour to the PR chooses native artifact delivery for that PR.
Pass that intent to the skill and use its GitHub publishing path after build
and verification. Keep the artifact current during babysitting when the user
has asked for refreshes on that PR. Skip generation when GitHub already lists
the requested kind of Code Tour for the current PR head, unless the user asks
to rebuild it. Keep publication optional so a build or GitHub error does not
hold up the PR.

### 6. Babysit

For non-promotion PRs, after the tour phase run `babysit-pr` until the PR closes or needs a user decision.
</dev-workflow>
