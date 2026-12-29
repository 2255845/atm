# Claude Code — ATM T3 Reliability and Data-Integrity Assignment

**Task:** T3 — resolve the remaining R2 findings  
**Executor:** Claude Code  
**Independent reviewer:** Codex (R3), only after T3 implementation is complete and the owner/ChatGPT explicitly starts R3  
**Repository:** `2255845/atm`  
**Implementation branch:** `development/autonomous-atm-platform-t3`  
**Exact branch base:** T2 branch HEAD `2e465faabdd32c1a33e1c153c2537614ddf76b08`  
**T2 implementation commit:** `2d679154c970b8dddece1f16a9e1910a679d005d`  
**T2 report-only commit:** `2e465faabdd32c1a33e1c153c2537614ddf76b08`  
**R2 review report:** `review/autonomous-platform-r2:development/CODEX_AUTONOMOUS_PLATFORM_R2_REVIEW.md`  
**R2 report commit:** `2088d882d0a9c20dcb6d367f45e64b4d721e8326`  
**Plan deliverable:** `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` on the T3 branch  
**Implementation report (after separate owner authorization):** `development/AUTONOMOUS_PLATFORM_T3_REPORT.md`

## 1. Authority, roles, and mandatory staged authorization

The owner has authorized preparation and publication of this T3 assignment. The T3 scope is to resolve the two Medium and two Low findings recorded by Codex R2. This assignment **does not yet authorize implementation changes**.

The root `README.md` on the applicable branch is the canonical project-wide regulation. Read it and the applicable owner decisions before acting.

Because this task affects database integrity, write safety, and possible data loss, use the mandatory plan-first process:

1. Perform the preflight below.
2. Analyze the four R2 findings and the actual T2 code.
3. Create and publish a concise but technically complete T3 implementation plan at `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` on the designated T3 branch.
4. **Stop after publishing the plan. Do not modify application code, tests, or other implementation files until a separate explicit owner authorization is published.**
5. ChatGPT will independently assess the plan and, if acceptable, publish a specific implementation authorization. Silence, the existence of this assignment, or a plan commit is not implementation approval.

The plan must compare viable approaches, explain concurrency/race assumptions, identify exact files and tests, state performance implications, and recommend the smallest safe design. Where a requirement is ambiguous, present the ambiguity and safest option rather than silently broadening scope.

## 2. Mandatory preflight

Before creating a branch or writing a file:

1. Read the current root `README.md` and `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`. Follow their authority and permission rules.
2. Read:
   - the original T1 and T2 assignments;
   - T1 implementation/report and R1 review;
   - the approved T2 plan and clarification;
   - the T2 implementation report;
   - the complete R2 review report from `review/autonomous-platform-r2`;
   - the T2 implementation source and tests.
3. Verify that `development/autonomous-atm-platform-t2` currently points to exactly `2e465faabdd32c1a33e1c153c2537614ddf76b08`, and that its parent `2d679154c970b8dddece1f16a9e1910a679d005d` is the T2 implementation tree. The latter is the exact code reviewed by R2; the former adds only the T2 report.
4. Verify that the R2 report branch points to `2088d882d0a9c20dcb6d367f45e64b4d721e8326`, whose parent is the reviewed T2 implementation commit.
5. Verify the T2 baseline ancestry and inspect the complete T1-to-T2 implementation diff. Do not assume a report-only commit changed no code; verify the tree/diff.
6. Verify that `development/autonomous-atm-platform-t3` does not already exist. If it exists, inspect its exact HEAD and contents; do not overwrite or reset it.
7. Create the T3 branch only from the exact T2 branch HEAD `2e465faabdd32c1a33e1c153c2537614ddf76b08`. This preserves the T2 implementation and its report in the development lineage. Do not merge the R2 review branch into the implementation branch.
8. Confirm the working tree is clean and preserve unrelated work.

If any required source, SHA, ancestry, permission, or branch state differs, stop and publish a blocker on GitHub. Do not rebase, reset, force-push, rewrite history, or silently change the target.

## 3. T3 scope — resolve all four R2 findings

Use the exact findings and evidence in the R2 report. Do not change their historical wording or severity.

### T3-01 — R2-04a Medium: corruption in another task or global event IDs can go unnoticed while the app remains open

R2 demonstrated that T2 validates the whole database on open, but a later snapshot validates only the selected task. If another task's history is corrupted after opening, the user can keep the first task selected, refresh it successfully, and still write to the database. A global event-ID gap can similarly escape the selected-task snapshot check.

