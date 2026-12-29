# Claude Code Implementation Task — ATM Autonomous Platform, Cycle 2 T1

**Role:** Claude Code, primary implementation agent  
**Mode:** DEVELOPMENT — implementation and local verification  
**Date:** 2026-12-29  
**Repository:** `2255845/atm`

## 1. Owner authorization and governance

The owner has explicitly authorized implementation of Cycle 2 T1 to fix the two Medium findings from R3:

- **R3-03a — FIX:** uncertain SQLite COMMIT outcomes, duplicate operations, and incorrect reporting after restart.
- **R3-03b — FIX:** unsafe fallback notification creation that could overwrite or modify an existing file/database.

The owner has approved the following design decisions:

- **C-1 — APPROVED:** move to database schema version 2 with a durable `operations` table and operation-intent protocol. The schema-free event-note marker design is withdrawn.
- **C-2 — APPROVED WITH CONDITIONS:** migrate schema v1 databases only after explicit user consent and creation plus verification of a safe backup. Refusal or any ambiguity must leave the original database untouched.
- **C-3 — APPROVED:** refuse creation of an identical task from a stale window if that task appeared after the window's last refresh. This is a stale-screen guard, not an idempotency key.
- **C-4 — ACCEPTANCE CONDITION:** Windows symbolic-link/reparse-point behavior is not verified by the plan. Attempt real tests on Windows NTFS in an environment with the required privilege. If unavailable, report the exact gap; do not mark the related security requirement as passed or claim R3-03b fully resolved. Do not weaken the no-overwrite/no-follow requirement merely to make tests pass.

The owner authorizes implementation edits and local checks within this task's scope. The owner separately permits use of `git` and GitHub CLI `gh` within the task's scope.

**Not authorized:** commit, push, PR creation, merge, deploy, installation, system configuration changes, changes outside the specified scope, or running real Claude/Codex agents from ATM. Do not commit or push. Do not infer permission from this task. Stop after implementation and report.

