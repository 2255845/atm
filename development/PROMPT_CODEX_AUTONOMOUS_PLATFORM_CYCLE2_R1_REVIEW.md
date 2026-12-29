# Codex Cycle 2 R1 — Independent review of ATM Cycle 2 T1 implementation

**Language:** English  
**Repository:** `2255845/atm`  
**Reviewer:** OpenAI Codex — independent reviewer only  
**Review cycle:** Cycle 2, R1 (the first Codex review of Cycle 2)  
**Implementation branch:** `development/autonomous-atm-cycle2-t1`  
**Exact implementation commit:** `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa`  
**Expected branch HEAD at task preparation:** `[VERIFY CURRENT HEAD BEFORE REVIEW]`  
**T3 baseline / parent of implementation:** `7f74af5815d85f1741f62232a900727b6d29c548`  
**T1 implementation report:** `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_REPORT.md` on the implementation branch (blob SHA `a10785700fdc2669a343e1e102301be478bda43e`)  
**Required report path:** `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md`

## 1. Purpose and review independence

Perform a skeptical, evidence-based independent review of the Cycle 2 T1 implementation. The review must determine whether the two owner-mandated R3 Medium findings are actually fixed, whether the implementation meets the approved Cycle 2 T1 assignment and clarification, and whether it introduces regressions or unacceptable data-integrity/security risks.

Codex is the reviewer, not the implementer.

Do not trust Claude's report, test names, test counts, claimed mutation experiments, or conclusions without tracing the implementation and test evidence. Distinguish:
- facts independently verified by Codex;
- claims made only by Claude;
- tests Codex actually ran;
- platform/filesystem conditions Codex could not test.

## 2. Mandatory preflight

Before reviewing:

1. Read the current root `README.md` on `main` and `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` on `main`. The root README is the canonical common governance document. Do not read the prohibited `_AI_TEAM` directory.
2. Read in full:
   - `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T1_IMPLEMENTATION.md` on `main`;
   - `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN.md` and `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN_CLARIFICATION.md` on the implementation branch;
   - `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_REPORT.md` on the implementation branch;
   - the relevant T3 implementation report and R3 review report;
   - the Cycle 2 owner decisions for R3-03a and R3-03b.
3. Verify the implementation branch's actual current HEAD and ancestry. Confirm that commit `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa` is the code implementation commit and identify any later report-only commit(s). If the branch moved or contains additional code commits, report the exact facts and review the exact code commit above unless doing so would make the target ambiguous; if ambiguous, stop and report a blocker.
4. Verify the complete diff from T3 baseline `7f74af5815d85f1741f62232a900727b6d29c548` to the exact implementation commit. The expected code-change files are:
   - `app/README.md`
   - `app/atm_app/gui.py`
   - `app/atm_app/model.py`
   - `app/atm_app/service.py`
   - `app/atm_app/store.py`
   - `app/tests/test_core.py`
   - `app/tests/test_gui.py`
   - `app/tests/test_operations.py`
   Confirm the actual list; do not assume it.
5. Verify the T3 baseline, approved Cycle 2 plan/clarification, and implementation assignment are consistent. If required material is missing or the branch/commit cannot be verified, stop and document the blocker rather than guessing.

## 3. Owner decisions — mandatory and non-negotiable

The owner explicitly decided:

- **R3-03a — FIX.** Resolve uncertain COMMIT outcomes reliably. Before an outcome is known, prevent retry; preserve operation identity/intent; distinguish confirmed saved, confirmed not saved, and unresolved/unknown. Cover project/task creation, simulation start and outcome, and all other mutations sharing the mechanism.
- **R3-03b — FIX.** Use isolated safe emergency-notice creation: exclusive creation, no overwrite, no following links, safe refusal on ambiguity/errors, and byte-for-byte preservation of existing files/databases.
- Both findings remain blocking until independently verified. Owner acceptance of residual risk is not authorized.
- The accepted T3 Option A database-folder race remains accepted within its previously documented boundary. Do not reopen that exact accepted residual race merely because it exists; do report any implementation behavior that exceeds the accepted boundary or misrepresents it.
- Python 3.11+ remains the minimum. No new dependencies or silent runtime increase.
- The app remains simulation-only. No real Claude/Codex execution, subprocess/provider integration, network, credentials, billing, scheduler, automatic retries, in-app Git/GitHub, or deployment.
- No implementation changes are authorized for Codex.

