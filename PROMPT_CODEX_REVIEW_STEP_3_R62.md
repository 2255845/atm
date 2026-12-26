# PROMPT — CODEX — INDEPENDENT REVIEW OF ATM STEP 3 (R62)

## Role
You are the independent reviewer. Claude implemented Step 3. Do not trust its report or tests as proof. Inspect source, exact commits, diffs, and run tests independently. Do not modify implementation source.

## Exact scope
- Repository: 2255845/atm
- Accepted Step 2 baseline: 7ec28ed5350355cc4b348606feaf2a50edb73ae6
- Reviewed Step 3 final implementation: ecd0df7c01ec55efd97dd774cedeaadc070789c6
- Main Step 3 implementation commit: 05b2b29168c188936a75201cd4d5ac7c7e7c8ef5
- Follow-up README-only commit: ecd0df7c01ec55efd97dd774cedeaadc070789c6
- Feature branch: prototype/step3-real-cli
- Claude report: r62.md on that branch.
- Review only the diff from the accepted Step 2 baseline to the exact final implementation above.

## Non-negotiable boundaries
- Review and test only. Do not edit source, install packages, change system settings, access credentials, inspect auth stores, or make network/API calls.
- Never launch a real Claude Code or Codex CLI task. Do not read, print, copy, or validate credentials or account state.
- Use fake executable/process fixtures only. No production/customer data, personal files, _AI_TEAM, sibling projects, Stage 0A, or arbitrary workspaces.
- Do not merge, open a PR, start Step 4, or change any branch except publishing your report on review/step3-r63.
- Do not modify the implementation branch.

## Review objectives

### A. Verify scope and architecture
1. Confirm exact base and implementation commits and parent relationships.
2. Confirm Step 1 core/schema/state machine/quota semantics and accepted Step 2 behavior have not been changed unintentionally.
3. Confirm emulator dispatch remains unchanged and cannot silently fall through to real adapters.
4. Confirm no dependency, credential, network, subprocess shell, or OS configuration changes outside stated scope.

### B. Deep safety/security review of real execution
Independently inspect adapters.py, process.py, real.py, controller, GUI, validation, and all tests.

Specifically challenge:
- Whether real execution is truly default-deny and inaccessible from ordinary GUI/demo dispatch; enumerate every callable route that could start a process.
- Whether owner authorization is genuinely per-task/per-launch, one-use, expires correctly, cannot be forged/reused/replayed, and is consumed on every attempt. Distinguish a documented caller convention from an enforced owner interaction.
- Whether UNKNOWN, stale, unavailable, suspected, and confirmed quota states block correctly; whether unknown override is explicitly logged; whether exhausted state survives restarts and cannot be cleared by a failed/ambiguous run or stale/unknown observation.
- Whether there is any fallback, auto-retry, queued dispatch, concurrency, or second process route.
- Whether sandbox containment withstands traversal, junctions/symlinks/reparse points, parent substitution, race conditions, and working-directory changes. Clearly distinguish path validation from a real OS security boundary.
- Whether the process can read/write outside the sandbox through CLI features, user profile, inherited handles, environment variables, PATH, config/MCP/plugin discovery, browser integration, child processes, or undocumented options. Do not assume CLI flags are effective merely because they appear in help text.
- Whether Windows job-object structures, suspended creation, assignment, resume, termination, handle lifetime, cancellation, timeout, ATM crash, and concurrent windows are correct on supported Windows/Python versions.
- Whether stdout/stderr draining, output bounds, stdin feeding, encoding, malformed/partial JSONL, and thread cleanup can hang, deadlock, leak, or incorrectly mark success.
- Whether secret redaction is presented honestly and whether raw data can escape through exceptions, stderr, output parsing, GUI, or SQLite.
- Whether CLI discovery and launch use the same executable identity/path; whether PATH allowlisting can still find the intended program and its dependencies.
- Whether Claude and Codex command-line flags and JSON event contracts are grounded in public docs/help for the exact detected versions. Do not run real CLIs. If not independently verifiable, mark as unverified, not proven.
- Whether CLI output can report a rejected limit and still be incorrectly classified as success; contradictory or partial terminal events must pause safely.
- Whether process start, DB state transition, process failure, cancellation, and recovery are transactionally coherent. Check for cases where the process starts but the database does not reliably record it, or a run is marked completed after cancellation/crash.
- Whether a run exceeding output/time limits is safely terminated and persisted as INTERRUPTED.
- Whether event validation correctly accepts legitimate real-run records and refuses malformed/contradictory ones without breaking old Step 2 databases.