The plan must address all of the following:

- Define a consistent integrity policy for the **whole database**, not only the selected task.
- Ensure every mutating path is protected: project creation, task creation, assignment, simulation start/completion/failure, and manual interruption, including service/store paths that can be called without the GUI.
- Check integrity at a safe point relative to mutation. A check performed only before entering the write transaction may race with another connection. Explain how the chosen transaction/locking strategy prevents a write based on a stale integrity check.
- Validate global event-ID continuity and all task histories, including histories belonging to tasks other than the current selection.
- Once corruption is detected, fail closed: do not permit further writes until a full successful integrity check establishes a safe state. Explain exactly how the application can recover after the underlying issue is corrected or the database is reopened.
- Do not silently repair, delete, renumber, or rewrite events or task state.
- Avoid relying solely on a GUI button-disable state; the store/service boundary must enforce the invariant.
- Add deterministic tests that reproduce the R2 scenario: open at least two tasks, corrupt the non-selected task after opening, keep the first task selected, attempt refresh and every relevant mutation path, and prove that no write is committed. Include a global event-ID gap with otherwise valid per-task chains and prove that writes are blocked.
- Include a test showing that a later full successful validation restores only the explicitly designed safe state; do not make a damaged history appear healthy through silent repair.

The plan must discuss the cost of whole-database validation as history grows and recommend a proportionate solution for this local prototype. Do not weaken the integrity guarantee merely to avoid an O(n) check without presenting the risk and obtaining explicit owner approval.

### T3-02 — R2-04b Medium: unknown task status lacks actionable row-level diagnostics

R2 found two paths:
- On open, a task CHECK violation is reported as a generic database integrity failure without identifying the affected task.
- If the database is modified after the app is open, `Store._task()` can let `Status(row["status"])` raise a raw `ValueError` without identifying the task.

The plan must ensure:

- Unknown/corrupt `tasks.status` is consistently treated as database corruption.
- Diagnostics identify the task ID. Include an event ID only if one is reliably available; do not invent one when the task has no event.
- The same diagnostic contract applies during open, snapshot/read, and mutation validation.
- Related event-status conversion errors retain task/event context.
- No corrupt row is silently normalized or repaired.
- Tests cover an unknown task status detected during initial open and introduced after the database has already been opened. Include a task with no events if supported by a safe corruption fixture.
- Tests verify the database bytes/content are unchanged after a refused read/open and no mutation is committed.

### T3-03 — R2-01a Low: a Tkinter/rendering exception after COMMIT can misreport a saved operation

R2 identified a narrow but real failure path: after a successful database commit, a widget operation such as clearing a `StringVar` or `Text` widget, drawing refreshed state, or displaying feedback can raise `TclError`. The generic exception path may then show an ordinary failure, encouraging the user to retry an operation that was already saved.

The plan must ensure:

- The application retains the committed operation outcome/identity across all post-commit UI work.
- Any failure during field clearing, refresh rendering, or success feedback cannot turn a committed operation into an ambiguous “not saved” result.
- The UI enters a safe state that prevents duplicate submission until a successful refresh/recovery.
- A reliable fallback indication identifies that the operation was saved even if the primary message widget/dialog fails. Do not assume that another Tk widget is guaranteed to work after a Tcl failure.
- Apply the same principle to all relevant create/assign/simulate/interruption flows, not only task creation.
- Add deterministic GUI/service-boundary tests injecting failures at post-COMMIT cleanup, rendering, and feedback stages. Assert exactly one persisted record/event and no duplicate on retry.

Do not claim that every possible operating-system or process crash can be surfaced to the user. State the actual guarantee and its limits.

### T3-04 — R2-05a Low: time-of-check/time-of-use race around an empty database path and SQLite sidecars

R2 found a race between checking the empty database path/sidecars and SQLite opening/initializing it. A concurrent process could create a journal after the check. A path replacement could cause a different empty or foreign database to receive ATM identifiers/schema.

The plan must:

- Preserve the existing T2 behavior for a nonexistent file, a confirmed zero-byte file, and all three sidecars (`-journal`, `-wal`, `-shm`).
- Prevent ATM initialization from silently targeting a different file than the one the user confirmed.
- Explain how file identity, size, and sidecar state are checked at the point of opening/initialization.
- Address concurrent ATM instances and an unrelated process manipulating the same path. If full cross-process exclusion cannot be guaranteed portably with the current standard-library-only design, explicitly define a safe fail-closed policy and its limitations; do not claim a race is eliminated by merely repeating the same check.
- Do not overwrite, delete, rename, or alter a database/sidecar to “fix” the race.
- Add deterministic tests for path replacement, a sidecar appearing between the initial check and connect/initialization, and a different database appearing at the confirmed path. Assert byte-for-byte preservation of the database and all sidecars on refusal.
- Keep ordinary existing non-empty ATM databases working. Do not casually reject valid SQLite recovery sidecars for an existing non-empty ATM database; distinguish that case from an empty/uninitialized path.

Do not install dependencies or introduce a platform-specific dependency. The plan must state any Windows/Python 3.11+ portability concerns.

## 4. Additional R2 review note — malformed non-status field types

R2 also noted that schema/type validation is not exhaustive (for example, an unexpected BLOB in a text field may be rendered as a byte representation). This was not assigned a separate severity or formal finding.

In the T3 plan, briefly assess whether the current SQLite schema and Python row conversion make this a concrete data-integrity or user-facing failure. Recommend either:
- a narrowly scoped, testable validation addition that is directly justified by the current schema; or
- documenting it as an explicit limitation without expanding T3.

Do not turn this note into an unbounded generic schema-validation rewrite.

## 5. Project and safety boundaries

- ATM remains a **local synthetic prototype**. Preserve the visible warning exactly:
  `SIMULATION ONLY — NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.`
- No real Claude/Codex execution, provider accounts, API keys, billing, network calls, subprocess-based agent execution, in-app Git/GitHub integration, background jobs, automatic retries, schedulers, or quota functionality.
- No unrelated product features, UI redesign, schema migration, data conversion, or dependency additions.
- No package/runtime/tool installation. Do not change Windows, WSL, system settings, PATH, environment variables, or machine configuration.
- Python 3.11+ remains the minimum. Do not raise it.
- Use only already available runtimes. Record unavailable versions or GUI capabilities as limitations.
- Do not modify historical T1, R1, T2, or R2 reports. Do not edit v0.3.10/historical artifacts or unrelated files.
- Keep the implementation standard-library-only and maintainable.
- Never use real user databases or destructive experiments. All corruption and race tests must use disposable synthetic files in temporary directories.

## 6. Required T3 plan content

The plan must include:

1. Verified source refs/SHAs and branch ancestry.
2. Each R2 finding, its exact scenario, and the proposed correction.
3. Proposed integrity-validation and write-guard architecture, including transaction boundaries and concurrency assumptions.
4. Proposed strategy for path identity/sidecar race handling and explicit limits.
5. Post-COMMIT GUI failure handling and the fallback notification/safe-state design.
6. Exact files/functions expected to change.
7. Deterministic regression tests for every scenario above, including tests proving the tests fail against the relevant T2 behavior where practical. Do not modify T2 to run such checks.
8. Existing test suite and runtime/GUI test matrix using only installed environments.
9. Performance implications and any unresolved trade-offs.
10. Confirmation that no implementation files have been changed during planning.

After publishing the plan, stop and wait for a separate implementation authorization. Do not begin coding while waiting.

## 7. Git and publication permissions for this planning stage

The owner authorizes use of `git` and GitHub CLI `gh` within this assigned ATM task and its stated boundaries.

For this stage, you may:
- read repository files, refs, commits, and history;
- create `development/autonomous-atm-platform-t3` from the exact verified base SHA `2e465faabdd32c1a33e1c153c2537614ddf76b08`;
- create, commit, and push **only** `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` to that T3 branch.

You may not:
- modify or commit application code, tests, app documentation, or any other implementation file;
- push to `main`, T1, T2, or R2 review branches;
- force-push, rebase, reset, rewrite history, open a PR, merge, deploy, or release;
- alter branch protections;
- install packages/runtimes/tools or change system/environment settings.

This stage does not grant implementation, R3, merge, or deployment permission. A later explicit authorization will specify the exact implementation files and commit/push scope.

## 8. Reporting and stop condition

Publish the plan and any blocker on GitHub. Verify the branch HEAD and plan URL after publication.

All plans, blockers, implementation reports, and review artifacts must be published to GitHub. In chat, respond only with:
- `ГОТОВО` and the direct GitHub URL to the published plan; or
- the concrete blocker and reason if publication is impossible.

Do not paste the plan or agent report into chat. Do not start implementation or R3. Stop after the plan is published and wait for the owner/ChatGPT decision.