## 4. Highest-priority review: R3-03a / durable operation protocol

Review this as a state-machine and transaction-ordering problem, not merely a set of unit tests.

### 4.1 Every COMMIT boundary

Trace separately:
- T1: durable intent transaction;
- T2: mutation plus transition to `applied`;
- F: fence transaction that resolves/abandons an open intent;
- acknowledgement transaction;
- schema migration transaction;
- any additional transaction in startup/recovery/UI refresh.

For every transaction, determine what the app does if:
- COMMIT succeeds normally;
- COMMIT fails before persistence;
- COMMIT actually persists but reports an error;
- COMMIT outcome cannot be read;
- rollback fails or the connection remains in a transaction;
- process exits/crashes immediately before, during, or after COMMIT;
- the fence itself fails;
- database access is temporarily unavailable;
- another ATM process/window obtains the SQLite lock before or after the fence.

Do not assume that T1 is harmless because it “only writes an intent.” A persisted T1 intent is durable state and its outcome must be resolved. In particular, inspect the implementation and tests around the current T1 error path. The earlier ChatGPT inspection identified a potential gap: `_transaction()` sets the in-memory unknown state only when `applying` is supplied (T2), while `_intend()` runs T1 without that parameter; the current test `test_nothing_can_be_changed_until_the_answer_is_known` appears to encode `unknown = number > 1`. Independently determine whether this is a real defect, whether another mechanism fully closes it, and whether the test is testing the correct failure semantics. Do not accept this concern blindly; prove or disprove it from code and adversarial tests.

### 4.2 Intent and fence correctness

- Verify exactly one open intent is enforced across processes, not only in one Store instance.
- Verify that T2 can apply only the exact still-open token and that a fence can prevent a late T2 from mutating after abandonment.
- Verify ordering under competing T2/F transactions: whichever obtains the database write lock first must produce one valid terminal outcome, never both, never a lost or duplicated mutation.
- Verify no stale in-memory state can unlock writes while the database still contains an unresolved intent.
- Verify a failed fence cannot be interpreted as a known outcome.
- Verify process restart reconstructs the right state from durable database rows; no correctness guarantee may depend solely on in-memory flags, callbacks, timestamps, or process liveness.
- Verify the operations table constraints/triggers and full integrity validation reject illegal transitions, duplicate tokens, multiple open intents, missing/mismatched linked records, invalid operation order, and malformed values.
- Verify operation acknowledgement occurs only after a fully successful UI refresh and does not erase unresolved state.
- Verify duplicate operations with identical user text remain distinct by token and stale-window protection does not incorrectly block intentional operations after a successful refresh.

### 4.3 Simulation lifecycle

Trace simulation start and outcome as separate durable operations:
- start saved, outcome not yet attempted;
- outcome saved;
- outcome COMMIT ambiguous;
- process exit/restart between start and outcome;
- fence races with outcome;
- duplicate clicks/keyboard activation/reentrant callbacks;
- refresh/notification failure after either transaction.

The UI and stored history must never imply that the outcome was saved when only the start was saved, or imply that nothing was saved when the start or outcome may have committed.

### 4.4 GUI/service lock behavior

Trace every mutation route through service and GUI:
- project creation;
- task creation;
- assignment;
- simulation start;
- successful outcome;
- failed outcome;
- interruption;
- operation recovery/settlement;
- acknowledgement.

Check all fallible UI steps after a commit: snapshot read, list rendering, selection restoration, text/input cleanup, details/history rendering, notification, button restoration. Confirm writes remain blocked until the saved operation is resolved and a complete validated UI refresh has succeeded. Button disabled state is not a safety boundary; test direct handlers and reentrant callbacks too.

## 5. R3-03b / emergency notice file safety

Independently inspect and, where possible, test the Windows and Linux implementations.

### Windows NTFS / Win32

Inspect exact ctypes declarations, handle lifetime, access/share flags, creation disposition, reparse-point handling, final path validation, parent-directory identity validation, conversion to Python file object, write/flush/fsync/close behavior, and error cleanup.

