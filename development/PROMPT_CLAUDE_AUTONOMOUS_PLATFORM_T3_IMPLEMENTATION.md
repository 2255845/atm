# Claude Task T3 — Implement the approved autonomous ATM platform plan

**Language:** English  
**Repository:** `2255845/atm`  
**Implementation branch:** `development/autonomous-atm-platform-t3`  
**Task status:** OWNER-AUTHORIZED IMPLEMENTATION  
**Plan:** `development/AUTONOMOUS_PLATFORM_T3_PLAN.md`, revision 4, blob SHA `9cc35fc7366eea174f464728c397179f676855dd`  
**T2 base:** `2e465faabdd32c1a33e1c153c2537614ddf76b08`  
**T3 plan branch currently contains:** eight commits ahead of the T2 base, zero behind. The plan and three clarification documents are already present on that branch.

## 1. Owner authorization and accepted decisions

The owner has explicitly authorized Claude to implement T3 according to revision 4 of the plan.

The owner selected **option A in plan section 1.1**: accept the documented residual race risk for this synthetic prototype, under the stated operating assumption that only ATM writes to the database folder. This is a conscious, bounded acceptance—not a claim that the race has been eliminated. Preserve all fail-closed behavior, warnings, limitations, and user-facing explanations in the approved plan.

The owner also accepted the recommendations in section 1.2:
1. Full database validation on every write and screen refresh/read.
2. A `<database>-saved.txt` fallback notification file when the UI cannot reliably report a committed operation.
3. Create a new database in one run and open it only on a subsequent run; refuse existing zero-byte database files.
4. Recover journal/WAL databases only to a new file, preserving source files.
5. Support only local NTFS on Windows and ext4 on Linux; fail closed elsewhere.
6. Validate known text fields and provide contextual record diagnostics.

Implement the plan as approved. Do not reopen these owner decisions or silently substitute another architecture. If implementation reveals a material contradiction, impossibility, or new safety issue, stop the affected work and report it; do not make an unapproved design change.

## 2. Required Git starting point and permissions

- Work only in repository `2255845/atm`, branch `development/autonomous-atm-platform-t3`.
- Verify the branch is based on the exact T2 base above and inspect its current HEAD and working-tree state before editing.
- Preserve the existing T3 plan and clarification documents. Do not rewrite historical reports or T1/R1/T2/R2 artifacts.
- The owner authorizes use of `git` and GitHub CLI `gh` within this task and the repository scope.
- **This task authorizes implementation edits and local checks only. It does NOT authorize any commit, push, pull request, merge, deploy, release, or change to another branch.** Do not commit or push. A separate owner authorization is required for each such action under the repository README.
- Do not use force-push or destructive Git history/worktree operations.

## 3. Implementation scope

Implement all approved T3 work described in the plan, including:

### T3-01 — Whole-database integrity before reads and writes
- Validate the complete database, including ATM identity/schema, structural integrity, global event-ID continuity, all task histories and transitions, SQLite integrity, and foreign keys.
- Every mutation path must validate after acquiring the write transaction lock and before the first mutation.
- Cover project/task creation, assignment, simulation start, successful completion, simulation failure, and manual interruption.
- Screen snapshots/refreshes must validate and read consistently within the same transaction.
- Any detected corruption must fail closed: no write, no automatic repair, no silent normalization or renumbering.
- A successfully repaired database may resume only after a fresh full validation.

### T3-02 — Contextual diagnostics for invalid task status and text fields
- Report the affected task/project/event identifier whenever it is known.
- Handle invalid task status at initial open, after-open reads, and mutation paths, including tasks without events where applicable.
- Add the approved narrow validation that known text fields contain text; do not expand this into a generic schema rewrite.
- Preserve original database bytes on rejected reads/open attempts where the plan requires it.

### T3-03 — Post-COMMIT UI failure and duplicate-operation prevention
Implement the exact invariant from plan section 6 and the clarification:
- The mutation lock is enabled before any write.
- Immediately after each successful COMMIT, preserve the committed result and record identity in ordinary Python state before any fallible Tk operation.
- Keep every mutation route guarded, including buttons, keyboard activation, direct handler calls, double-click/reentrant callbacks, nested Tk callbacks, and all relevant simulation/interruption paths.
- Keep the lock active throughout the complete refresh: validated snapshot, input cleanup, list/selection/detail/history rendering, saved notification, and button-state restoration.
- Release the lock only as the final action after the entire refresh succeeds and the UI represents the committed state.
- Any refresh/render/cleanup/notification failure keeps the lock active and preserves the committed outcome. The user must be told the operation **was saved** and must not retry it.
- A recovery refresh may be retried; the mutation itself may not. A failed recovery refresh never unlocks. Only a later fully successful refresh unlocks.
- The `-saved.txt` file is evidence/notification only and must never unlock the UI. Failure to write it must not relabel a committed operation as failed.
- If simulation start committed but its result did not, report the saved start and unsaved result distinctly; do not allow a duplicate start.
- A pre-COMMIT failure remains an unsaved operation and must preserve user input; recovery/unlock must follow the plan.
- Do not rely on button appearance as the security boundary.

