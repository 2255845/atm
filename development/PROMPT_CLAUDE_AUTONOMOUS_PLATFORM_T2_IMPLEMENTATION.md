# Claude Code — ATM T2 Implementation Assignment

**Task:** T2 — implement the owner-approved reliability corrections  
**Executor:** Claude Code  
**Independent reviewer:** Codex (R2), only after T2 implementation is complete and the owner/ChatGPT explicitly starts the review  
**Repository:** `2255845/atm`  
**Implementation branch:** `development/autonomous-atm-platform-t2`  
**Base:** the verified T1 implementation baseline `8a35c376b9cab05f7961cc264f5eaae05a5d2e82`  
**Owner approval:** The revised T2 plan, including the clarification document, is approved. Implementation is now authorized within this assignment.

## 1. Mandatory preflight

Before changing anything:

1. Read the root `README.md` and all applicable owner decisions / instructions. The root README on the relevant branch is the canonical project-wide regulation.
2. Read:
   - `development/AUTONOMOUS_PLATFORM_T2_PLAN.md` (the revised, owner-approved plan);
   - `development/PROMPT_CLAUDE_T2_PLAN_CLARIFICATIONS.md`;
   - T1 implementation and its report;
   - the historical R1 review report and the original T2 task prompt.
3. Verify the current T2 branch HEAD and its ancestry against the specified T1 implementation baseline. Do not silently rebase, reset, force-push, or rewrite history. If the branch has unexpected commits or differs from the approved plan, stop and publish a blocker report before editing.
4. Confirm the working tree is clean before starting. Preserve unrelated work.
5. Publish a concise implementation start/plan note on GitHub if needed, then proceed. Do not ask the owner to approve the already approved plan again.

## 2. Scope — resolve the five R1 findings

Implement only the reliability corrections approved in the T2 plan. Do not expand product scope.

### R1-01 — committed operation followed by UI refresh failure

- Ensure the service/store operation can distinguish a successful durable commit from a later read/refresh failure.
- Move all data needed to construct the successful operation result inside the transaction before COMMIT, so a post-COMMIT SELECT cannot turn a committed operation into an apparent failure.
- At the service/GUI boundary, make the UI accurately communicate “saved, but display refresh failed” (or equivalent clear wording) when the write committed but the subsequent refresh failed.
- Clear form fields only when the operation has actually committed; do not imply that a failed write was saved.
- Prevent a user retry after a committed write from silently creating a duplicate. Preserve a clear recovery path to refresh the display.
- Add a direct deterministic regression test at the service/GUI boundary. It must exercise: successful database COMMIT → injected UI refresh/read failure → accurate saved-but-refresh-failed feedback → retry/recovery path → no duplicate. Assert exactly one persisted target record and exactly one corresponding event where applicable. A test that checks only that a form was cleared is insufficient.

### R1-02 — inconsistent GUI state after refresh failures

- Load the related project/task/selected-task/history information as one consistent database snapshot where appropriate.
- If a refresh/read fails, do not leave stale task details or enabled actions that could act on a different or unknown selection.
- Clear or invalidate displayed state and disable unsafe actions until a successful refresh.
- Preserve and display an actionable error; provide a deliberate refresh/recovery path.
- Add deterministic tests for failures at relevant refresh stages and verify stale data/actions are not retained.

### R1-03 — inaccessible long text and history

- Make full project/task titles and event descriptions accessible rather than silently truncating important content.
- Provide appropriate wrapping and/or scrolling for long titles, descriptions, results and event history, while keeping the interface usable at smaller window sizes and common Tk scaling settings.
- Do not solve this by simply widening the default window without bounds.
- Add tests for long Unicode text and verify the rendering/data-access approach. If GUI automation/display is unavailable in the actual environment, state that precisely and do not claim a visual test was run.

### R1-04 — event-history integrity validation

- Validate event-history invariants when opening the database, including valid status values, valid initial event, valid transitions, event/task consistency, and current task state matching the final event.
- Inspect the actual schema, constraints and insertion logic before defining event-ID ordering. Event IDs are database-global in the current schema; do not require per-task contiguous IDs. Determine and document the correct ordering/integrity invariant based on the actual model.
- Test multiple tasks with interleaved event inserts, valid histories, unknown/corrupt statuses, invalid transitions, missing or malformed initial events, inconsistent task state, and other relevant corruptions.
- Do not silently repair or rewrite a damaged history. Fail safely with a useful diagnostic.
- Keep checks compatible with the supported Python 3.11+ baseline and the actual SQLite schema.

### R1-05 — zero-byte database and SQLite sidecars

