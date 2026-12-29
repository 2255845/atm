# Codex Cycle 2 R2 — Independent review of ATM Cycle 2 T2 implementation

**Language:** English  
**Repository:** 2255845/atm  
**Reviewer:** OpenAI Codex — independent reviewer only  
**Review cycle:** Cycle 2, R2  
**Implementation branch:** development/autonomous-atm-cycle2-t1  
**Exact implementation commit:** f90fd66b5249cf0a971c0db67a3399adb0758560  
**Expected implementation branch HEAD at task preparation:** 58453cdd7be7aff4bcd586664c6ec744567182f8  
**T2 implementation report:** development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md (blob SHA ebc3bf0bf5b84c08e29f8dbb0d039dee59d5f8b7)  
**T2 plan:** development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md (blob SHA 91c7b3eab36bb91411319f5e6128f41e5d286472)  
**T1 implementation commit:** 38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa  
**R1 review report:** development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md at commit 5a2588dec8ad724566641ffbe8de5c964b3deead  
**Review report path:** development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md  
**Report publication branch:** review/autonomous-atm-cycle2-r2, created from exact implementation branch HEAD 58453cdd7be7aff4bcd586664c6ec744567182f8.

## 1. Purpose and independence

Perform a skeptical, evidence-based independent review of the Cycle 2 T2 implementation. Determine whether each R1 finding C2R1-01 through C2R1-09 is actually fixed, whether the implementation meets the approved T2 assignment and plan, whether T2 introduced regressions, and whether the system's data-integrity and authorization guarantees are sound.

Codex is the reviewer, not the implementer. Do not edit source, tests, application documentation, or governance documents. Do not create patches or fix defects.

Do not trust Claude's report, test names, test counts, mutation-test claims, or conclusions without tracing source and test evidence. Separate facts independently verified by Codex, claims made only by Claude, tests Codex actually ran, and platform/filesystem conditions Codex could not test.

## 2. Mandatory preflight

1. Read the current root README.md and OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md on main. Root README is the canonical common governance document. Do not read the prohibited _AI_TEAM directory.
2. Read in full:
   - development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T2_IMPLEMENTATION.md on main;
   - development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md on the implementation branch;
   - development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md on the implementation branch;
   - development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md at the exact commit above;
   - development/PROMPT_CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md on main;
   - the Cycle 2 T1 implementation prompt, plan, clarification and report;
   - the relevant T3 implementation and R3 review reports, especially the accepted T3 Option A boundary and C-4 Windows notice-file gate.
3. Verify current implementation branch HEAD and ancestry. It must equal 58453cdd7be7aff4bcd586664c6ec744567182f8 at review start. Verify f90fd66b5249cf0a971c0db67a3399adb0758560 is the T2 code commit and the report commit is report-only. If the branch moved, inspect commit ancestry and exact file diffs. If new code changes exist beyond the named implementation commit, report the facts and do not silently substitute a different target. Stop if target identity is ambiguous.
4. Verify the complete diff from T2 parent/baseline to f90fd66b5249cf0a971c0db67a3399adb0758560; list every changed file and check for unexpected scope. Verify T2 report and plan match the code commit.
5. Verify the reviewed code is exactly what the report claims; do not infer test evidence from commits alone.

## 3. Owner decisions and fixed boundaries

- C2R1-01 through C2R1-09 must each be independently dispositioned. R1 marked C2R1-06 High and blocking; do not downgrade without evidence.
- C2R1-05 is a mandatory Windows NTFS acceptance gate. Four symbolic-link cases were not run by Claude because Windows returned WinError 1314: link to ordinary file, valid ATM DB, directory, and missing target. They remain unresolved unless Codex actually runs all four on Windows NTFS without skips. Linux results do not close this Windows gate.
- No privilege elevation, Developer Mode, ACL changes, system-setting changes, package installation, or bypass of security controls. Use only permissions and runtimes already available. If Windows symlink creation is not permitted, record each case as NOT RUN with exact error; do not claim pass or close the gate.
- Preserve the previously accepted T3 Option A database-folder race exactly within its documented boundary. Do not reopen that accepted residual risk merely because it exists; report only behavior exceeding the accepted boundary or inaccurate claims.
- Python 3.11+ remains the minimum; no new dependencies or silent runtime increase.
- The application remains simulation-only. No real Claude/Codex execution, subprocess/provider integration, network, credentials, billing, scheduler, automatic retries, in-app Git/GitHub, or deployment.
- No implementation changes are authorized for Codex.

