# PROMPT — CLAUDE — TARGETED FIXES FOR ATM STEP 3 (R63)

## Role and exact baseline
You are the implementation agent. Fix only confirmed R63 findings in the existing Step 3 feature branch.
- Repository: 2255845/atm
- Branch: prototype/step3-real-cli
- Exact implementation baseline: ecd0df7c01ec55efd97dd774cedeaadc070789c6
- R63 review: https://github.com/2255845/atm/blob/review/step3-r63/r63.md
- Accepted Step 2 baseline: 7ec28ed5350355cc4b348606feaf2a50edb73ae6
- Current feature branch contains the R62 report commit after the implementation. Preserve it.
- Do not reset, rebase, force-push, or modify review/step3-r63.

First verify branch HEAD and working tree. Preserve unrelated/dirty work. If the branch is not based on the stated implementation lineage or has unexpected changes, stop and report exact state.

## Non-negotiable safety boundaries
- Do NOT launch any real Claude Code or Codex CLI task.
- Do NOT enable real execution in the GUI or change default-disabled behavior.
- Do NOT inspect credentials, auth stores, profiles, provider accounts, or private user configuration.
- Do NOT install packages, change Windows/WSL/Python/PATH/system settings, or make network/API calls.
- Use fake process/executable fixtures only. Synthetic disposable sandbox only.
- No production/customer data, personal files, _AI_TEAM, sibling projects, Stage 0A, or arbitrary workspaces.
- Do not change Step 1 schema/state machine or accepted Step 2 semantics except where a narrowly necessary compatibility-preserving fix is proven. No migrations.
- Do not merge, open a PR, start Step 4, or broaden permissions.
- Keep Codex CLI adapter blocked as unconfined. Do not introduce any route to launch it.
- Keep all changes within prototype Step 3 implementation/tests/docs and report.
- PROMPT and report files must be English.

## Required fixes — address all confirmed R63 findings

### R63-01 — Claude contradictory quota/result records (HIGH)
In adapters.py / real.py:
- A recognized rejected rate-limit/quota event must never be overridden by a successful result, regardless of record order.
- Validate required fields and types strictly. Missing, malformed, contradictory or incomplete terminal/quota records must resolve to a safe ambiguous/paused outcome, never SUCCESS.
- Ensure dispatcher persistence records a quota block/observation consistently; test both event orders, malformed status/object, Boolean-as-status, error after result, and restart/reopen behavior.

### R63-02 — exhaustion block cleared by failed/ambiguous attempt (HIGH)
- A confirmed exhaustion block must survive process start failure, ordinary failure, malformed/ambiguous output, cancellation, interruption, and restart.
- Do not clear the block merely because a run reaches RUNNING or because a different database has no exhaustion event.
- Define a conservative, explicit clearance rule based only on a fresh, valid, authoritative observation and record the evidence/audit trail. If reliable clearance cannot be established within current architecture, retain the block.
- Test cross-task, cross-database, restart, stale AVAILABLE, UNKNOWN, newer AVAILABLE, and failed/ambiguous attempts.

### R63-03 — authorization is caller-constructible / not owner-authenticated (HIGH)
- Do not represent a freely constructible Python object as proof of owner approval.
- Keep real launch disabled unless there is a trusted owner interaction/authorization boundary that this prototype can genuinely enforce. If no such trusted boundary exists, fail closed and explicitly mark real launch unavailable; do not pretend caller convention is authentication.
- Consume any authorization atomically and one-use before fallible checks; bind to exact task/agent/launch; prevent reuse/replay/cross-task/cross-role; recheck expiry immediately before process handoff.
- Ensure blocked/missing task/discovery errors cannot leave a reusable approval.
- No persistent or remembered consent, no automatic approval, no owner-identity assumptions.

