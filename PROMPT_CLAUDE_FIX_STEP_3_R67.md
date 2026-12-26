# Claude implementation task — ATM Step 3, R68 fixes after R67

**Owner instruction:** The owner explicitly opened a new correction cycle after the R67 final review. This task is authorized despite the previously exhausted default review/fix-cycle allowance. Do not interpret this as permission for real-agent execution, merge, or deployment.

## Exact scope and source

Repository: `2255845/atm`  
Work branch: `prototype/step3-real-cli`  
Exact implementation baseline: `be00e8aedf33972d0187fbffb37653a51eed3394`  
R67 independent review: `review/step3-r67`, report `r67.md`  
Accepted Step 2 baseline: `7ec28ed5350355cc4b348606feaf2a50edb73ae6`

First inspect the repository root `README.md`, `prototype/README.md`, all applicable project/agent instructions, R65, R66 and R67 reports, and the exact source at the implementation baseline. The root README remains the common team regulation; this explicit owner instruction authorizes this new correction cycle only.

Verify the current branch and worktree before editing. Preserve any unrelated work. Do not rewrite or alter R65/R66/R67 reports or the review branch. Do not change the accepted Step 1 or Step 2 implementation.

## Required fixes

Fix every confirmed R67 finding, with focused regression tests and evidence:

### H1 — quota block can disappear across databases after publication failure
- Reproduce the exact scenario in R67 using disposable databases and synthetic data.
- A failed publication of confirmed/suspected exhaustion must never be converted into an apparently clear or UNKNOWN account state by ordinary settlement, claim release, cancellation, success, failure, restart, or a second dispatcher/database.
- Preserve a durable, account-wide fail-closed block if publication cannot be confirmed. If durable shared publication cannot be guaranteed, keep the account unavailable and refuse all subsequent launches; do not silently release a claim.
- Cover failed writes, separate dispatchers, separate databases, successful and unsuccessful settlement, cancellation, restart, and recovery.
- Do not claim power-loss durability unless actually established.

### H2 — rejection evidence lost by malformed JSON and output-cap boundary
- Detect and preserve quota-rejection evidence in malformed/duplicate-key JSON even when JSON string escapes alter the literal spelling (e.g. escaped characters in the value). Do not rely only on a raw-text regex.
- When aggregate stdout/stderr output exceeds the cap, do not discard already-read bytes that contain rejection evidence merely because the same read crosses the cap.
- If evidence may have been truncated or cannot be interpreted reliably, preserve a blocking suspected/unresolved state. Never release the pre-run block or settle to UNKNOWN when rejection evidence could have been lost.
- Test both R67 reproductions and boundary variants, including evidence immediately before/at/after the cap.

### H3 — ticket deadline must be valid at actual process handoff
- Recheck ticket expiry at the final handoff point after all potentially blocking history, account-file, executable-identity and sandbox-identity checks.
- Ensure no path can resume/start the child after the ticket expires during those checks.
- Use deterministic fake clocks and blocking test hooks; do not rely on timing sleeps alone.
- Preserve atomic quota/account locking and cancellation checks.

### M1 — Windows cross-process mutex test
- Fix `RunTest.test_account_guard_covers_other_processes`: pass a valid integer timeout to the Windows DWORD API, not a float.
- Strengthen both held and unheld assertions: prove the held child actually reports contention/timeout and the unheld child actually acquires and releases successfully. Do not allow unrelated child errors to satisfy the test.
- Run the test independently and in the full suite on Windows.

### M2 — strict provider output field validation
- Define the accepted types/ranges for the reported outer and nested fields based on the actual adapter contract already present in the repository. Do not invent undocumented provider semantics.
- Reject fractional `num_turns`, negative token counts, invalid nested `usage` values, invalid `permission_denials` elements, and other contradictory or malformed structures.
- Add focused tests showing malformed structures cannot produce SUCCESS or release a quota block.
- If a provider field's schema cannot be established from available project material, fail closed for that field rather than guessing.

## Windows verification is mandatory

This project targets Windows and the R67 run was on Windows. Use the existing local Windows environment and already-installed Python interpreters only:
- Python 3.14.11
- Python 3.15.3

Run the full suite, Step 3 suite, and the GUI real-launch gate with warnings treated as errors. Report exact commands, counts, failures, errors, skips and warnings separately for each interpreter. Also run the corrected cross-process mutex test independently.

Do not install/update Python, packages, tools or dependencies. If an interpreter is unavailable, state that precisely; do not substitute Linux results for Windows verification.

## Hard safety boundaries — unchanged

- Keep `process.REAL_LAUNCHES_AVAILABLE = False`.
- Do not add any environment variable, config option, CLI flag, GUI control, constructor argument, test-independent patch, or alternate route that enables real execution.
- Never invoke Claude Code or Codex CLI, including `--version`, `--help`, or any other command. Do not inspect their auth stores, profiles, credentials, settings or personal files.
- No real-agent task launch, no network/API calls, no package installation, no OS/WSL/PATH/settings changes.
- Use only fake executables/process fixtures, synthetic prompts, disposable temporary directories and disposable databases.
- No production/customer data, no main project data, no `_AI_TEAM`, no sibling projects.
- Do not weaken, delete, skip or relax existing tests to obtain a pass.
- Do not change Step 1 schema, core state machine, accepted Step 2 semantics, or introduce a schema migration.
- Do not claim filesystem isolation or owner authentication that the prototype does not actually enforce.
- No merge, PR, deploy, Step 4, or enabling real execution.

If a required fix cannot be made safely within these boundaries, stop that part, keep real execution disabled, and report the blocker and safest fail-closed behavior. Do not broaden scope.

## Delivery

1. Implement only the R67 fixes and necessary focused tests/docs on `prototype/step3-real-cli`.
2. Run the required Windows checks and all available targeted checks.
3. Commit implementation changes first.
4. Publish a separate English report `r68.md` in a report-only commit after the implementation commit. The report must state:
   - exact implementation commit SHA and parent;
   - files changed;
   - each R67 finding disposition (fixed, partially fixed, not fixed) with source/test references;
   - exact Windows interpreter versions and test results;
   - any unavailable tests and why;
   - explicit confirmation that no real CLI was invoked, no real task was launched, and the launch prohibition remains in force;
   - remaining limitations and unresolved risks.
5. Keep implementation and report commits separate. Do not alter the R67 report or review branch.
6. Stop after publishing the report. Do not start another review, merge, PR, or operational launch.

Be evidence-led. A passing test is not by itself proof of a security boundary.