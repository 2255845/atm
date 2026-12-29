# T3 plan clarification — fail-closed handling of the new-database path race

**Task:** T3, plan-only clarification  
**Repository:** 2255845/atm  
**Branch:** `development/autonomous-atm-platform-t3`  
**Expected branch base:** `2e465faabdd32c1a33e1c153c2537614ddf76b08`  
**Current plan:** `development/AUTONOMOUS_PLATFORM_T3_PLAN.md`  
**Status:** Owner authorized this clarification and a revised plan only. This does **not** authorize implementation.

## 1. Required revision

The owner reviewed the T3 plan and identified an unresolved safety gap in section 7 (T3-04):

- A sidecar may appear after the final check but before SQLite first accesses the path; SQLite may then process it.
- A non-cooperating process may write to the same empty file concurrently.
- The `-atm-init` sentinel coordinates ATM instances only. It does not lock out unrelated programs.
- Repeating path/sidecar checks does not eliminate a check-to-use race.

Revise the plan so it does not describe this race as eliminated unless the proposed mechanism actually guarantees that claim on the relevant platform.

## 2. Fail-closed requirement

For a missing or confirmed zero-byte database path, ATM must not allow SQLite to initialize or open the path if it cannot establish that the exact file and its sidecar state remain safe through the handoff to SQLite.

If the standard-library-only design cannot provide that guarantee against a non-cooperating process on a supported platform, define an explicit fail-closed policy. It is acceptable for the application to refuse creation/opening in that situation and explain the limitation to the user. Do not trade safety for availability.

In particular:

- Do not let SQLite inspect, recover, delete, overwrite, or otherwise process a sidecar that appeared during the initialization race.
- Do not write ATM schema/identifiers into a file that may have been replaced by another file or database.
- Do not claim that an advisory lock, sentinel file, repeated stat, open descriptor, or file-identity comparison excludes arbitrary non-cooperating processes unless the platform semantics actually support that claim.
- Distinguish coordination between two ATM instances from protection against unrelated processes.
- Do not silently downgrade to a weaker check-and-hope path.
- If a safe portable guarantee is impossible, document precisely which cases are refused and why. A clear refusal is preferable to opening a potentially foreign or journal-bearing path.

The revised plan must identify the exact boundary at which SQLite is first permitted to touch the path, and demonstrate why the chosen policy is safe up to that boundary. If the policy cannot establish that safety, it must refuse before that SQLite call.

## 3. Preserve existing behavior and data

The revised design must retain the T2 protections:

- A nonexistent path may be considered for new-database creation only under the revised safe policy.
- A pre-existing zero-byte file requires informed confirmation and must not be silently initialized.
- For an empty/uninitialized path, any pre-existing or newly detected `-journal`, `-wal`, or `-shm` sidecar causes refusal; none may be opened, deleted, renamed, overwritten, or modified by ATM.
- Preserve byte-for-byte contents of the database path and all sidecars on refusal.
- Do not alter, delete, rename, or overwrite a user's existing database or sidecar to resolve a race.
- Keep ordinary, non-empty existing ATM databases working. Do not reject valid SQLite recovery sidecars for an existing non-empty ATM database merely because sidecars exist; clearly separate existing-database recovery from empty-path initialization.
- Keep Python 3.11+ as the minimum and use only already-installed runtimes. No package/runtime installation or system/environment changes.

## 4. Required design analysis and tests in the revised plan

The revised plan must:

1. Explain the guarantees and limitations separately for Windows and POSIX/Linux, including path replacement, open-handle behavior, file identity, and sidecar creation.
2. State whether any locking mechanism is cooperative/advisory or actually excludes unrelated processes. Do not overstate portability.
3. Identify the exact sequence of operations from user confirmation through file creation, any byte initialization, and the first SQLite access.
4. Define the fail-closed outcome for every race that cannot be excluded. State the user-facing message and whether the user must choose another path or retry after external interference stops.
5. Add deterministic tests for:
   - replacement with a different empty file during the confirmation/initialization window;
   - replacement with a foreign/non-ATM database;
   - each of `-journal`, `-wal`, and `-shm` appearing at each relevant pre-SQLite boundary;
   - a second ATM instance attempting initialization;
   - a non-cooperating writer or path manipulator where the test environment can model it;
   - refusal preserving the exact bytes of the database path and all sidecars;
   - ordinary existing non-empty ATM databases, including legitimate recovery-sidecar behavior.
6. Explicitly label tests that simulate a race versus tests that prove an operating-system guarantee. Do not claim the former proves the latter.
7. Update performance/availability tradeoffs if the safer policy changes the ability to create a database on a platform or filesystem.

Do not add platform-specific locking or dependencies merely to make the plan appear complete. If a proposed mechanism is platform-specific, state that fact and define behavior on platforms where it is unavailable.

## 5. Scope and permissions

At this stage Claude is authorized only to:

- Read the canonical root README, owner decisions, T3 assignment, current T3 plan, and relevant T2/R2 artifacts.
- Update `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` on the existing T3 branch with the revised analysis.
- Commit and push that plan-only change to `development/autonomous-atm-platform-t3`.
- Verify the resulting branch HEAD, ancestry, changed-file list, and plan URL.

No application source, tests, application documentation, or implementation report may be changed in this plan-only step. Do not begin implementation, do not start Codex R3, and do not create a PR, merge, or deploy.

The existing T3 implementation assignment and approved scope remain otherwise unchanged. The owner has authorized `git` and GitHub CLI `gh` within this task's boundaries. This does not expand the scope or grant any additional commit/push/merge/deploy permission.

All work products and blockers must be published to GitHub. In chat, respond only with `ГОТОВО` and the direct URL to the revised plan, or state the concrete publication blocker and its reason.

After publishing the revised plan, stop and wait for a separate explicit owner decision.