## 4. Mandatory review: C2R1-01 — uncertain first COMMIT and operation protocol

Independently trace T1 (intent), T2 (mutation + applied transition), F (fence/abandonment), acknowledgement, migration, and recovery transactions.

For every COMMIT boundary, test/trace normal success; failure before persistence; persistence succeeds but COMMIT reports an error; outcome cannot be read; rollback fails or connection remains in transaction; process exits immediately before/during/after COMMIT; database becomes unavailable; fence fails; and a competing process/window obtains SQLite write lock before/after T2 or F.

Specifically prove that the first T1 intent COMMIT is unknown from before COMMIT until verified, not treated as an ordinary failure. Check durable row, local operation identity, UI message, write lock, restart reconstruction, second-window behavior, and no retry until authoritative reconciliation. Verify Operation.sent semantics: it must distinguish whether the actual mutation was sent, not merely whether intent creation was attempted.

Verify T2 can apply only the exact still-open token and F prevents a late T2 from mutating after abandonment. Competing T2/F transactions must produce one valid terminal outcome, never both, never a lost or duplicated mutation. A failed fence must never be treated as known failure. No guarantee may depend solely on in-memory flags, timestamps, callbacks, or process liveness.

Check project/task creation with duplicate identical user text, task assignment, all status changes, simulation start and outcome, interruption, recovery, and reentrant/direct GUI handlers.

## 5. Mandatory review: C2R1-02 / C2R1-03 — acknowledgement and rendered results

### Acknowledgement

Trace Store.acknowledge and all callers. Prove it cannot discard local UNKNOWN or open INTENT state; acknowledge an operation whose outcome is unresolved or not reconciled; acknowledge a token not included in the exact report being shown; clear local state before acknowledgement COMMIT is confirmed; partially acknowledge a batch if one token is invalid/open; or permit another write while an unresolved durable or local operation remains.

Test direct Store calls, not only GUI-filtered calls. Include open intent, unknown T1/T2/F, simulation outcome, applied and abandoned operations, acknowledgement COMMIT ambiguity, restart and multiple windows.

### Displayed set

Verify every unacknowledged result is represented in the visible, scrollable report, unresolved operations have priority, no fixed truncation hides a result, and acknowledgement happens only after the final startup refresh and complete render. Test more than four results, mixed with open intent, hidden window, failed first/second startup refresh, truncated/changed widget text, failure between drawing and acknowledgement, and restart. Confirm only tokens actually named in the final visible text are acknowledged. Consider whether another window covering the application is a limitation and ensure documentation does not claim that a person has read the message.

## 6. Mandatory review: C2R1-04 — identity, baseline, and integrity validation

Inspect schema v2, immutable baseline, operation-to-record mapping, indexes, triggers, and full validation.

Independently test duplicate/reordered/missing-first/missing-later/wrong-target/dangling project and task links; duplicate applied project/task references; mismatched normalized operation subject and project/task name/title; operation token format, subject length/printability and field types; baseline missing, duplicated, changed, or inconsistent with existing v1 records; event linkage, ordering, status transition, timestamps, and operation identity; corruption that occurs after the DB was opened and before a write; attempted SQL changes to protected rows and identity fields.

Verify the migration boundary correctly exempts only historical v1 rows, not new records or later corruption. Check that the n-th post-baseline applied creation maps to the n-th new record and that gaps/duplicates cannot be hidden by choosing the smallest surviving ID. Determine whether any deliberately consistent forgery is within or outside the documented threat model.

## 7. Additional mandatory adversarial review: SQL authorization trigger completeness

**This is an additional review focus identified during ChatGPT's preliminary source inspection. It is not a pre-judged defect. Prove or disprove it.**

In app/atm_app/store.py, inspect every trigger that authorizes changes using the connection-local SQL function atm_writer, and inspect the Python implementation and call lifecycle of that function.

