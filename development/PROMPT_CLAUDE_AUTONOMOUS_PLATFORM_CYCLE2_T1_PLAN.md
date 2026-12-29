# ATM autonomous platform — Cycle 2, T1 plan-only task

**Role:** Claude Code, primary implementation agent  
**Task:** T1 of a new, separate work cycle  
**Mode:** DEVELOPMENT — analysis and planning only  
**Date:** 2026-12-29

## 1. Mandatory governance and permissions

Before work, read the current root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`, `AI_TEAM_MANAGER_SECTION_STATUS.md`, and the applicable app documentation. The root README on `main` is the canonical ATM governance source. Do not read `D:\\gh\\projects\\_AI_TEAM\\` if access is prohibited; it is not a competing source.

The owner has explicitly decided:

- **R3-03a — Medium: FIX.** Resolve uncertain COMMIT outcomes so a committed operation cannot be mistaken for an ordinary failure and retried into a duplicate, and so a possibly saved simulation outcome is never falsely reported as definitely lost.
- **R3-03b — Medium: FIX.** Make emergency notification storage non-destructive and isolated. It must never overwrite, append to, follow a link to, or otherwise alter an existing database or unrelated file.

These decisions are recorded in `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`. Both findings remain release-blocking until independently reviewed.

You are explicitly permitted to use `git` and GitHub CLI `gh` for repository inspection and local branch operations within this task's scope. This does **not** grant permission to commit, push, merge, deploy, install software, alter system configuration, or perform any action outside this task.

**This is a plan-only task. No implementation or test-file edits are authorized. No commit or push is authorized.** Do not create a PR, merge, deploy, or run real agents. If publication of the plan requires a commit/push, stop after preparing the local plan and report that exact publication blocker; do not infer permission.

## 2. Exact baseline and branch

Repository: `2255845/atm`

Start from the exact T3 branch/report HEAD:

`dd4ad9cf7e1be91c57118ade06db5f2d472c9a9b`

Work on:

`development/autonomous-atm-cycle2-t1`

The branch has been created from that exact commit. Verify the actual branch and HEAD before analysis. If they differ, stop and report the mismatch; do not reset or rewrite history.

Relevant prior implementation:
- T3 implementation: `1f04a6aa766a08d20c4c7d30c23fd2f9c9b4e804`
- T3 report: `dd4ad9cf7e1be91c57118ade06db5f2d472c9a9b`
- R3 review: `fa411f74dbdf884b1b3c9f7b23453def3270233e`

## 3. Scope

Prepare a concrete, implementation-ready plan to fix only:

1. R3-03a — uncertain COMMIT outcome and duplicate/misreported operation risk.
2. R3-03b — unsafe fallback notification file creation.

Inspect the actual code and tests on the specified baseline. At minimum examine:
- `app/atm_app/store.py`
- `app/atm_app/service.py`
- `app/atm_app/gui.py`
- `app/tests/test_core.py`
- `app/tests/test_gui.py`
- `app/README.md`
- the full R3 review report and T3 report.

Do not assume the report's descriptions are complete. Trace the relevant code paths and identify the exact exception boundaries and state transitions.

## 4. Required technical analysis — R3-03a

The current implementation can receive an exception immediately after SQLite has successfully committed. The transaction is no longer active, so the outcome is uncertain. In particular, task creation may lose its committed task identity before the GUI records it; a refresh may then unlock the form with the original input still present, allowing a duplicate task. Simulation start and result commits must also be distinguished accurately.

The plan must specify:

- A precise state model separating **confirmed saved**, **confirmed not saved**, and **commit outcome unknown**. Do not collapse unknown into either success or failure.
- How the operation's identity and intent are retained across an exception immediately after COMMIT.
- A deterministic reconciliation strategy against the database, including how it avoids false matches when two legitimate operations have identical titles/descriptions or timestamps.
- What happens when reconciliation succeeds, proves no commit occurred, or cannot complete because the database is unavailable/damaged/ambiguous.
- How the UI remains locked against retry while the outcome is unknown, and exactly what the user sees. A message must explicitly say not to repeat the operation until resolved.
- How a later successful refresh/reopen resolves or preserves the pending state.
- Correct treatment of simulation start being saved while the simulation result commit is unknown; never claim the whole operation was lost when only the result is uncertain.
- Coverage of every mutation route sharing the common write path, not only task creation.
- Whether schema changes, migration, idempotency records, operation tokens, or a separate journal are required. Compare alternatives and their compatibility/recovery implications for existing T3 databases. Do not silently change schema version or Python minimum.
- Concurrency and multiple-window behavior. A per-window UI lock alone is not sufficient if another window can retry the same logical action.
- Failure-injection tests at the exact boundary: real COMMIT succeeds, then the caller receives an exception. Verify persisted state through an independent connection and test retry prevention/reconciliation.

Prefer a design that is provably idempotent and preserves the existing database compatibility. If that cannot be achieved without a schema migration, explain the migration path, versioning, backup/recovery behavior, and why it is safer than weaker matching heuristics. Do not implement anything in this task.

## 5. Required technical analysis — R3-03b

The current fallback path is derived as `<database>-saved.txt`. A different ATM database or unrelated existing file can have that name. Appending to it can corrupt data. Symbolic links and concurrent sessions also need consideration.

The plan must specify:

- A storage namespace that is unambiguously owned by ATM and does not collide with another database's path.
- Atomic exclusive creation of a new notification file; never open an existing file for append or overwrite.
- Safe handling of symlinks/reparse points, directories, path replacement, concurrent creators, permission errors, and name collisions on supported Windows NTFS and Linux ext4.
- Whether a random/unique file name, dedicated subdirectory, or another approach is used; explain how the namespace is bound to the exact database without relying on a check-then-open sequence.
- Behavior when safe notification storage cannot be created. The application must not claim that a durable fallback notification was written. Existing lock/guard behavior must remain fail-closed.
- No deletion, truncation, modification, or replacement of any pre-existing file, including another valid ATM database.
- Tests that pre-create `work.db-saved.txt` as ordinary text and as a valid ATM database; verify byte-for-byte preservation. Also test symlinks/reparse points where supported, directories, collision, concurrent creation, and permission failure.

Do not claim a primitive is race-free on both platforms unless the actual Python/OS semantics and tests support that claim.

## 6. Cross-cutting constraints

- Keep Python 3.11+ as the declared minimum.
- Standard library only unless a future separate owner approval is obtained.
- Preserve the existing simulation-only boundary. No Claude/Codex CLI execution, subprocess agent launch, network, provider account, credentials, billing, background scheduler, automatic retries, in-app Git, or deployment.
- No changes to the previously accepted T3 Option A residual database-folder race policy unless the two findings demonstrably require it; do not reopen it merely as a general concern.
- Do not silently absorb unrelated R3 Low findings into scope. If a Low finding is a necessary dependency, explain the dependency and propose the smallest related change for owner review.
- Keep the implementation and test plan proportionate. Avoid speculative redesign of the whole application.

## 7. Deliverable

Prepare one detailed but concise plan at:

`development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN.md`

The plan must contain:

1. Baseline verification (branch, HEAD, relevant file hashes if practical).
2. Current behavior and exact failure paths for both findings.
3. At least one viable design per finding and comparison of alternatives.
4. Chosen recommendation and rationale, clearly separating facts from assumptions.
5. Exact files expected to change and why.
6. Database compatibility/migration analysis, if applicable.
7. Detailed test matrix with expected results, including the adversarial and failure-injection cases above.
8. Platform test requirements and what cannot be verified without a particular environment.
9. Risks, limitations, and explicit non-goals.
10. A clear implementation sequence and acceptance criteria for a future T1 implementation task.

Do not modify source code, tests, app documentation, root governance documents, status, or document register in this task. Do not modify the historical R3/T3 reports.

## 8. Stop condition and reporting

After preparing the local plan, stop. Do not implement, run application tests, commit, push, create a PR, merge, or deploy.

Report only one of:
- `ГОТОВО` plus the direct GitHub URL, but only if the plan was legitimately published under a separately granted permission; or
- the exact publication blocker and the local plan path if publication requires commit/push permission.

Do not paste the plan into chat. Do not claim tests or publication that did not occur. Wait for the owner's next explicit instruction.

