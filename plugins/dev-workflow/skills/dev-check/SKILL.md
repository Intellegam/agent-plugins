---
name: dev-check
description: Run repo checks before commit or on request.
---

# Pre-Commit Checks

Use the nearest applicable repo instructions. If checks are missing, report
the gap and point to `dev-workflow:setup`. Repair only regressions introduced
by this change and rerun affected checks.

## Scale to the Change

Pick a tier before running anything, and state which one you picked:

| Tier          | Typical change                                              | Check scope                                                          |
| ------------- | ----------------------------------------------------------- | -------------------------------------------------------------------- |
| **tiny**      | Typo, doc-only, comment, config one-liner                   | Format/lint on changed files; typecheck/tests only if plausibly affected |
| **normal**    | Default for code changes                                    | All Required Checks at their declared scope + matching Situational Checks |
| **high-risk** | Auth, data migrations, public APIs, large multi-file change | Same as normal, but lean toward running Situational Checks when in doubt |

When in doubt, go one tier up. A merge-risk level changes the review budget in
`dev-review`, not this check scope.

Use check-only equivalents from CLI help for commands that write files.
Keep the declared scope, defaulting to repository-wide. Apply repairs only to
task-owned files. Report blockers and unrelated failures.

## Drift Guard

Check CI workflows and manifest tasks. If CI gates a check that repository guidance does not list:

- **Run it** when it's clearly a safe local command (a lint/typecheck/test-style script)
- **Flag it** when it's ambiguous, secrets-dependent, or CI-only

Either way, report the declared checks as **stale** — visibly, before any commit/PR — and recommend updating the section (via `dev-workflow:dev-sync` or `dev-workflow:setup`).

## Output

Summarize checks actually run and what was fixed. Distinguish passed, failed,
and skipped or blocked checks; report drift and unrelated failures explicitly.

## Next Step

When all checks pass, continue to `dev-review` unless the user asked for checks only. State the transition and proceed.
