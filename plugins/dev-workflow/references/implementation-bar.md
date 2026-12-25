# Implementation

Repository testing standards and explicit requests override this default.
Prove every change with existing tests, a reproduction or a temporary test and
report what it showed. For a bug fix, show the failure before the fix and its
absence after. Keeping the proof as a permanent test is optional.

Keep a new test only when types and existing coverage would miss a failure that
is material or likely to return. Material failures concern access, private
data, persistence, uncertain writes, external protocols and APIs, untrusted
input, concurrency, cancellation, resource limits, silent errors and wrong
results that people or other systems act on. Prefer an assertion or table row
in an existing test.

Before removing or weakening the last test for a material failure, name the
surviving assertion and show that it catches the failure. Other tests can go
with a one-line reason. Consolidate redundant tests in touched files and report
others. Delete temporary tests before merge.

Use one shared double per outside edge (process, network, clock). Never mock
the code under test or add production test setters. Force failures real state
cannot produce for one test only.

Before removing a duplicate safeguard, identify the enforcing file and symbol
and demonstrate coverage by call path or a test that fails without it.
Preserve data-loss protections, security, accessibility and requested behavior.