- Distinguish a genuinely nonexistent database from an existing zero-byte database. Do not silently treat an existing empty file as a fresh database.
- Require explicit, informed user confirmation before any approved initialization/overwrite path for an existing zero-byte database. Make the consequence clear.
- Protect all SQLite sidecars: `-journal`, `-wal`, and `-shm`. If any of these exists alongside a zero-byte database, do not initialize, overwrite, delete, rename, move, or otherwise alter the database or sidecar files automatically.
- Preserve each sidecar byte-for-byte. Do not infer that a sidecar necessarily contains recoverable data; simply treat its presence as a safety stop.
- Add independent tests for each sidecar and assert the database and all sidecar bytes remain unchanged after the refused open/initialization attempt.

## 3. Non-negotiable project and safety boundaries

- ATM remains a **local synthetic prototype**. Preserve the visible warning:
  `SIMULATION ONLY — NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.`
- Do not add or invoke real Claude/Codex agents, provider accounts, API keys, billing, network calls, subprocess-based agent execution, Git/GitHub integration inside the app, background jobs, automatic retries, schedulers, or quota functionality.
- Do not add unrelated product features or broaden the task beyond the five R1 findings.
- Do not install packages, runtimes, Python versions, tools, or dependencies. Do not change Windows, WSL, system settings, PATH, environment variables, or machine configuration.
- Python 3.11+ remains the declared minimum. Do not raise it.
- First inspect which Python versions and GUI/display capabilities are already available. Use only already-installed environments. Python 3.14/3.15 may be tested only if already present; never install them. If a version or GUI environment is unavailable, record the limitation honestly.
- Do not modify the historical T1 or R1 reports, the v0.3.10/historical artifacts, or unrelated files.
- Keep the implementation simple, maintainable and consistent with the existing architecture and dependencies. No new dependency installation.

## 4. Tests and evidence

- Add deterministic regression tests for all five findings and retain the existing T1 tests.
- Run the complete test suite, not only new tests.
- Record exact Python executable/version, operating system, commands, test counts, pass/fail/skip counts, and full relevant error details.
- Report separately which GUI checks were actually performed and which could not be performed due to unavailable display/Tk support.
- Do not claim a test, environment, GUI inspection, or reproduction that did not actually occur.
- Verify that the simulation-only safety boundary remains intact.
- Review your own diff for scope, accidental changes, and compatibility before publishing; do not substitute self-review for Codex R2.

## 5. R1 verdict discrepancy

The historical R1 report used `APPROVED WITH NOTES` while recording three Medium findings. Under the owner’s decision rules, that verdict is formally inconsistent because unresolved Medium findings require owner resolution. Do not edit the historical R1 report. In the T2 report, record the discrepancy factually and explain that the owner approved the revised T2 plan to address all five findings. Do not retroactively change the R1 verdict.

## 6. Git and publication permissions

The owner authorizes use of `git` and GitHub CLI `gh` for this assigned ATM task without separate approval for each such operation.

Within this assignment, you are authorized to:
- read repository refs, files and history;
- work on `development/autonomous-atm-platform-t2`;
- create commits and push only the authorized T2 implementation, tests and T2 report to that branch.

You are not authorized to:
- push implementation changes to `main` or T1 branches;
- force-push or rewrite published history;
- create or merge a PR, merge branches, deploy, publish releases, or alter branch protections;
- make unrelated changes or perform installations/system/environment modifications.

A positive test result or later Codex verdict does not grant any additional Git permission. Commit, push, merge and deploy remain distinct actions; only the scoped T2 commit/push above is authorized.

## 7. Required report and handoff

Create/update `development/AUTONOMOUS_PLATFORM_T2_REPORT.md` on the T2 branch. It must include:
- exact base and final implementation commit SHAs;
- concise summary of each R1-01 through R1-05 correction;
- files changed and rationale;
- exact test commands, Python versions, counts and results;
- GUI/display limitations and what was actually verified;
- any remaining limitations, deviations or unresolved findings;
- confirmation that no real agents, provider connections, network execution, package installs or system changes were introduced;
- the R1 verdict discrepancy described above.

After implementation and tests:
1. Commit and push only the authorized T2 changes and report to the T2 branch.
2. Verify the pushed branch HEAD and report URL.
3. Do not start Codex R2, do not prepare/launch T3, and do not merge or deploy.
4. Publish all plans, blockers and reports on GitHub.
5. In chat, respond only with `ГОТОВО` and a direct GitHub URL to the T2 report. If publication is blocked, respond only with the fact of the block and its concrete reason.

## 8. Stop conditions

Stop without making further changes and publish a blocker report if:
- the branch/base/working tree does not match the approved plan;
- implementation would require scope expansion, dependency installation, system/environment changes, real agent execution, credentials, or network access;
- an unexpected data-integrity or safety issue cannot be resolved within the approved scope;
- you cannot safely preserve existing user work.

Do not exceed the authorized task scope. Do not start T3 or R2 automatically.
