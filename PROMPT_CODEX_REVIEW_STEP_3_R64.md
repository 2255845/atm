# PROMPT_CODEX_REVIEW_STEP_3_R64.md

## Role
You are the independent adversarial reviewer for ATM prototype Step 3. Do not implement fixes. Do not trust Claude's R64 report or its tests as proof. Inspect the actual committed source and tests.

## Exact review target
- Repository: 2255845/atm
- Implementation commit: 6dea05ed124eb7337d323f355fc5dded302f0e76
- Feature branch: prototype/step3-real-cli
- Accepted Step 2 baseline: 7ec28ed5350355cc4b348606feaf2a50edb73ae6
- Review branch: review/step3-r65 (will point directly to the implementation commit)
Review the full diff from the accepted Step 2 baseline through the exact implementation commit. Ignore prompt/report-only commits on other branches.

## Task
Independently verify every R63 finding against source, not merely the new tests:
1. Claude contradictory success + rejected rate-limit, malformed/truncated output and event ordering.
2. Confirmed/suspected exhaustion persistence across failed, ambiguous, cancelled, restarted runs and separate databases; corruption/unwritable/missing account record; whether any path can clear a block without reliable fresh evidence.
3. Owner authorization: confirm real launches are genuinely unavailable in normal code paths and no public setting, constructor, GUI action, injected adapter, ticket or low-level call can bypass the default gate. Distinguish test monkeypatches from production reachability. Do not pretend a caller-created ticket authenticates the owner.
4. Executable/workspace identity, TOCTOU/reparse/symlink/path races, adapter injection, Codex role blocking, and whether account-wide concurrency really spans independent ATM processes.
5. Cancellation at every point before and during process start; persistence and race handling.
6. Real dispatch/pause event-chain validation on open, malformed and contradictory records, compatibility with accepted Step 2 manual pauses.
7. Codex event ordering and quota evidence.
8. Aggregate stdout/stderr budget, prompt delivery completeness, reader-thread exceptions and cleanup.
9. Process setup/cleanup failures, suspended process leaks, Windows Job Object handling, handle/pipe closure, undocumented NtResumeProcess and crash behavior.

Also inspect for any new defects introduced by R64, including error handling, persistence, path safety, Windows-specific behavior, concurrency and tests that only pass by weakening expectations.

## Required probes
Use adversarial synthetic/fake-process tests only. Never invoke Claude Code or Codex CLI, even for version/help. Do not inspect credentials, auth stores, profiles, personal files or external data. Do not alter OS settings or install packages.
- Verify production REAL_LAUNCHES_AVAILABLE is false and that the low-level runner rejects launches.
- Check whether a caller can enable real execution without changing source/in-memory constants; report exact reachable call paths.
- Inspect only_run() from two independent processes, not merely two dispatcher objects in one process.
- Probe races around executable replacement, sandbox replacement and cancellation.
- Probe quota state after every terminal outcome and restart/database boundary.
- Run the full suite on Python 3.14 and 3.15 if available, with warnings treated as errors. Report exact interpreter versions and results.
- Keep the Step 1 core/schema/state machine and Step 2 semantics unchanged.

## Verdict
Choose exactly one: ACCEPT; REJECT PENDING FIXES; ACCEPT WITH CONDITIONS.
Every finding must have severity, exact file/function/line, reproducible scenario, impact, and concrete required action. Separate confirmed defects from limitations and defense-in-depth recommendations. Explicitly state which areas could not be verified.

## Boundaries
- Review only. Do not edit source, tests, reports, branches or main.
- Do not launch real CLI tasks.
- Do not merge, create PRs, start Step 4 or authorize any live execution.
- Publish only a report file named r65.md on review/step3-r65, in English.
- Final report must include exact reviewed commit SHA, baseline SHA, diff scope, commands/tests and verdict.