# ATM — T2: Resolve Codex R1 Findings

**Task type:** DEVELOPMENT / T2  
**Executor:** Claude Code  
**Independent reviewer:** OpenAI Codex (R2, after T2 implementation)  
**Repository:** `2255845/atm`  
**Task prompt owner:** ChatGPT, on behalf of the project owner

## 1. Objective

Resolve the five findings recorded by Codex R1 against the ATM synthetic prototype. This is a reliability and data-integrity task, not a feature-expansion task.

T1 implementation baseline: `8a35c376b9cab05f7961cc264f5eaae05a5d2e82`  
Expected T1 report-branch HEAD: `2c743d966e3246f2dfb4c5d33bdf64e48638d29a`  
R1 report commit: `9b8161b93c0f808a50cccefb36f0cada6ceae9fa`  
T1 branch: `development/autonomous-atm-platform-t1`  
T2 branch: `development/autonomous-atm-platform-t2`  
R2 review branch: `review/autonomous-platform-r2`

Before doing anything, read the canonical root `README.md` on `main`, then `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, the T1 implementation/report, and the complete R1 review report. Do not read `_AI_TEAM` if access is prohibited; the ATM root README is authoritative.

## 2. Mandatory first stage — inspect and plan only

1. Verify the repository, relevant branch heads, commit ancestry, and all baseline SHAs above.
2. Confirm that the T1 implementation and R1 report correspond to the expected history. Do not assume a SHA or branch is current merely because it appears in this prompt.
3. Map each R1 finding to the affected code, tests, and reproducible scenario.
4. Prepare a concise implementation plan, including files to change, approach, regression tests, risks, and any required environment.
5. Publish the plan as a Markdown file in the repository under `development/` (use a unique, descriptive filename). Commit and push that plan to the task coordination branch only if needed; the plan itself must be accessible by a GitHub URL.
6. Stop and wait for the owner's explicit approval of the plan before modifying implementation code, tests, or project documentation.

If a baseline does not match, history is ambiguous, or the required source cannot be accessed, stop and publish a blocker note to GitHub. Do not guess or silently rebase the task onto a different baseline.

## 3. Findings to resolve

### R1-01 — committed operation reported as failed after post-COMMIT read failure (Medium)

A write can commit successfully, then a post-COMMIT SELECT can fail and cause the UI to report failure. A retry may create a duplicate.

Required outcome:
- Preserve the truth that the write was committed even if a subsequent read/refresh fails.
- Do not make successful persistence depend on a post-COMMIT SELECT.
- Clearly distinguish a persistence failure from a UI/read-refresh failure.
- Ensure retrying after a post-COMMIT read failure cannot create a duplicate for the same operation.
- Add a deterministic regression test that injects failure after successful COMMIT and proves exactly one persisted record remains and the result communicates the committed state accurately.

### R1-02 — inconsistent GUI state after list refresh failures (Medium)

Required outcome:
- A failed project/task/history refresh must not leave stale data presented as current and actionable.
- Invalidate or safely clear dependent state when its source cannot be trusted.
- Disable actions that depend on unreliable state.
- Preserve the original exception/error context for diagnosis.
- Where task and history views must agree, obtain them from a consistent database snapshot or another demonstrably safe approach.
- Add deterministic tests for refresh failures and database changes between reads.

### R1-03 — long titles and event-history text are not fully accessible (Medium)

Required outcome:
- Users can access the complete project/task titles and event descriptions; truncation must not destroy access to the full value.
- Check narrow window sizes, resizing, Unicode, and increased display scaling where the available environment permits.
- Add tests for long and Unicode text where meaningful; document any GUI-only checks that cannot be automated.

### R1-04 — event-history integrity validation is insufficient (Low)

Required outcome:
- Validate the initial event, allowed event/status values, valid state transitions, event continuity, and consistency between current state and the last event.
- Corrupt or inconsistent history must be detected and surfaced explicitly.
- Do not silently repair, discard, or rewrite potentially corrupted history.
- Add focused corruption and valid-history tests.

### R1-05 — existing zero-byte database may be silently treated as a new database (Low)

Required outcome:
- Distinguish a database path that does not exist from an existing zero-byte file.
- Never silently initialize/overwrite an existing empty file as though it were a new database.
- Require explicit user confirmation before any recovery/reinitialization that could replace or abandon existing content.
- Preserve the original file until confirmation and make the consequence clear.
- Add tests for nonexistent path, zero-byte file, valid ATM database, and unrelated/foreign SQLite database.

## 4. Scope and non-goals

Keep the existing product boundary:
- This remains a synthetic local prototype.
- Preserve the visible warning: **SIMULATION ONLY — NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.**
- Do not implement or invoke real Claude/Codex agents, provider accounts, API keys, billing, network services, subprocess agent execution, background execution, automatic retries, GitHub integration inside the ATM application, or quota monitoring.
- Do not add unrelated product features or install new packages.
- Preserve the declared Python minimum of Python 3.11+. Do not silently raise it.
- Do not modify historical T1/R1 reports or rewrite historical evidence.
- Do not claim tests or GUI checks that were not actually performed.

Keep the implementation maintainable and consistent with the existing architecture. Prefer the standard library and already-installed dependencies.

## 5. Permissions — explicit and bounded

The owner explicitly authorizes **both Claude Code and Codex to use Git and GitHub CLI (`git` and `gh`)** for this ATM task, within their assigned roles and the boundaries below. This includes normal read, inspect, diff, status, log, branch, and remote operations needed to perform the task. Do not ask again for permission to use `git` or `gh) within this scope.