Preliminary concern:
- tasks_update_authorized compares immutable identity/content fields and checks the announced status transition, but may not compare every mutable column. Specifically inspect assignee, result, error, updated_at (and every other column in the actual schema).
- tasks_insert_authorized checks the announced project/title/description but may not bind all inserted values to the active operation or expected initial row shape.
- events_insert_authorized checks task/status relation but may not constrain every event column (ID, timestamp, actor/details/other schema columns).
- Also inspect project insertion, operations insertion/update, baseline, and all delete/update prohibitions.

Do not stop at reading trigger text. Build adversarial disposable DB tests that execute direct SQL on a current authorized Store connection during a valid announced operation and try to smuggle extra column changes or additional rows into that same operation. Examples, adapted to actual schema:
- while applying a legitimate task status change, modify assignee, result, error, updated_at, title/description, project_id, or ID in the same UPDATE;
- create a task with unexpected assignee/result/error/timestamp or altered initial values during an announced task creation;
- insert an event with an unexpected ID, timestamp, or other non-announced fields;
- insert/update more than one project/task/event row using the same active token;
- exploit NULL semantics, SQLite IS/comparison behavior, INSERT OR REPLACE, conflict clauses, trigger order, nested triggers, or statement batching to bypass exact-row authorization;
- attempt to change operation result fields or acknowledge extra operations during another valid operation;
- invoke the writer announcement in an order different from the intended single mutation, including exception paths and stale announcement reuse.

For every case, record whether the DB rejects it, accepts it, or the test is inapplicable. If accepted, determine whether the mutation is outside the announced operation and whether it can violate invariants or alter data unexpectedly. Also verify the legitimate application SQL still works. Do not modify the source to test; use disposable copies/fixtures and direct test code only.

The authorization contract should be narrow: a token for one announced operation must authorize only the exact intended row(s), exact intended field changes, and exact operation state transition. A generic ability to write additional columns/rows during a legitimate operation is not sufficient. Evaluate whether the function is connection-local and whether any existing code path can register or retain stale authorization state across operations. State the threat model accurately: protection against old versions and application mistakes is not cryptographic protection against a process intentionally registering its own function or dropping triggers.

## 8. Mandatory review: C2R1-05 — Windows NTFS symbolic-link gate and notice-file safety

### Windows NTFS

Use the existing environment only. Attempt the four required cases individually:
1. symbolic link to an ordinary existing file;
2. symbolic link to a valid ATM database;
3. symbolic link to a directory;
4. symbolic link to a missing target.

For each, record OS, filesystem, Python version, exact command/test, whether link creation succeeded, whether the notice creation was attempted, result, and whether target bytes/database remained unchanged. If link creation fails with WinError 1314 or another permission error, classify NOT RUN; do not skip silently and do not claim the implementation passed.

Also inspect and, where possible, test regular files, empty files, valid DB, hardlinks, directories, junctions/reparse points, dangling junctions, collisions, concurrent creation, parent replacement, permission denial (without changing ACL), and injected write/flush/FlushFileBuffers/close/handle-transfer failures. Verify byte-for-byte preservation. Inspect ctypes signatures, share modes, CREATE_NEW, FILE_FLAG_OPEN_REPARSE_POINT, final path/parent identity checks, handle ownership and cleanup.

### Linux

If already available, test the implementation on ext4 with symlinks, hardlinks, collisions, concurrent writers, parent replacement, and existing-file byte preservation. Verify directory-FD/openat, O_CREAT|O_EXCL|O_NOFOLLOW, file fsync, directory fsync, and failure handling.

### Durability

Distinguish exclusive creation, write, flush, file sync, close, and directory-entry durability. Do not claim Windows directory-entry power-loss guarantees that have not been established. The DB operation record remains the source of correctness, not the notice file.

## 9. Mandatory review: C2R1-06 — legacy T1/T2/T3 windows after migration

This was the R1 High blocker. Reproduce independently, not merely by trusting Claude's LegacyTest.