The implementation assignment required adversarial Windows NTFS coverage, including:
- regular existing files;
- existing valid ATM database;
- hardlinks;
- directories;
- junctions/reparse points;
- symbolic links to files, database files, folders, and missing targets;
- name collision/concurrent creation;
- parent/path replacement;
- permission denial;
- write, flush, FlushFileBuffers/fsync, and close failures;
- byte-for-byte preservation of all existing targets and databases.

The T1 report says four Windows symbolic-link cases are NOT VERIFIED because the environment lacked permission. Independently determine which tests actually ran and whether any safe alternative evidence exists. Do not mark the Windows gate passed based on source inspection or Linux tests. Do not install tools, enable Developer Mode, change system settings, or alter privileges. If the necessary NTFS test environment is unavailable, state the gate as unresolved with exact missing cases.

Check for a race where the parent directory is replaced between the initial path/identity check and CreateFileW. Determine whether the returned handle proves the newly created file resides in the intended directory and whether any intermediate reparse point can redirect creation. Check whether a failure after exclusive file creation can leave a partial or empty notice file and whether this is safe and accurately documented.

### Linux

Verify use of directory file descriptor and `openat` semantics with `O_CREAT | O_EXCL | O_NOFOLLOW`, directory identity checks, file descriptor lifetime, file fsync, directory fsync, and failure handling. Test symlinks, hardlinks, collisions, concurrent writers, parent replacement, and existing-file byte preservation in disposable temporary directories.

### Durability claims

Distinguish successful exclusive file creation, successful write, flush, file fsync/FlushFileBuffers, close, and directory-entry durability. Do not allow the app README or report to imply Windows directory-entry power-loss guarantees that have not been established. The operation row in the database, not the notice file, must remain the source of correctness.

## 6. Schema v2 and v1-to-v2 migration

Review the complete migration path:
- v1 remains read-only until explicit owner/user consent;
- default UI answer is No;
- backup is created before original mutation, using no-overwrite semantics;
- backup is independently verified as a complete valid ATM database and byte-identical to the captured original image;
- refusal/ambiguity leaves the original unchanged;
- original file identity/content is rechecked while appropriate locks are held;
- migration is transactional and preserves all v1 records and semantics;
- interrupted/ambiguous migration COMMIT is resolved without corrupting the original or silently treating an unknown state as success/failure;
- backup collision, sidecars, concurrent ATM windows/processes, permissions, hardlinks, path replacement, and failures at each step are handled safely;
- a crash at each migration boundary leaves a diagnosable state and a usable verified backup;
- T3 old-window compatibility is tested or honestly qualified. Do not assume T3 windows recheck schema version if code does not do so.
- no backup is overwritten or silently deleted; cleanup does not destroy the only recoverable copy.

Inspect whether opening a v1 DB to determine migration state itself changes it (journal/sidecar effects). Check all transaction and connection-close paths, especially ambiguous COMMIT.

## 7. Full regression, compatibility, and security review

Review the complete T3-to-Cycle2 T1 diff and test changes:
- preserve all relevant T3 integrity validation and database identity protections;
- preserve T2/T1 behavior except where explicitly superseded;
- verify task state transitions, project/task/event ownership, event order and IDs;
- verify corrupt database and malformed field diagnostics;
- verify no silent repair or data rewrite;
- inspect all exception paths and SQLite connection/transaction cleanup;
- inspect GUI usability and recovery messaging, long text/history, accessibility, and keyboard/direct-handler paths;
- inspect cross-process behavior on Windows and Linux;
- inspect tests removed or weakened from T3; determine whether prior coverage was legitimately superseded or lost;
- check no unsafe file/path operations, accidental overwrite, data loss, unbounded resource use, or information disclosure in diagnostics;
- verify no new dependency, no minimum Python increase, no subprocess/network/provider/real-agent feature, and no scope expansion.

The implementation report claims 107 Windows tests and 69 Linux core tests. Treat these as author-reported until independently reproduced. Record exact Codex runtime, Python/SQLite versions, OS/filesystem, command, pass/fail/error/skip counts, and duration. Do not claim a platform or filesystem was tested unless actually tested. Do not use any real/user database; use disposable synthetic temporary databases only. Do not install dependencies or modify the environment.

## 8. Required findings and disposition

At minimum, explicitly disposition:

