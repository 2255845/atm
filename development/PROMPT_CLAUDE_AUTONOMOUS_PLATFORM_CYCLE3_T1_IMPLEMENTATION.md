# Claude Code — ATM Cycle 3 T1 Implementation

## Authorization and task status

The owner has explicitly:
- approved D-4: database format version 3, including a consent-based migration from version 2 to version 3 and a verified backup before any migration change;
- authorized implementation of the clarified Cycle 2 T3 plan by starting Cycle 3;
- authorized automatic `git add`, `git commit`, and `git push` for files within this task's scope. This direct owner instruction overrides older generic README wording requiring separate approval for each commit or push.

This is **Cycle 3, Claude task T1**, the first implementation task in the new cycle. The task is implementation, not another planning exercise. Work only within the scope below.

## Repository and exact baseline

- Repository: `2255845/atm`
- Source branch: `development/autonomous-atm-cycle2-t1`
- Exact source HEAD: `1244b2b1457f0b0612eb329e4edf19f1770d077d`
- This commit contains the reviewed Cycle 2 T3 plan and its clarification.
- Create a new branch: `development/autonomous-atm-cycle3-t1`, starting from that exact commit.
- If the source branch HEAD is not exactly the expected SHA, or the new branch already exists with a different history, stop and report the exact mismatch. Do not rebase, force-push, or overwrite an existing branch.