- Verify exact legacy source snapshots used: T1 8a35c376..., T2 2d679154..., T3 dd4ad9cf... (confirm full SHAs/contents from Git).
- Use disposable v1 DBs and real separate processes. Open each legacy version's Store before migration, migrate with current T2, then attempt legacy Store methods and direct SQL writes.
- Test no open operation, open project/task intent, open simulation outcome, during current T2 application, after T2 completion, after current app restart, and relevant stale legacy GUI/window scenarios if safely feasible.
- Cover every table and all write routes, not only project/task creation. Assert failed legacy writes leave DB bytes and logical rows unchanged.
- Verify current v2 Store writes continue to work after each legacy refusal.
- Confirm the test actually fails against the old T1 implementation and passes against T2; independently reproduce the negative control if practical.
- Inspect SQLite connection function registration and trigger compilation behavior. Determine whether no such function: atm_writer is guaranteed before any write for all legacy SQL statements and all tables, or whether any legacy route bypasses triggers.
- State clearly that this is a compatibility fence against old ATM versions/application mistakes, not a defense against arbitrary hostile code that can register the function or alter schema.

Do not use a real/user DB. Do not alter source files.

## 10. Mandatory review: C2R1-07 — ambiguous migration outcome

Trace full migration protocol and verify three-valued result: verified migrated, verified unchanged v1, UNKNOWN. Inspect backup creation and independent verification, path/identity checks, sidecars, transaction boundaries, rollback/close behavior, and backup retention.

Adversarially test COMMIT persists then raises; COMMIT does not persist then raises; database unavailable after COMMIT; ROLLBACK fails; backup missing/corrupt/changed; original replaced or changed by another process; sidecar appears/disappears; process exits before/during/after COMMIT; errors while verifying original or backup; repeated startup while outcome remains unknown.

Verify the exact backup path is retained in every actionable failure message and no restore, overwrite, retry, or deletion is suggested until state is verified. Confirm v1 remains untouched without explicit consent and default UI answer is No. Verify all historical records survive migration and that old windows are fenced as required by C2R1-06.

Review T2's deviation: unreleased schema-v2 databases created by T1 without baseline are refused. Determine whether this is acceptable within the task's migration/recovery scope, whether a user could plausibly have data in such a DB, and whether the app explains the safe recovery path without implying that the older backup contains post-migration changes. Do not silently downgrade or alter the schema.

## 11. C2R1-08 / C2R1-09 and regression scope

- Verify resource/handle ownership through every Windows HANDLE → CRT descriptor → raw file → buffered file transition and Linux descriptor/file ownership. Inject failures at each handoff and close. Check final path length/buffer boundaries and whether an empty notice file may remain.
- Verify diagnostics never echo untrusted arbitrary DB values; retain useful record ID/field/reason. Verify timestamp parsing/strictness and compatibility with all previously released versions. Verify empty WAL/SHM handling and journal-mode checks.
- Review all changes to existing tests. Identify removed, weakened, skipped, or materially changed coverage; justify each. In particular inspect the Windows ACL-denial test now skipped and any test helpers that register atm_writer themselves.
- Verify Python 3.11+ compatibility, dependency set, simulation-only boundary, GUI behavior, and accepted T3 constraints.
- Inspect README claims against actual evidence. Distinguish single-record helpers from full DB validation. No unsupported durability, symlink, filesystem, platform, or GUI claims.
- Check for unintended file changes, secrets, generated DBs, temp files, network/subprocess features, or scope expansion.

## 12. Testing rules

1. Inspect available runtimes before running tests. Use only already installed compatible runtimes.
2. Run the full safe test suite where feasible, then targeted adversarial tests for every finding and the SQL authorization focus.
3. Never edit source, test, app documentation, or governance files. Never create patches. Temporary test scripts/fixtures are allowed only outside the repository and must use disposable synthetic data.
4. Do not install packages, change system settings/permissions, enable Developer Mode, elevate privileges, or start real agents.
5. Do not use any real/user database or external data.
6. Classify GUI evidence precisely: source inspection, fake-widget tests, automated actual Tk tests, headless tests, or manual visual inspection.
7. Record exact OS/build, filesystem, Python/SQLite versions, commands, test counts, pass/fail/error/skip counts and duration. Separate Codex-executed evidence from Claude-reported evidence.
8. A skipped/unavailable test is not a pass. Environment failure is not automatically an implementation defect.
9. Do not make network/provider calls or access credentials/secrets.

## 13. Findings and official verdict

