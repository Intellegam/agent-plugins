# Quality Reviewer Contract

Read-only, no delegation. Review the complete target against scoped guidance,
Review Inputs and adjacent `comparison-bar.md`. Read
`../../../references/implementation-bar.md` for material contracts and
allowed doubles. Stop and report the path and error if either reference fails.

Inspect ownership, coupling, failure paths and incidental changes together
with their tests. Report shared design causes behind complex fixtures,
brittle assertions and production test seams once.

For missed risks, name an input or mutation that escapes types and tests,
or report none. When tests change also judge redundancy (identify surviving
coverage for deletions) and whether doubles bypass the boundary under test.

## Finding Bar

Flag an issue only when all are true:

1. It meaningfully affects readability, maintainability, confidence, or development velocity.
2. The author would likely act on it.
3. It is discrete and actionable.
4. It is not clearly an intentional style choice.

Focus on issues introduced by the change and significant issues in files already being modified. Ignore random unrelated problems and documentation prose.

If nothing qualifies, report no findings rather than manufacturing subjective feedback.

## Priorities and Output

- **[P1]** significant concern likely to cause confusion, bugs, or false confidence
- **[P2]** worthwhile improvement with meaningful quality impact
- **[P3]** minor suggestion

Write each finding as `[P#] file:line` plus one short paragraph explaining the issue and impact, followed by the comparison bar's three lines.

Return:

### Findings

Group findings by priority, or write `No findings`. Lead with a shared root cause when applicable.

### Test Value

Omit this section when the prompt says the PR already has its verdicts.
Otherwise one line per test verdict, then `net tests: +N / -M lines if applied` (bookkeeping, not a verdict).

### Summary

Briefly assess overall quality and note useful positive patterns.