Read the current root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`, `AI_TEAM_MANAGER_SECTION_STATUS.md`, and applicable app documentation. The root README on `main` is the canonical governance source. Do not read `D:\\gh\\projects\\_AI_TEAM\\` if access is prohibited; it is not a competing source.

## 2. Exact baseline and branch

Continue on:

`development/autonomous-atm-cycle2-t1`

Expected branch HEAD at task issuance:

`7f74af5815d85f1741f62232a900727b6d29c548`

This commit contains the plan clarification document and is a child of the plan publication commit. Verify the actual branch and HEAD before editing. If they differ, stop and report the mismatch; do not reset, rebase, or rewrite history.

Relevant baseline:
- T3 implementation: `1f04a6aa766a08d20c4c7d30c23fd2f9c9b4e804`
- T3 report: `dd4ad9cf7e1be91c57118ade06db5f2d472c9a9b`
- R3 report: `fa411f74dbdf884b1b3c9f7b23453def3270233e`
- Cycle 2 T1 plan: `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN.md`, blob `5f57aaba48186a3579b9dc12597e8caa8e768ee6`
- Plan clarification: `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN_CLARIFICATION.md`, blob `89131bc73a1cf483eab745a53f0589586b5d4c33`

Before implementation, read both plan documents in full. The clarification supersedes conflicting choices in the original plan, especially:
- remove V-1 event-note marker/no-schema-change approach;
- implement schema v2 durable operation records;
- retain C-3 stale-window guard;
- implement safe notice creation with platform-specific APIs;
- distinguish file-content sync from directory-entry durability.

If the implementation plan conflicts with the actual code or the required guarantee, stop the affected portion and report the exact contradiction. Do not silently substitute a weaker design.

## 3. Scope and expected files

Implement only R3-03a and R3-03b, plus directly necessary compatibility and documentation work.

Expected application files (adjust only with a documented reason):
- `app/atm_app/model.py`
- `app/atm_app/store.py`
- `app/atm_app/service.py`
- `app/atm_app/gui.py`
- `app/tests/test_core.py`
- `app/tests/test_gui.py`
- `app/README.md`

You may add narrowly scoped tests/helpers if required. Do not modify historical R3/T3 reports. Do not modify root governance documents, owner decisions, personal agent instructions, status, or document register unless you discover a direct inconsistency that blocks this implementation; if so, stop and ask rather than broadening scope.

No new third-party dependencies. Keep Python **3.11+** as the declared minimum. Do not silently raise it.

Preserve the existing simulation-only boundary: no real Claude/Codex CLI execution, subprocess agent launch, network, provider accounts, credentials, billing, background scheduler, automatic retries, in-app Git, or deployment features.

## 4. R3-03a — schema v2 durable operation protocol

Implement the clarified design in section 2 of the plan clarification.

### 4.1 Operations table and state machine

Add schema v2 with an `operations` table containing, at minimum, the clarified fields:
- unique random operation token;
- operation kind;
- bounded/sanitized subject/intent description;
- state (`intent`, `applied`, `abandoned`);
- resulting `project_id` and/or `event_id` where applicable;
- acknowledgement state.

Use database constraints, indexes and triggers to enforce the allowed transitions and at most one open intent database-wide. Do not rely only on Python checks. Define and validate the exact schema and constraints.

The only allowed state transitions are:
- `intent → applied`
- `intent → abandoned`

Terminal states cannot be changed. Ensure an `applied` operation's result identity is consistent with the relevant project/event and operation kind. Malformed or contradictory operation records must fail closed with contextual diagnostics.

### 4.2 Transaction protocol

Implement and document the three-stage protocol from the clarification:

1. **Intent transaction T1:** validate database and request; refuse if an open intent exists; insert unique intent; commit. No business mutation may have been issued before T1 is confirmed.
2. **Apply transaction T2:** acquire the write lock; revalidate; verify the exact token is still `intent`; perform the requested mutation; transition that exact operation to `applied`; record resulting identity; commit atomically. The transition must affect exactly one row.
3. **Fence transaction F:** atomically transition a still-open `intent` to `abandoned`, then read back the state in the same transaction. A late T2 must be unable to mutate after F commits. Repeating F must be idempotent.

Do not use timestamps, title matching, process-liveness heuristics, sleeps, or timeouts as proof that an operation did or did not commit.

A failed/ambiguous T1 COMMIT must never be followed by T2 until the token is resolved. If no intent row exists after a validated read, no business mutation was issued and retry can be safe. If an intent exists, resolve it through F or remain blocked. An ambiguous fence remains unresolved until a successful read establishes a terminal state.

Audit SQLite connection lifecycle and COMMIT error behavior carefully. If a failed COMMIT leaves a transaction/connection active, ensure the competing fence cannot be falsely treated as conclusive while the old transaction can still commit. Use independent connections/process tests to prove the fence ordering. Do not claim safety based only on a mocked method call.

### 4.3 Restart, UI, and retry rules

At application startup and every refresh/reopen:
- validate the database and read open intents and unacknowledged applied operations before enabling writes;
- show saved/not-saved/unresolved outcomes accurately;
- keep every write route disabled while an open intent or contradictory operation state exists;
- do not auto-repeat operations;
- allow retry only when the previous token is confirmed `abandoned` or proven never recorded by a validated read, and no open intent exists;
- acknowledge a saved operation only after the complete UI refresh succeeds. If acknowledgement fails, repeat the saved notice on next refresh/restart; do not repeat the mutation.

The UI must explicitly tell the user not to repeat an unresolved operation. Preserve the operation identity and result references in durable storage, not only in window memory.

Handle every mutation route that shares the write path, not only task creation. Keep all service/store direct-call paths guarded; GUI button disabling alone is insufficient.

### 4.4 Simulation lifecycle

A committed simulation start must atomically:
- mark the start operation `applied`;
- persist the resulting running state;
- insert a separate durable `intent` for the outcome.

Completion, failure and Ctrl+C interruption must consume that outcome intent exactly once. If the process crashes after start but before outcome, restart must report that the start was saved and the outcome was not saved/resolved; it must not claim that the whole simulation operation was lost. A second window must not mark a live simulation interrupted without resolving the same durable outcome intent.

### 4.5 Project creation

Project creation must use the same token-based operation protocol. The created project identity must be stored in the applied operation. Never use project name/title/timestamp as the idempotency key or as proof of commit outcome.

### 4.6 Migration v1 → v2

Implement an explicit, safe, consent-based migration:
- No silent migration.
- Default UI choice is **No**.
- Before modifying the original, create a backup under a new exclusive name in the approved location; verify the backup by reopening/identifying it and checking the expected schema/data/integrity. If backup creation or verification fails, the original remains untouched and migration does not proceed.
- Never overwrite an existing backup or follow a link/reparse point to an existing file.
- Recheck that the original is still the expected database and has not changed between backup and migration. If it changed or cannot be proven stable, refuse migration.
- Perform schema changes transactionally. A crash or ambiguous migration COMMIT must be resolved from the schema/version and validated database state; do not guess.
- Preserve all v1 projects, tasks, events, IDs, timestamps and histories byte/logically as required by the existing compatibility contract; do not rewrite historical rows.
- Teach database identification and integrity checks to distinguish supported v1 and v2 schemas. New writes require v2; v1 remains read-only until owner-consented migration.
- Verify how already-open T3 windows behave after another process migrates the database. Do not assume they recheck `user_version` unless the actual T3 code proves it. If stale T3 processes can still write, introduce a safe refusal/compatibility guard or require a documented and enforceable no-open-window precondition. Do not leave mixed-version concurrent writes undefined.
- Test backup failure, name collision, process termination before/after migration COMMIT, ambiguous COMMIT, refusal, and databases from T1/T2/T3 including running simulations.

If a verified backup cannot be produced without a gap that violates the approved safety condition, stop migration implementation and report the precise blocker.

### 4.7 SQLite durability and claims

Recheck the SQLite documentation and actual Python/SQLite behavior for all supported platforms:
- determine the journal mode and synchronous setting used by every connection;
- configure `synchronous=EXTRA` where supported and applicable to the selected journal mode (especially Linux DELETE-journal behavior);
- do not claim that this creates a Windows directory-sync guarantee unless verified and documented by SQLite/OS behavior;
- distinguish process-crash consistency from sudden-power-loss durability;
- UI and README must not promise that the last reported commit survives power loss where that guarantee is not established.

The operation row and business mutation must remain in the same SQLite transaction so their database state agrees after recovery. Keep the known T3 Option A external-folder race policy unchanged; do not reopen it as an unrelated redesign.

## 5. R3-03b — safe fallback notice file

Implement the clarified per-notice random namespace:
`atm-notice-<32 random hex digits>.txt`

No existing notice file may ever be opened for append, overwrite, truncation or modification. No existing database or unrelated file may be altered. Do not reuse the old `<db>-saved.txt` path.

### 5.1 Platform-specific creation

Use the proposed native primitives:
- **Windows:** `CreateFileW` via `ctypes`, with `CREATE_NEW`, `FILE_FLAG_OPEN_REPARSE_POINT`, and restrictive sharing; retain and write through the returned handle.
- **Linux:** `openat` relative to an opened directory descriptor with `O_CREAT | O_EXCL | O_NOFOLLOW`.

Validate handle/path identity before writing. Do not use a check-then-open sequence as the safety mechanism. Do not follow links or reparse points. Refuse on access denied, ambiguous object type, path mismatch, or any error. Retry only genuine name collisions, with a small bounded attempt count.

If the implementation cannot establish the required no-overwrite/no-follow behavior on a supported platform, fail closed and keep the operation guard active. Do not claim success or write through an unverified path.

### 5.2 Required Windows acceptance gate

Attempt actual Windows NTFS tests for:
- regular file and valid ATM database at the candidate name;
- hard link to another ATM database;
- directory;
- junction/reparse point, including missing target;
- symbolic link to file, database, folder and missing file;
- collision and concurrent creators;
- path/parent replacement;
- permission denied;
- write/flush/FlushFileBuffers/close failures.

Compare every pre-existing target byte-for-byte before and after. Confirm no file appeared at any link target and that the other database still opens.

The clarification reports symbolic-link tests were not run because the account lacked privilege. Do not mark those cases passed unless actually executed in a suitable Windows environment. If the required privilege is unavailable, report it as an unresolved acceptance gate and preserve fail-closed behavior; do not install tools, change system policy, or enable Developer Mode without separate owner permission.

### 5.3 Linux acceptance tests

On Linux ext4, test existing regular/empty files, ATM database, hard links, symlinks, broken symlinks, directories, symlink-to-directory, FIFO, collision, concurrent creators, permission failure, and parent replacement. Preserve all pre-existing bytes.

### 5.4 Durability and user messaging

Distinguish:
- successful write/flush;
- successful file sync (`fsync` or `FlushFileBuffers`);
- directory-entry durability.

On Linux, sync the containing directory where supported and report only what that establishes. On Windows, do not claim folder-entry power-loss durability merely because a folder-handle flush returned success unless documented and verified. A notice is a convenience; correctness must depend on the durable database operation record, not the notice file.

On any write/sync/close failure, keep the application locked as required, retain the database operation state, and explicitly report that no verified notice was saved. Never delete or overwrite a partial notice automatically.

## 6. Required tests and verification

The plan clarification's section 5.2 is the minimum required test matrix. Implement it against the real application, not only throw-away models.

At minimum:
- Every crash/error row in clarification section 2.4 through real Store/service code, child-process termination, and independent database connections.
- All mutation routes at T1, T2 and F failure boundaries.
- Two real processes: pause after T1, fence from another process, then resume the late T2 and prove it cannot mutate.
- Restart with open intent, unacknowledged applied operations, and both.
- Same-text/same-time operations distinguished only by tokens.
- Simulation start/outcome split and interrupted simulation recovery.
- Migration consent/refusal, verified backup, collisions/failures, process termination and ambiguous COMMIT.
- T3 stale-window/version compatibility.
- Notice-file adversarial cases and byte-for-byte preservation.
- Existing full regression suite and deliberate-defect checks.

Each newly added test must fail against the relevant T3 baseline or a deliberately defective implementation before it is accepted as evidence. Do not weaken/remove prior tests without a documented replacement and rationale.

Run the full test suite on every available supported environment. Report exact commands, Python versions, SQLite versions, OS versions and filesystems. Python 3.11+ is the declared minimum; test it if available. Do not claim a version was tested if it was not. Do not claim Windows symlink coverage if it was skipped.

If a required environment or privilege is unavailable, continue safe independent work where possible, but report the precise unresolved acceptance gate. Never fabricate or infer test success from the plan's throw-away model results.

## 7. Documentation and deliverable

Update `app/README.md` to explain:
- schema v1/v2 support and consent-based migration;
- backup and refusal behavior;
- operation states and restart reconciliation;
- retry conditions and explicit do-not-repeat state;
- simulation start versus outcome;
- notice filename/namespace and safe cleanup guidance;
- supported filesystems/platform limitations;
- process-crash versus power-loss guarantees;
- single-writer / mixed-version window restrictions.

Create implementation report:

`development/AUTONOMOUS_PLATFORM_CYCLE2_T1_REPORT.md`

The report must include:
- exact baseline and final working-tree diff summary;
- every changed file and reason;
- migration behavior and evidence;
- operation protocol/state machine and crash table;
- fallback file behavior by platform;
- exact test commands/results/environment, including skipped/unavailable tests;
- explicit residual risks and acceptance gates;
- confirmation that no commit/push/PR/merge/deploy occurred.

Do not alter historical reports or claim R3-03a/R3-03b fully resolved if any required acceptance gate remains unverified.

## 8. Stop condition and reporting

After implementation, local verification and report preparation:
- stop; do not commit or push;
- do not create a PR;
- do not merge or deploy;
- do not run Codex review;
- do not modify files outside the approved scope.

Publish no new commits. If the report cannot be published without commit/push, leave it in the working tree and report the exact blocker. The owner will review the result and separately decide publication and independent review.

In the user-facing chat, report only:
- `ГОТОВО` plus the direct GitHub URL if the report is legitimately published under separate permission; or
- the exact blocker and direct artifact location if publication is not authorized.

Do not paste the report or implementation details into chat. Wait for the owner's next explicit instruction.