Read before changing code:
1. `README.md` (canonical team governance; do not edit it).
2. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` (do not edit it).
3. `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md`.
4. `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md`.
5. `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION_REPORT.md`.
6. `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md`.
7. Relevant source, tests, and `app/README.md`.

Do not read or use the prohibited `_AI_TEAM` directory.

## Objective

Implement the reviewed T3 plan as amended by the clarification. The clarification supersedes conflicting parts of the original plan:
- R2-02: use the Presenter/Receipt design in clarification section A, not caller-supplied `acknowledge(shown, displayed)`.
- R2-05: implement database format v3 and persistent database triggers as in clarification section B.3, not the original TEMP-trigger design.
- D-4 is approved.
- D-1 remains: any schema-v2 database without a trustworthy baseline is preserved unchanged and refused; no repair, downgrade, overwrite, restore, conversion, or export.
- D-2 remains unresolved: the four Windows NTFS link tests must not be marked passed unless they actually run and pass under an already-authorized account.
- The accepted Cycle 1 Option A residual database-folder race remains accepted and must not be silently expanded or represented as eliminated.

Implement and test all applicable findings from the reviewed plan:
- R2-01 — operation lifecycle and ambiguous transaction outcomes.
- R2-02 — GUI-owned display acknowledgement integrity.
- R2-03 — no unlock/editing until the complete startup report is successfully rendered and reconciled.
- R2-05 — full-row write authorization and old-process compatibility through schema v3.
- R2-06 — explicit migration SUCCESS / FAILED / UNKNOWN outcomes with preserved backup path.
- R2-07 — safe handling of invalid UTF-8 and safe diagnostics.
- R2-08 — preserve databases without a baseline unchanged and refuse migration.
- R2-09 — correct filesystem and compatibility documentation.
- C2R1-05 / C-4 — keep the four Windows NTFS symbolic-link cases as an explicit gate; execute only if the current environment already has the required permission.

## Scope of implementation

Follow the plan and clarification closely. Do not redesign unrelated architecture.

### R2-01 — durable operation lifecycle

Implement the phase-based operation lifecycle from plan section 4.1. Review every write path and GUI message:
- distinguish confirmed, unresolved, and settled outcomes;
- never tell the user an operation was not saved while its transaction or COMMIT outcome is unresolved;
- do not expose an uncertain start as a confirmed open intent;
- prevent duplicate task/project creation on retry after an ambiguous COMMIT;
- preserve enough durable state to reconcile after restart;
- handle failures before and after each statement, COMMIT, ROLLBACK, and fence.

### R2-02 and R2-03 — Presenter and render receipt

Implement clarification section A:
- add the narrow Presenter component/module;
- Store must not expose the old public bare-token acknowledgement method;
- only the intended App-owned rendering path may obtain/use the Presenter;
- Presenter invalidates the previous receipt before rendering, writes the report, reads the exact text back, and issues a receipt only after successful equality and visibility checks;
- receipt binds the exact report, lines, tokens, and states;
- Presenter rejects fabricated, stale, cross-report, cross-store, hidden-surface, or changed-text receipts;
- Store independently validates the operation identity, final state, and current persisted state transactionally before changing acknowledgement flags;
- local state changes only after COMMIT;
- a failure or partial render leaves results pending and the UI locked;
- do not claim that a person has read or understood the report. The receipt only records successful completion of ATM's intended display path.

Keep the in-process threat boundary honest: this is protection against accidental misuse within ATM, not a security boundary against hostile code in the same Python process.

### R2-05 — schema v3 and old-process boundary

Implement clarification section B.3:
- schema version 3;
- persistent triggers in the database file, not TEMP triggers;
- register the required connection-local functions before any use of a new-version connection;
- add the eight described AFTER INSERT / AFTER UPDATE triggers for projects, tasks, events, and operations, passing all columns to the row-comparison function;
- implement the full Change/row contract from plan section 4.4;
- ensure every relevant write is announced exactly and transactionally, with no missing, extra, duplicate, or altered row;
- before COMMIT verify every announced change happened exactly once and all expected changes are accounted for;
- ensure the existing schema-level deletion protections continue to work and that INSERT OR REPLACE cannot bypass the contract;
- verify all four tables and baseline protections, not merely the happy-path task insert.

The version-3 boundary must reject writes from all older ATM builds identified in the clarification, including a C2-T2 process that opened the database before migration and remains running. Do not rely only on the old process voluntarily checking the version. The database itself must reject the old process because it lacks the required new connection-local function.

The exact old-build matrix and tests are in clarification B.2/B.4. Add the exact C2-T2 legacy fixture/copy required by the plan without modifying its historical behavior. Test each legacy process in its own process with a connection opened before migration. Check the file bytes and all relevant rows after every refused attempt. Test direct SQL INSERT, UPDATE, DELETE, and REPLACE as specified. Test retry after refusal and confirm new-version writes still work.

**Important design verification:** the clarification proposes eight AFTER INSERT/UPDATE triggers and relies on existing schema protections for deletion. Inspect the actual schema before implementation. Prove with tests that DELETE and INSERT OR REPLACE from every legacy process are rejected and leave the database unchanged. If the proposed trigger set does not enforce this, do not weaken the acceptance test or silently assume it does; implement the smallest compatible database-level protection and document it. Any change to the agreed schema/migration boundary beyond this necessary enforcement must be reported for owner review.

### R2-06 — migration outcomes

Implement the Migration result model and flow from plan section 4.5, amended for migrations to v3:
- support the approved v2→v3 migration;
- retain the existing v1 migration safeguards: explicit consent with default No and verified backup before any change;
- any new migration path must never replace or overwrite the original file;
- after a backup has been created, preserve its exact full path in every result and error message;
- distinguish SUCCESS, FAILED, UNKNOWN based on fresh verification of the original and backup;
- contain errors from COMMIT, ROLLBACK, connection close, fresh verification, and message/window handling;
- never automatically restore, retry, downgrade, delete, rename, or overwrite a database after UNKNOWN;
- keep the database and backup paths available to the user.

The clarification proposes v1→v3 in one migration path. Preserve the existing v1 consent and verified-backup guarantees exactly. If implementing a direct v1→v3 path would change existing backup semantics or introduce a materially new data-handling behavior beyond those guarantees, stop that subpart and report the concrete decision needed; continue independent work. Do not invent a recovery path.

### R2-07 — text and diagnostics

Implement safe invalid-UTF-8 handling and diagnostics as in plan section 4.6:
- invalid UTF-8 text must remain safely identifiable as bytes;
- errors must identify record and field without exposing stored payload;
- sanitize SQLite and chained exception diagnostics;
- ensure logs and stderr do not leak marker payloads;
- cover all text readers and migration/recovery validation paths in scope.

### R2-08 — no-baseline databases

Preserve the owner's decision:
- detect a schema-v2 database without a trustworthy baseline before offering migration;
- refuse it without changing a single byte;
- do not ask for consent to migrate it;
- do not repair, downgrade, convert, overwrite, restore, or export it;
- explain that a v1 backup, if one exists, does not contain later v2 data, and that some such databases may have no backup at all.
Use synthetic databases only.

### R2-09 — documentation

Update only `app/README.md` as required by plan and clarification:
- document schema v3 and the v2→v3 migration;
- accurately describe old-window behavior and the new version boundary;
- correct filesystem claims and preserve the accepted residual folder-race wording;
- accurately describe backup, UNKNOWN, and no-baseline behavior.
Do not edit root governance README or owner-decision documents.

## Mandatory acceptance tests

Use the full test matrices from:
- plan sections 7.1 and 7.2;
- clarification A.5;
- clarification B.4 (B1–B12);
- plan section 8 for the four Windows NTFS link cases.

Do not reduce or weaken existing tests to make the suite pass. When replacing old tests (for example bare Store acknowledgement tests), preserve their coverage and document each change.

At minimum, explicitly test:
- every R2-01 failure boundary, ambiguous COMMIT saved/lost, restart reconciliation, retry and duplicate prevention;
- all Presenter receipt forgery/mismatch/staleness/render-failure cases A1–A10;
- actual Tkinter rendering failures, partial text, hidden window, refresh, long Unicode content, 1/5/200 reports, and disabled controls while incomplete;
- every mutable column in every row contract, one altered column at a time, missing/extra rows, duplicate rows, wrong target, missing trigger, DELETE and REPLACE;
- C1-T1, C1-T2, C1-T3, C2-T2 old processes held open across migration, all specified write paths, retry, concurrent new-version writes, and unchanged database bytes after refusals;
- v2→v3 migration success/failure/unknown with injected errors and preserved backup path;
- v1 migration safeguards and no-baseline v2 refusal with byte-for-byte unchanged file;
- invalid UTF-8 in all text columns and diagnostics;
- all four NTFS symlink cases as four separate test methods, but only run them if the current Windows account already has the required right. Do not elevate, change ACLs, enable Developer Mode, or use workarounds.

### Environment and evidence rules

- Python 3.11 remains the minimum. No new dependencies.
- Run all available applicable test suites and report exact commands, OS/build, Python version, SQLite version, pass/fail/error/skip counts.
- Run real Tkinter GUI tests where the environment supports them. State clearly if tests were automated widget interactions or manual visual inspection; do not imply manual inspection unless performed.
- Run Linux and Windows suites only where those environments are actually available. Do not claim a platform was tested if it was not.
- A skipped test is NOT RUN, not passed.
- The four NTFS symlink cases remain an open release gate unless all four actually pass on NTFS under an account that already has permission.
- Do not use real user databases, personal files, production data, or external services.

## Allowed files and change boundary

Expected implementation areas:
- `app/atm_app/model.py`
- `app/atm_app/store.py`
- `app/atm_app/gui.py`
- new `app/atm_app/presenter.py` (or the smallest justified equivalent)
- `app/atm_app/service.py` only if required by the plan
- `app/tests/**`, including the exact C2-T2 legacy fixture under `app/tests/legacy/`
- `app/README.md`
- required task report: `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md`

Do not modify:
- root `README.md`;
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`;
- historical Cycle 1/Cycle 2 reports or prompts;
- files outside the implementation areas above, except the required report.
If a necessary file falls outside this list, stop and ask before changing it.

## Non-negotiable project constraints

- Simulation-only. No real Claude/Codex execution from ATM.
- No subprocess integration, network/provider calls, credentials, billing, scheduler, in-app Git/GitHub, or deployment.
- No new dependencies.
- No system changes, installations, elevation, Developer Mode, ACL changes, or permission workarounds.
- Do not open or modify real user databases.
- Do not claim power-loss guarantees, hostile-process protection, or human-read confirmation.
- Preserve the accepted Option A database-folder race as an explicit residual limitation.
- Do not merge, create a PR, release, or deploy.

## Git and publication

- Use only branch `development/autonomous-atm-cycle3-t1`, created from exact source commit `1244b2b1457f0b0612eb329e4edf19f1770d077d`.
- Git and GitHub CLI (`git`, `gh`) are authorized within this task.
- The owner explicitly authorizes automatic `git add`, `git commit`, and `git push` for the scoped files in this task. This direct instruction overrides older generic README wording requiring separate approval for each commit/push.
- Commit and push the implementation and report to the named branch.
- Do not push to main or another branch. No force-push, PR, merge, release, or deploy.
- Do not include unrelated changes. Before committing, inspect `git status` and the complete diff; commit only allowed files.
- Record exact source HEAD, branch, implementation commit SHA, changed-file list, and test evidence in the report.

## Required report

Create `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md` containing:
1. exact baseline and resulting commit SHA;
2. implementation summary mapped to each finding;
3. every changed file and reason;
4. migration behavior, consent, backup verification, and no-baseline behavior;
5. old-build compatibility matrix and exact results;
6. Presenter threat model and acknowledgement semantics;
7. tests with exact commands and environment versions/counts;
8. GUI test type and limitations;
9. NTFS link cases individually marked PASS / FAIL / NOT RUN, with exact errors;
10. unresolved defects, risks, owner decisions, and release gates;
11. explicit statement that Claude's self-test is not independent Codex review.

## Stop conditions

Stop the affected subtask and report if:
- branch/base does not match exactly;
- implementation would require a dependency, system change, permission change, real user database, or action outside scope;
- a design contradiction requires a new owner decision;
- a migration could overwrite, downgrade, repair, or silently change data;
- a test failure suggests possible data loss and cannot be safely isolated.

Continue independent in-scope work when possible; do not silently make an unauthorized design choice.

After committing and pushing the implementation and report, stop. Do not launch Codex, start T2, open a PR, merge, release, or deploy.

## Final response format

Reply to the owner only:
`ГОТОВО`
and direct GitHub links to the implementation report and relevant commit/branch.

If blocked, reply only with the concrete blocker and why it prevents completion.