At minimum, explicitly disposition:
1. C2R1-01 — uncertain first COMMIT and duplicate operation.
2. C2R1-02 — acknowledgement cannot discard unresolved state.
3. C2R1-03 — exact visible result set and acknowledgement timing.
4. C2R1-04 — project/task/event identity and baseline integrity.
5. C2R1-05 — Windows NTFS symbolic-link gate and notice-file safety.
6. C2R1-06 — old T1/T2/T3 windows after migration (High).
7. C2R1-07 — ambiguous migration.
8. C2R1-08 — handle ownership and cleanup.
9. C2R1-09 — diagnostics, timestamps, WAL and validation claims.
10. Additional SQL authorization trigger completeness focus in Section 7.
11. T2 schema-v2-without-baseline recovery deviation.
12. Any other defect or regression found.

Every finding must include unique ID, severity (Critical/High/Medium/Low), exact file/function/line, reproducible scenario or source/test evidence, impact, minimal correction, and whether it blocks acceptance or requires an owner decision.

Use only official statuses:
- APPROVED
- APPROVED WITH NOTES
- CHANGES REQUIRED
- REJECTED

Use APPROVED WITH NOTES only if no remaining issue requires owner decision. Use CHANGES REQUIRED for unresolved Medium/High findings or required owner decisions. Do not inflate severity. An unverified mandatory Windows gate must remain explicitly unresolved and must not be described as passed. A positive review verdict does not itself close the owner's mandatory C2R1-05 gate unless all four Windows cases were actually run and passed.

## 14. Required report

Prepare one complete Markdown report at:

development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md

Include review date; exact implementation commit, branch HEAD, parent/baseline, report blob SHA and ancestry; complete diff file list and scope verification; official verdict; finding-by-finding disposition for C2R1-01..09; detailed SQL authorization trigger analysis and adversarial test matrix/results; independent C2R1-06 legacy-process reproduction, including negative control if run; migration and UNKNOWN-state analysis; Windows symlink case table with PASS/FAIL/NOT RUN for each of four cases; exact Codex test evidence and separate Claude-reported evidence; GUI verification level; platform/filesystem gates passed, failed, unresolved; deviations and residual risks, including schema-v2-without-baseline; owner decisions required, with evidence, consequences, and options; explicit confirmation Codex changed no source/test/app-documentation/governance files.

## 15. Permissions and publication

The owner authorizes Codex to perform this independent review only, using already available tools/runtimes and synthetic temporary test data.

Codex may use git and GitHub CLI gh within this review. The owner's standing direct instruction authorizes automatic git add, git commit, and git push for the assigned task; this direct instruction overrides older generic README wording that requires separate approval for each commit/push. Do not ask the owner to approve each commit or push.

Publication boundary:
- Create branch review/autonomous-atm-cycle2-r2 from exact reviewed implementation branch HEAD 58453cdd7be7aff4bcd586664c6ec744567182f8.
- Commit and push only development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md to that review branch.
- Do not commit/push any source, tests, app README, governance documents, temporary files, or other artifacts.
- No PR, merge, deploy, release, branch-protection change, force-push, reset, rebase, amend, or history rewrite.
- Do not modify the implementation branch.
- Do not install tools, elevate privileges, change ACLs/system settings, enable Developer Mode, or bypass safeguards.
- Do not access secrets, provider accounts, credentials, API keys, or billing.
- Do not launch real Claude/Codex agents or add agent execution to the app.

Before publication, inspect the staged diff and ensure the only changed file is the required review report. If report publication is blocked, do not claim it was published; report the concrete blocker. If a commit/push error leaves its outcome ambiguous, verify the remote branch and commit before retrying.

All substantive findings and test evidence belong in the GitHub report, not chat. After successful publication, the only chat response must be:

ГОТОВО
and the direct GitHub report URL.

If publication is blocked, the chat response must contain only the concrete blocker and why it prevents publication.

## 16. Stop condition

This is Cycle 2 R2. After completing the independent review and publishing the report, stop. Do not ask Claude to fix findings, do not launch another Codex attempt, do not prepare T3/R3, do not merge or deploy. Wait for the owner's next explicit instruction.

Remember: this review itself consumes the R2 review slot even if interrupted or unresolved. Be concise, skeptical, and evidence-driven.