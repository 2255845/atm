# PROMPT_CODEX_FINAL_REVIEW_STEP_3_R66.md

## Objective

Perform the final independent review of ATM prototype Step 3 implementation R66. This is a review-only task. Do not modify source code, tests, documentation or any existing report.

## Exact review target

- Repository: 2255845/atm
- Feature branch: prototype/step3-real-cli
- Exact implementation commit: be00e8aedf33972d0187fbffb37653a51eed3394
- Accepted Step 2 baseline: 7ec28ed5350355cc4b348606feaf2a50edb73ae6
- Review branch: review/step3-r67 (created from the exact implementation commit above)
- R65 findings: https://github.com/2255845/atm/blob/review/step3-r65/r65.md
- R66 implementation report: https://github.com/2255845/atm/blob/prototype/step3-real-cli/r66.md
- R65 fix task: https://github.com/2255845/atm/blob/prototype/step3-real-cli/PROMPT_CLAUDE_FIX_STEP_3_R65.md

First read the repository root README.md (team regulation), prototype/README.md, R65 report, R66 report, and all applicable project instruction files. Do not access _AI_TEAM, secrets, credentials, profiles, personal files or unrelated projects. If any instruction conflict affects this review, report it.

## Review scope

Independently inspect the complete diff from the accepted baseline to the exact R66 implementation commit. Verify the actual source and tests; do not rely on Claude's report.

Recheck all six R65 findings:

1. R65-01: duplicate JSON keys at every depth, malformed/truncated records, strict Claude fields and contradictions, quota evidence preservation, Codex duplicate-key handling.
2. R65-02: fresh quota checks at both process gates; race between publishing a block and the final handoff; correct cross-thread/process serialization.
3. R65-03: exhaustion durability under rejected output + cancellation + account-file persistence failure; restart on the same DB and a second DB; preserve cancellation and a durable blocking journal record; distinguish what is and is not guaranteed.
4. R65-04: global event-history validation, prohibition of real Codex even with injected adapters or forged events, no starts after unresolved exhaustion/requeue, ticket expiry at actual handoff, Step 2 compatibility.
5. R65-05: short writes and incomplete prompt delivery must never be treated as success.
6. R65-06: safe sandbox cleanup on earliest identity/lstat failures and replacement races.

Also independently inspect:
- Account-wide exhausted-state storage, missing/corrupt/unwritable record behavior and crash/power-loss gaps.
- Windows mutex acquisition/release, abandoned mutex handling and cross-process races.
- Suspended process creation, Job Object assignment, resume, cancellation, timeout, pipe/thread cleanup and failure paths.
- Path/reparse-point checks and TOCTOU limitations. Do not call path checks an OS security boundary.
- Secret handling, logs, exception text and output limits.
- GUI/controller reachability and every possible route to a real launch.
- Whether the tests genuinely exercise the claimed failure modes, and whether any existing tests were weakened or removed.
- Changes to Step 1 core/schema/state machine or Step 2 semantics.

## Required test work

This is the owner's final review slot under the repository root README review limit. Be especially rigorous and avoid speculative style-only findings.

If this environment is Windows and Python 3.14 and 3.15 are already installed, run the full suite and Step 3 suite with warnings treated as errors, using the documented commands from prototype/. Report exact interpreter versions and counts.

If this environment is not Windows, or those Python versions are unavailable, do not install anything or change the environment. Run only safe tests that are meaningful here and explicitly report the missing Windows verification. Do not claim skipped Windows tests passed.

Use fake executables/process fixtures and disposable synthetic databases only. Never invoke Claude Code or Codex CLI, including version/help commands.

## Absolute safety boundaries

- Real execution must remain disabled: process.REAL_LAUNCHES_AVAILABLE = False.
- Do not add, remove or alter any launch-enabling switch.
- Do not invoke either real CLI.
- Do not inspect credentials, authentication stores, provider profiles or personal files.
- No network/API calls, package installations, OS/WSL/Python/PATH/settings changes.
- No production/customer data, _AI_TEAM, sibling projects or arbitrary paths.
- Do not change source code, tests, README files or other project files.
- Do not merge, create a PR, force-push, modify main or alter the feature branch.

## Report procedure

Create only an English report named r67.md on review/step3-r67. Commit the report in a report-only commit, leaving all implementation files untouched. Include:

- Exact reviewed implementation SHA and accepted baseline.
- Final verdict using the repository's defined vocabulary: APPROVED, APPROVED WITH NOTES, CHANGES REQUIRED, or REJECTED. Do not use undefined verdict labels.
- Each R65 finding disposition with source/test evidence.
- Any newly discovered findings, severity and reproducible evidence.
- Exact tests run, versions, counts, skips and environment limitations.
- Explicit distinction between verified guarantees and assumptions/known limitations.
- Confirmation that no real CLI was invoked and real execution remains disabled.
- Confirmation that the review branch contains only the report commit relative to the implementation commit.

Do not suggest or perform another fix cycle. The repository's permitted review/fix-cycle limits are exhausted after this final review. If defects remain, describe them precisely and stop for the owner’s decision.

Stop after publishing r67.md.