### R63-04 — executable identity, workspace race, account-wide concurrency (HIGH)
- Resolve executable identity once, validate that exact identity, and pass the same immutable absolute executable path to Popen. Do not call adapter discovery twice and accidentally launch a different target.
- Bind validation to the exact workspace used at process handoff. Detect changes between validation and launch; do not claim this is OS confinement.
- Enforce one real process at a time across the whole ATM account/application instance, not merely per caller-selected sandbox root.
- If robust race resistance cannot be guaranteed in Python user space, keep real launch disabled and document the limitation.
- Keep Codex blocked independently of adapter injection or a future GUI toggle.

### R63-05 — cancellation race (HIGH)
- Coordinate cancellation with process creation/resume. A task cancelled during prompt preparation must not start/resume a child process.
- Check task/run liveness immediately before process creation and again before resume; terminate a suspended child if cancellation wins.
- Handle cancellation during result parsing/final persistence as a safe terminal outcome, without false SUCCESS or unrelated exception.
- Add deterministic race tests for cancellation at every lifecycle boundary.

### R63-06 — validate real pause/event chains (HIGH)
- Validate real pause records against their preceding real run: run ID, agent/role, reason, quota observation, timestamps and relevant state transitions.
- Reject mismatched run IDs, wrong agent, contradictory AVAILABLE observation, stale authorization/quota evidence and malformed real-run event shapes.
- Preserve legitimate Step 2 manual pauses and existing databases without schema migration.
- Add positive and negative reopen tests with byte/session-preservation checks for rejected DBs.

### R63-07 — Codex event parser ordering (MEDIUM)
- Require unambiguous terminal event ordering. Duplicate completion, answer before completion, multiple final answers, mixed failure/completion, and usage-limit evidence followed by generic failure must not be classified as SUCCESS.
- Preserve quota-limit evidence across the entire stream.
- Ambiguous/inconsistent event sequences must pause safely.
- Keep Codex adapter blocked regardless of parser improvements.

### R63-08 — bounded output/input and worker errors (MEDIUM)
- Enforce a documented aggregate output budget including stdout and stderr, while never persisting raw stderr.
- Propagate reader-thread exceptions and incomplete stdin writes as explicit process failures/interruption, not SUCCESS.
- Ensure worker completion and process exit are both checked before successful interpretation.
- Add deterministic stdout/stderr flood, broken pipe, reader exception and incomplete prompt-write tests.

### R63-09 — process setup and cleanup (MEDIUM)
- Close all pipe/handle resources on every failure boundary, including Popen, job creation/assignment, resume and partial thread startup.
- Ensure sandbox lifecycle cleanup covers failures after directory creation, including start-event persistence failures.
- Cleanup must not mask the original failure; cleanup failure must be recorded as interruption/diagnostic without leaking secrets.
- Add tests with ResourceWarning treated as error.

## Review and implementation method
1. Read R63 fully and inspect each cited function in current source; do not rely only on this prompt.
2. Implement the smallest safe changes. Avoid broad refactors.
3. Add regression tests for each finding and preserve all existing Step 1/Step 2 tests.
4. Run full suite and focused Step 3 suite on installed Python 3.14 and 3.15 if available. Do not install missing versions. Use -B and warnings-as-errors where feasible.
5. On Windows, run available process/job-object tests with fake executables only. Clearly distinguish what was not testable.
6. Verify no real task can launch through GUI, controller, dispatcher, injected adapters or low-level helper routes. If low-level helpers remain callable, make clear they are test/internal-only and ensure no supported UI/owner path can invoke them without all gates.
7. Inspect final diff against ecd0df7. Confirm no changes to accepted Step 1 schema/state machine or Step 2 semantics beyond documented compatibility-safe validation.
8. Do not claim security confinement based on path checks, environment filtering, or Job Objects alone.

## Deliverables
- Commit implementation changes on prototype/step3-real-cli.
- Add English implementation report r64.md on the same branch, in a separate report-only commit after the code commit.
- Report each R63 finding as fixed, partially fixed, or unresolved, with exact files/functions, tests and evidence. Explicitly list remaining limitations and why real execution remains disabled.
- Do not modify the R63 report or review branch.
- Stop after publishing r64.md. No real CLI launch, merge, PR or Step 4.