### T3-04 — Database creation, identification, open-time race policy, and recovery
Implement the approved plan sections 7A and 7B exactly:
- New database creation must use the in-memory/serialized database and atomic no-overwrite publication via a unique same-directory temporary file and hard link. SQLite must not access the target database path in the creation run. Close after creation; the next run opens it.
- Refuse an existing zero-byte database and any unsafe/unsupported location or filesystem. Do not silently overwrite.
- For existing databases, perform the approved read-only header/application identity/schema preflight before SQLite access; open read-write without creating; verify the opened file against the preflight; reject changed identity/header/sidecar state before the first SQL statement.
- Apply the approved sidecar policy. If journal/WAL/SHM files exist, do not open the source database in place; recovery is performed on a private copy and any recovered result is published as a new file. Never modify or replace source files automatically.
- Preserve the explicitly accepted residual race: a non-cooperating process can still interfere between final checks and SQLite access or during a session. Do not claim otherwise. Implement all checks and fail-closed handling in the plan, and expose the limitation clearly in app documentation and user-facing messages.
- Support only the filesystems and environments explicitly approved in the plan. Unsupported/unknown types fail closed.
- Do not weaken the plan's conservative refusal behavior to improve convenience.

### App documentation and report
- Update `app/README.md` so it describes actual implemented behavior, supported filesystems, the accepted residual race and operating assumption, new-database two-run flow, zero-byte refusal, saved fallback file, recovery-to-new-file workflow, and manual owner steps.
- Create `development/AUTONOMOUS_PLATFORM_T3_REPORT.md` with actual implementation details, changed files, tests actually run and exact outcomes, runtime/OS/filesystem details, manual GUI inspection status, limitations, untested cases, and any deviation/blocker.
- Do not update root README, team-wide policies, owner decisions, personal agent instructions, or historical reports as part of this task.

## 4. Required tests

Implement and run the test matrix in plan section 10. Do not replace deterministic fault injection with timing sleeps or claims. At minimum:

- T3-01: corruption in a non-selected task, global event-ID gap, corruption during simulation, corruption around Ctrl+C, concurrent SQLite writer contention, validation-before-mutation ordering, recovery followed by successful validation.
- T3-02: invalid status on initial open and after open, with and without events; contextual identifiers; byte preservation.
- T3-03: inject post-COMMIT failures at the earliest UI cleanup point, each input cleanup, snapshot/read, every list/detail/history render, button restoration, notification channels, and fallback-file writing. Exercise each applicable mutation type. Test duplicate/reentrant attempts through every route listed in the plan. Test failed recovery refresh followed by successful recovery refresh. Verify exactly one committed mutation/event, saved-not-unsaved messaging, persistent lock on every failure, and unlock only after full success.
- T3-04: all creation and open preflight cases in the plan, including foreign SQLite DB with nonzero change counter, ATM-like tables without the application marker, malformed/truncated headers, unsupported schema versions, path replacement, each sidecar appearing at the specified race points, non-cooperating process behavior where modelable, and byte-for-byte preservation on refusal. Test actual multi-process creation, not only threads. Test legitimate rollback journal and WAL recovery to a new file and verify original files remain unchanged.
- Text fields: inject BLOB/non-text values into each approved text column and verify contextual, fail-closed diagnostics.
- Keep all test data in isolated temporary locations. Never use user data or a real working database.

The report must distinguish:
1. tests actually executed and passed;
2. tests executed and failed;
3. tests not executed and why;
4. deterministic mocks/fake-widget tests;
5. automated tests using real Tk windows;
6. manual visual GUI inspection, if performed.

Do not claim manual GUI inspection if only automated Tk interactions or fake widgets were used.

## 5. Runtime, dependency, and safety boundaries

- Python 3.11+ remains the minimum. Do not raise it.
- Use only runtimes and dependencies already installed. No package install/update/removal, no dependency or lockfile changes, no system/environment changes.
- No real Claude/Codex launches, provider accounts, API keys, billing, network integrations, subprocess/agent execution, in-app Git/GitHub features, background jobs, schedulers, automatic retries, quota integrations, or deployment functionality. ATM remains a local synthetic prototype and must retain the exact simulation-only warning/banner.
- No production database, CRM, user data, credentials, secrets, or external services.
- Do not weaken sandbox/security controls or use bypass modes.
- Be truthful about platform coverage. Do not claim Windows/Linux/filesystem/runtime tests unless actually run in that environment.
- If a runtime, GUI, filesystem, or test cannot be exercised, record that limitation rather than simulating success.

## 6. Implementation workflow and stop conditions

1. Verify branch, base ancestry, HEAD, and clean/dirty state. Record exact SHAs in the report.
2. Read the full approved T3 plan and all three clarification documents before coding.
3. Implement in the approved scope only.
4. Run targeted tests during development, then the complete test suite and the T3 matrix where the environment permits.
5. Review the final diff for scope, safety, documentation accuracy, and accidental changes.
6. Create the T3 report in the working tree, but do not commit or push it.
7. Stop and report any unresolved issue that would require changing the approved plan, adding dependencies, changing minimum Python, or relaxing safety.
8. When implementation and local reporting are complete, stop. Do not start Codex R3, create a PR, commit, push, merge, or deploy.

## 7. Required final response

The agent's chat response must be minimal:
- If complete but publication is awaiting separate Git authorization: `ГОТОВО` and state that commit/push authorization is required to publish the implementation and report.
- If blocked: state only the concrete blocker and why it prevents safe completion.

Do not paste the report or long logs into chat. The report belongs in the repository after separate owner authorization.

## 8. Acceptance criteria

T3 is ready for independent R3 review only when:
- all applicable approved plan requirements are implemented;
- the full available test suite passes, with unavailable tests clearly disclosed;
- the simulation-only boundary and all safety constraints remain intact;
- the working diff contains only approved app source/tests/app README/T3 report changes;
- the report is complete and evidence-based;
- no commit, push, PR, merge, or deploy has been performed.

A completed implementation is not approved until independent R3 review and the owner's subsequent decisions.