### Claude Code (T2 executor)

Authorized:
- Read the repository and relevant history.
- Create/use `development/autonomous-atm-platform-t2`, based on the verified T1 implementation baseline.
- After the owner approves the plan, modify only task-relevant implementation code, tests, and documentation on that T2 branch.
- Commit and push T2 task changes and the T2 report to `development/autonomous-atm-platform-t2`.
- Publish the plan, any blocker, and final report as GitHub files/commits, with stable direct links.

Not authorized:
- Push to `main` or T1 branch.
- Create a PR, merge, deploy, or change GitHub settings.
- Install/update packages, alter system/environment configuration, access secrets, connect provider accounts, or launch real agents.
- Expand scope or alter unrelated files.

### Codex (R2 independent reviewer)

After T2 is complete and the owner/ChatGPT provides the R2 review assignment:
- Use `git` and `gh` to independently inspect the exact T2 commit and compare it with the verified T1 baseline.
- Remain review-only: do not modify implementation code, tests, or Claude's files.
- Publish the complete R2 review report as a GitHub file on `review/autonomous-platform-r2`; a report-only commit and push to that review branch are explicitly authorized.
- Do not push to implementation branches, create a PR, merge, deploy, or change repository settings.

The R2 assignment must identify the exact T2 commit SHA and exact review scope. This T2 prompt does not itself launch Codex or authorize an R2 run.

### Separate-action rule

The scoped commit/push permissions above apply only to the named branches and deliverables. They do not authorize any other commit, push, merge, PR, deploy, rollback, package installation, system change, production-data change, or external-service action. No agent may infer additional permissions from this task.

## 6. Verification requirements

After plan approval and implementation:
- Add deterministic regression coverage for all five findings.
- Run the complete existing test suite plus new tests.
- Report exact interpreter version, operating system, commands, test counts, pass/fail/skip counts, and full relevant error details.
- Perform GUI checks only where the actual environment supports them; distinguish automated tests from manual inspection.
- Check that the simulation-only safety boundary remains intact.
- Do not claim support for Python versions or platforms that were not tested.
- If a required environment or test cannot be run, state the limitation and why; do not simulate success.

The T1 suite contained 29 tests. Preserve existing coverage and extend it; do not delete or weaken tests merely to obtain a green run.

## 7. Required GitHub deliverables and chat protocol

**GitHub is the sole handoff channel for agent work products.** Do not paste a work report, plan, findings summary, or completion narrative into the owner's chat.

Claude must publish:
1. The inspection/implementation plan.
2. Any blocker or request for an owner decision, if one arises.
3. The final T2 report at `development/AUTONOMOUS_PLATFORM_T2_REPORT.md`.
4. All relevant code and tests on the authorized T2 branch.

The T2 report must include:
- Verified base and final commit SHAs.
- Files changed.
- A finding-by-finding account of the corrections.
- Exact test and GUI verification evidence and limitations.
- Remaining risks and unresolved issues.
- The R1 verdict discrepancy: R1 said `APPROVED WITH NOTES` while three Medium findings remained. Explain the discrepancy under the current owner-approved status rules. Do not edit the historical R1 report.

Codex must publish its complete independent R2 report to GitHub, not to chat.

**Agent chat response format is strictly limited to:**
- `ГОТОВО`
- The direct GitHub URL to the published plan, blocker, or report.

No pasted report, summary, progress narrative, or additional commentary in chat. If an agent is blocked, it must publish a blocker note on GitHub and reply only `ГОТОВО` plus that note's URL. If it cannot publish to GitHub, it must say only that publication is blocked and provide the concrete reason; it must not pretend completion.

The owner communicates about the task with ChatGPT. ChatGPT retrieves and analyses the GitHub materials and presents the owner with concise conclusions and any decision that is required.

## 8. Workflow stop conditions

- Before plan approval: inspect and publish the plan only; do not modify implementation code.
- After implementation: publish the T2 report and stop for independent R2 review.
- Do not start T3, another fix attempt, or any additional review automatically.
- The ATM-wide maximum of three Claude tasks and three Codex reviews per task cycle remains in force. Early acceptance ends the cycle; after T3/R3, stop and request the owner's direct instruction.
- Any unresolved owner decision or scope/permission ambiguity must be raised through a GitHub blocker note and handled by ChatGPT with the owner.

**Success means the five findings are addressed with evidence, the synthetic safety boundary is preserved, and all handoffs are available as GitHub links.**
