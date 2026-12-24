# Implementation

Repository testing standards and explicit requests override this default.
Skip new tests unless types and existing coverage could miss a material
failure in access, trust, persistence, APIs, protocols, concurrency,
cancellation, limits, silent errors or consequential results. Include bug
fixes. Never weaken the last test for a material contract. For each deletion
name the surviving test and assertion or explain why no material contract
applies. Consolidate redundant tests in touched files and report others.
Discard scratch probes.

Use one shared double per outside edge (process, network, clock). Never mock
the code under test or add production test setters. Force failures real state
cannot produce for one test only.

Before removing a duplicate safeguard, identify the enforcing file and symbol
and demonstrate coverage by call path or a test that fails without it.
Preserve data-loss protections, security, accessibility and requested behavior.
