# Claude Code — ATM Cycle 2 T3 Plan Clarification (Plan-Only)

## Purpose

Clarify two unresolved design points in the existing Cycle 2 T3 plan before any implementation is considered:

1. R2-02: the proposed display acknowledgement must not be forgeable by an ordinary caller merely passing arbitrary text/tokens.
2. R2-05: define the compatibility boundary for already-running older T2 processes and their ability to write after a newer version is introduced.

This is a documentation/planning task only. Do not implement code or tests.

## Repository and baseline

- Repository: `2255845/atm`
- Target branch: `development/autonomous-atm-cycle2-t1`
- Expected branch HEAD at task start: `58453cdd7be7aff4bcd586664c6ec744567182f8` or a later descendant containing the existing T3 plan. First inspect the actual HEAD and confirm the T3 plan is present. If the branch has diverged unexpectedly, stop and report the exact mismatch.
- Existing plan: `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md`
- Existing plan report: `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_REPORT.md`
- R2 review report: `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md`

## Required work

Create one concise clarification document:

`development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md`

Also create a short task report:

`development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION_REPORT.md`

### A. R2-02 — display acknowledgement integrity

Inspect the current Store and GUI implementation and the T3 plan. Explain why a method shaped like `acknowledge(shown, displayed)` is or is not sufficient.

The clarification must distinguish:
- data describing what should be displayed;
- a record that the GUI rendering path completed;
- proof that a human actually read or understood the message (ATM cannot prove this and must not claim it).

Do not claim that a Python object, boolean, string, token list, or caller-supplied value is cryptographically trustworthy. Do not propose security theatre or a complicated token scheme without a concrete threat model.

Recommend a minimal, testable design that prevents ordinary Store callers from acknowledging arbitrary/unpresented results through the public API. Consider keeping acknowledgement orchestration inside a narrow GUI-owned path, using a private/internal capability or a render receipt that can only be produced by the intended rendering flow, and ensuring the Store independently validates token identity, final state, and current persisted state. Explain the limits of any in-process mechanism: code running in the same Python process is not a hostile security boundary.

Required tests:
- direct Store acknowledgement attempt without a GUI-issued render receipt is rejected;
- a fabricated receipt or mismatched token/report cannot acknowledge an operation;
- receipt for one report cannot acknowledge a different report;
- acknowledgement succeeds after the intended rendering path completes;
- a result remains pending if rendering fails or only partially completes;
- duplicate acknowledgement remains harmless;
- persisted operation state is revalidated transactionally before acknowledgement.

Do not write tests; specify exact tests and expected outcomes.

### B. R2-05 — older-process compatibility boundary

Inspect schema triggers, writer registration, migration, and existing compatibility tests. State exactly what happens when:
- a T2 process opened the database before a newer version migrates it;
- that T2 process attempts a write after migration;
- a T2 process attempts a write while a new version is operating concurrently;
- an older process remains open across the migration and later retries.

Distinguish tested facts from assumptions. Identify which older process versions have actually been tested and which have not.

The plan must not rely solely on “T2 was not released” as a technical guarantee. Propose a defensible release boundary. If the current database trigger design cannot guarantee rejection of all older writers, state that plainly and propose the smallest safe change or explicit operational restriction. Do not claim that a connection-local SQLite function is automatically refreshed in an already-open connection.

Required tests:
- hold an older-version connection open across migration and attempt each relevant write path;
- verify all writes are rejected without partial mutation;
- verify new-version writes still work;
- verify retry after migration is rejected;
- test both ordinary task mutations and operation/event writes where applicable.

Do not write tests; specify exact tests and expected outcomes.

## Constraints

- Planning/documentation only. No source, test, schema, migration, GUI, or runtime changes.
- No new dependencies.
- No real user database or user data.
- No network calls, provider calls, subprocess integration, or agent execution from ATM.
- Do not change README, governance, historical reports, or unrelated files.
- Do not resolve the four outstanding Windows NTFS symbolic-link gate cases by workaround. They remain open until actually run and passed on the required Windows environment.
- Preserve the accepted residual database-folder race (Cycle 1 T3 Option A).
- Do not change or reinterpret the owner decision for R2-08: preserve schema-v2 databases without a verifiable baseline unchanged; no automatic repair, downgrade, overwrite, restore, or export.

## Deliverable quality

The clarification must:
- quote or precisely identify the relevant existing plan sections;
- map each R2 finding to the design change, affected modules/functions, and exact tests;
- identify any remaining owner decision;
- separate verified behavior, proposed behavior, and unverified assumptions;
- avoid stating that any test was run unless it actually was;
- state that this task makes no implementation or release-readiness claim.

## Git and GitHub authorization

The owner explicitly authorizes direct use of `git` and GitHub CLI `gh` for this assigned task. You may run `git add`, `git commit`, and `git push` automatically for the two deliverable files within the specified branch and task scope, without asking for separate approval. This direct owner instruction overrides older generic README wording that requires separate approval for each commit or push.

Only commit and push the two deliverable files listed above. Do not create a branch, PR, merge, deploy, force-push, modify other files, install anything, change system settings, or perform actions outside this task.

After publishing, stop. Do not start implementation and do not launch Codex.

## Required response

Reply only:

`ГОТОВО`

followed by direct GitHub links to the two deliverables.

If blocked, report only the concrete blocker and why it prevents completion.
