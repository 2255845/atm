# PROMPT_CLAUDE_FIX_STEP_3_R65.md

## Objective
Fix every confirmed R65 finding (65-01 through 65-06) on the existing Step 3 feature branch. Work only in the isolated ATM prototype. Real CLI execution must remain permanently disabled in this step.

## Source of truth
- Repository: 2255845/atm
- Current implementation under review: 6dea05ed124eb7337d323f355fc5dded302f0e76
- Independent review: https://github.com/2255845/atm/blob/review/step3-r65/r65.md
- Accepted Step 2 baseline: 7ec28ed5350355cc4b348606feaf2a50edb73ae6
- Feature branch: prototype/step3-real-cli
Read the complete R65 report and inspect the exact source/tests before editing. Do not edit the review branch or R65 report.

## Required fixes
1. R65-01 — strict CLI JSON and terminal validation. Reject duplicate JSON keys at every nesting depth. Validate all relevant Claude rate-limit and result fields and reject contradictory or unexpected fields before SUCCESS. A duplicate status key, duplicate is_error, success plus errors, invalid resetsAt type, malformed/truncated records or contradictory terminal metadata must never complete a task. Preserve clear exhaustion evidence even if another output line is damaged. Apply equivalent strict duplicate-key handling to Codex events. Add parser and end-to-end journal tests.
2. R65-02 — quota race at handoff. The quota decision captured before launch must not override a newer blocking observation. Recheck all current blocking evidence at both process gates, including the final resume gate, and serialize publication of new blocks with that decision. A confirmed/suspected exhaustion arriving between gates must prevent resume. Do not clear blocks through RUNNING, success, failure, cancellation, retry, UNKNOWN or a stale observation.
3. R65-03 — durable exhaustion under combined failures. Reproduce rejected-limit output + cancellation during settlement + account-file PermissionError, then restart a new dispatcher on the same DB. The exhaustion must not disappear. Also test account persistence failure with a second DB. If durable account-level persistence cannot be guaranteed, fail closed and preserve an unresolved/blocking record in the task journal even when cancellation has occurred; never sacrifice the cancellation state or erase exhaustion evidence. Handle corrupt/missing/unwritable records conservatively. Do not claim cross-database durability if it is not enforceable.
4. R65-04 — validate global event history and role policy. Validation must reject a real Codex start even if a fake/injected adapter and forged synthetic event are supplied, and reject any new real start after an unresolved exhaustion/requeue sequence. Validate event sequence across the task history without breaking accepted Step 2 manual-pause compatibility or changing the Step 1 schema/state machine. Ensure the writing-time allowance does not make an expired ticket valid at actual handoff. Add database-open validation and adversarial journal tests.
5. R65-05 — prompt write completeness. Detect short writes and any incomplete prompt delivery; treat them as interrupted/ambiguous, never success. Add a deterministic short-write fixture and preserve current pipe cleanup behavior.
6. R65-06 — sandbox cleanup at earliest failure. If the first identity read after mkdir fails, clean up only when ownership can be safely established; otherwise leave the directory untouched and surface a clear cleanup diagnostic. Add regression tests for identity/lstat failures immediately after creation and for replacement races.

## Mandatory safety constraints
- Keep process.REAL_LAUNCHES_AVAILABLE = False in production. Do not add a setting, environment variable, CLI flag, GUI control, constructor argument or alternate path that enables real execution.
- Never invoke Claude Code or Codex CLI, including version/help. Never inspect credentials, auth stores, profiles, personal files or external data.
- Use fake processes, synthetic output and disposable databases only.
- No package installs, network/API calls, OS/WSL/Python/PATH/settings/auth changes.
- No production/customer data, protected projects, _AI_TEAM, sibling projects or arbitrary paths.
- Do not change Step 1 core/schema/state machine or Step 2 semantics. No schema migration.
- Do not merge, create PR, begin Step 4 or launch any real task.
- Preserve existing safe defaults, cancellation semantics and emulator functionality.

## Verification
- Add focused regression tests for each finding and combined failure/race scenarios, not only isolated cases.
- Run full test suite and Step 3 tests on Python 3.14 and 3.15 if available, with warnings treated as errors. Report exact versions and counts.
- Inspect actual diff against the accepted baseline; ensure no unrelated changes.
- Do not weaken or delete existing tests to obtain a pass.

## Git/report procedure
- Work on prototype/step3-real-cli only.
- Commit implementation changes first.
- Then publish a separate English report file r66.md on the same branch, in a report-only commit.
- Report exact implementation SHA, test commands/results, each R65 finding disposition, remaining limitations and confirmation that no real CLI was invoked.
- Do not edit r65.md or review/step3-r65.
- Stop after publishing r66.md. No further stage or live execution.