### C. Independently reproduce tests
- Run the full suite and focused Step 3 tests on installed Python 3.14 and 3.15 if available; do not install missing versions.
- Run targeted adversarial tests for all issues above using fake processes only.
- Test on Windows where available; if a platform/API behavior cannot be reproduced, state that explicitly.
- Include negative and positive controls. Verify DB bytes and active Store/session remain unchanged on rejected database opens.
- Test documented GUI checks; do not claim manual visual review if only automated smoke checks were run.
- Do not weaken tests to make them pass.

### D. Required special probes
At minimum investigate and test:
1. Claude output containing a rejected rate-limit event plus a success result; contradictory terminal records; missing/wrongly typed rate-limit fields.
2. Codex output with error/failure and completed events in different orders, multiple agent messages, duplicate terminal records, and usage-limit wording.
3. Owner authorization object reuse, forged object, cross-task/cross-role reuse, expiry, blocked attempt consumption, concurrent/reentrant calls, and whether caller identity is authenticated at all.
4. RealDispatcher(enabled=True) callable routes while the GUI says REAL MODE DISABLED; ensure this is clearly separated from actual owner authorization.
5. Stale AVAILABLE observation, UNKNOWN after exhausted, newer AVAILABLE, failed/ambiguous run after an AVAILABLE observation, restart and cross-task exhaustion behavior.
6. Race/swap of sandbox folder or its parent between validation and process start; junction/reparse points; file-system permission limitations.
7. Process launch with invalid/missing executable, Popen failure, job creation/assignment failure, resume failure, output flood, stderr flood, child process tree, ATM termination, and cancellation at each lifecycle boundary.
8. Exact Windows job-object ctypes layout and NtResumeProcess declaration/return handling on 64-bit Windows. Flag undocumented APIs and architecture assumptions.
9. Verify all real-run event shapes against validation.py; test a real run followed by cancellation, interruption, recovery, pause, requeue, and a later emulator/real dispatch.
10. Ensure no path can dispatch Codex while its adapter is marked unconfined, even after custom adapter injection or a future GUI toggle.

## Verdict format
Choose exactly one: ACCEPT; ACCEPT WITH CONDITIONS; REJECT PENDING FIXES.
For every finding include severity, exact file/function/line, concrete exploit or reproducible test, expected vs actual behavior, and smallest safe fix. Separate confirmed defects from unverified assumptions and design limitations. Do not prescribe broad refactors without evidence.

## Reporting
- Write an English report to r63.md on branch review/step3-r63.
- Report exact reviewed commits, environment/interpreter versions, commands, full/focused test counts, extra probes, results, findings, and what could not be tested.
- Commit and push only the report to review/step3-r63.
- No source changes, no merge, no PR, no real CLI launch, no Step 4.
- Stop after publishing the report.

## Critical branch clarification — read before starting

The existing branch `review/step3-r63` is intentionally based directly on the exact reviewed implementation commit `ecd0df7c01ec55efd97dd774cedeaadc070789c6`. This is correct and required. Do NOT expect this review branch to point to `main`.

GitHub `main` contains unrelated prompt/documentation history and is not the review base. The code review scope is the diff from accepted Step 2 baseline `7ec28ed5350355cc4b348606feaf2a50edb73ae6` to exact R62 implementation `ecd0df7c01ec55efd97dd774cedeaadc070789c6`, regardless of the report branch's parent.

The review branch currently exists and is identical to `ecd0df7c01ec55efd97dd774cedeaadc070789c6`. Do not recreate, rebase, reset, or otherwise move it. Check out the existing branch, verify its HEAD is exactly that SHA, perform the read-only review and tests, then add and push only `r63.md` as a child commit on this branch. If the branch HEAD has changed unexpectedly, stop and report the exact SHA; do not repair it yourself.

This clarification supersedes any assumption that a review/report branch must originate from `main`.