1. R3-03a — uncertain COMMIT outcome / duplicate operation.
2. R3-03b — unsafe emergency notice file.
3. T1-specific concern: uncertain T1 intent COMMIT and whether the current tests incorrectly assume T1 is not ambiguous.
4. T1-specific concern: Windows parent-directory/reparse-point validation and the unverified symbolic-link gate.
5. Migration correctness and crash/ambiguous COMMIT handling.
6. Cross-process intent/fence ordering and stale-window behavior.
7. T3 regression and compatibility.
8. Any additional defect found.

Every finding must have:
- unique ID (e.g. C2R1-01);
- severity: Critical / High / Medium / Low;
- exact file/function/line or precise code location;
- reproducible scenario or concrete source/test evidence;
- impact;
- minimal recommended correction;
- whether it blocks acceptance or requires an owner decision.

Use the official statuses only:
- `APPROVED`
- `APPROVED WITH NOTES`
- `CHANGES REQUIRED`
- `REJECTED`

Use `APPROVED WITH NOTES` only if no remaining issue requires owner decision. Use `CHANGES REQUIRED` for unresolved Medium/High findings or required owner decisions. Do not inflate severity. An unverified mandatory acceptance gate must be clearly stated and must not be described as passed.

## 9. Testing and evidence rules

1. Inspect available runtimes before running tests. Use only already installed compatible runtimes.
2. Run the full safe test suite where feasible, then targeted adversarial tests for transaction ordering, T1/T2/F COMMIT failures, restart recovery, multi-process races, migration crash points, and notice-file safety.
3. Never edit source or test files. Never create patches. Never run destructive tests against the repository, a real/user database, or external data.
4. Do not install packages, change system settings/permissions, enable Developer Mode, or start real agents.
5. Clearly classify GUI evidence: source inspection, fake-widget tests, automated actual Tk tests, headless tests, or manual visual inspection.
6. Separate Codex-executed test evidence from Claude-reported evidence.
7. If a test cannot be run, state exactly why and what remains unverified. A skipped or unavailable test is not a pass.
8. A test failure caused by the review environment must be distinguished from an implementation defect.

## 10. Required review report

Prepare one complete Markdown report at:

`development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md`

It must include:
- review date;
- exact implementation commit SHA, branch HEAD, baseline SHA, and report blob SHA;
- preflight/ancestry/diff-scope verification;
- official verdict;
- findings grouped by the objectives above;
- explicit disposition of R3-03a and R3-03b;
- explicit analysis of the T1 COMMIT ambiguity concern;
- migration and cross-process race analysis;
- exact Codex test evidence and separate Claude-reported test evidence;
- GUI verification level;
- platform/filesystem gates passed, failed, or unresolved;
- owner decisions required, with evidence, consequences, and options;
- explicit confirmation that Codex changed no source/test/documentation files.

## 11. Permissions and publication boundary

The owner authorizes Codex to perform this independent review only, using already available tools/runtimes and synthetic temporary test data.

Codex may use `git` and GitHub CLI `gh` only within the assigned read-only review and local report-preparation scope.

**Not authorized:**
- modifying source, tests, app documentation, governance documents, or any file other than the local review report;
- fixing findings or preparing implementation patches;
- creating or changing remote branches;
- any commit or push;
- PR creation, merge, deploy, release, or branch-protection changes;
- force-push, reset, rebase, amend, history rewrite, destructive Git operation;
- package/runtime installation, system/environment/permission changes;
- provider accounts, credentials, API keys, billing, network-facing tests, or real agent execution.

Prepare the report locally in the review workspace. **Stop before any commit, push, or remote publication.** Do not attempt to publish it without a separate explicit owner authorization. Report the exact publication blocker and wait. Do not substitute a chat summary for the required report.

All substantive findings and test evidence belong in the report, not in chat. If publication has not been separately authorized, the chat response must be only the concrete blocker and why it prevents publication. If the report is later published under a separate owner authorization, the chat response must be only `ГОТОВО` and the direct GitHub report URL.

## 12. Stop condition

This is Cycle 2 R1. After completing the independent review and preparing the report, stop. Do not ask Claude to fix anything, do not launch another Codex attempt, do not start T2/R2, and do not merge/deploy. Wait for the owner's next direct instruction.
