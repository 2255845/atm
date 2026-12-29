# ATM Cycle 2 · Claude T2 implementation task

**Task:** Cycle 2 T2 — correct the independently reproduced Codex R1 findings in the Cycle 2 T1 implementation.
**Repository:** `2255845/atm`
**Working branch:** `development/autonomous-atm-cycle2-t1`
**Expected starting branch HEAD:** `4d2333be90852f5a68592b2a8dde25165caffba6`
**Implementation under review:** `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa`
**Codex R1 report:** `5a2588dec8ad724566641ffbe8de5c964b3deead`
**Required report:** `development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md`

## 1. Authority, role and mandatory preflight

You are Claude Code, the implementation agent. Read the current root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, this task, the Cycle 2 T1 implementation task, plan and clarification, the T1 report, and the complete Codex Cycle 2 R1 report before changing anything. Treat the root README as the canonical governance document. The latest direct owner instruction takes precedence over older conflicting generic wording.

The owner has explicitly authorized this T2 implementation, local verification, and the publication of the implementation and report to the existing working branch. The owner has also issued a standing instruction for Claude and Codex: **within the scope of each assigned task, perform required `git add`, `git commit`, and `git push` without asking for per-operation approval.** This task-specific authorization confirms that standing permission for this task and target branch. Do not ask again for commit or push approval. Commit and push only to `development/autonomous-atm-cycle2-t1`, only changes within this task, and only after checking the exact staged diff. Never force-push.

This permission does NOT authorize creating a PR, merging, deploying, releasing, changing another branch, force-pushing, changing system configuration, installing software, elevating privileges, enabling Developer Mode, changing ACLs/permissions, accessing secrets, using provider credentials/billing, or running real Claude/Codex agents from ATM. Those remain prohibited unless separately authorized. Do not interpret this task as permission to do any of those things.

Before work:
- Verify repository, branch, working tree and exact HEAD. Do not reset, rebase, overwrite or discard owner/agent work. If the branch is not at the expected HEAD or has unexpected changes, stop and report the exact discrepancy.
- Verify that the Codex R1 report is the exact reviewed report and that the implementation files still match the stated commit. Do not silently substitute another revision.
- Preserve all historical reports; never rewrite them.
- Make no changes to root governance, owner decisions, agent instructions, status or document register in this task.
- If the task conflicts with a direct owner decision or requires a new owner risk decision, stop only the affected work and report the precise decision needed. Continue independent safe work only if it does not depend on that decision.

## 2. Objective and acceptance

Correct the independently reproduced findings **C2R1-01 through C2R1-09** from the pinned Codex report. Findings C2R1-01 through C2R1-07 are blocking; C2R1-06 is High. C2R1-08 and C2R1-09 are Low but should be corrected in this task where feasible. Do not reclassify, waive or close a finding merely by changing wording or weakening a test.

The two original owner-mandated R3 fixes remain mandatory:
- R3-03a: no ambiguous COMMIT may be represented as a definitive failure or allow an unsafe retry.
- R3-03b: emergency notices must use exclusive, no-follow creation and must never overwrite, append to, open, or modify an existing file/database or link target.

**Release hold remains in force.** In particular, C2R1-05 is a mandatory evidence gate. If the required Windows NTFS symbolic-link cases cannot actually be executed in an already-authorized environment, report them as NOT RUN / UNRESOLVED. Do not claim R3-03b or C-4 fully verified, and do not present this T2 as release-ready.

## 3. Required corrections

### C2R1-01 — Unknown first T1 COMMIT must not be reported as definite failure

Codex reproduced both outcomes for the first durable intent transaction: COMMIT persisted then raised, and COMMIT rolled back then raised. Subsequent fence attempts also failed. The window displayed an ordinary “not saved” error, despite not knowing whether a durable intent existed.

Correct the full store/service/GUI contract:
- Preserve an explicit UNKNOWN / unresolved state for T1 COMMIT uncertainty, not only for T2 apply uncertainty.
- A failed or unavailable fence must not collapse UNKNOWN into FAILED, NOT SAVED, or an ordinary refresh error.
- Explicitly tell the user that the business mutation was not started, but the durable intent outcome is unknown; do not retry, close/reopen into an unsafe state, or initiate another mutation until a validated resolution is obtained.
- Keep the window and every write path locked while unresolved. The emergency-notice fallback must remain eligible even when the business mutation has not been applied / the ordinary saved flag is false.
- Reconcile only through a validated database read and the existing safe protocol. Do not infer the result from elapsed time, connection liveness, timestamps, or a guessed rollback.
- Ensure recovery works after process restart and across another process/window.
- Test both persisted and rolled-back T1 COMMIT outcomes with repeated F failure, unavailable DB, lost UI channels, restart, later successful reconciliation, and attempted duplicate submission. Assert both user-facing message and durable/local state.

### C2R1-02 — Acknowledgement must never discard unresolved local state

Fix `Store.acknowledge` and every caller:
- Reject locally unresolved/unknown/open tokens before changing durable acknowledgement state.
- Acknowledge only terminal records that have been fully reconciled and actually displayed.
- Remove local entries only when the matching durable terminal acknowledgement has succeeded and the same token is known resolved.
- Do not clear `recent`, an outcome token, or any pending record as a side effect of a rejected/partial acknowledgement.
- Preserve idempotency for already-acknowledged terminal records.
- Add direct-store tests for open intent, unknown T1, unknown T2, failed fence, live simulation outcome, resolved applied, resolved abandoned, and repeated acknowledgement. Prove no subsequent write becomes possible by accidentally dropping unresolved state.

### C2R1-03 — Startup must acknowledge only the exact results the user saw

Correct startup/reload/render sequencing:
- Do not truncate a recovery/result list and acknowledge records that were not displayed.
- Present all results in a scrollable UI or another fully accessible mechanism; unresolved items must be prominent and remain unacknowledged.
- Capture the exact token set actually rendered successfully. Acknowledge only that exact set, and only after the final startup render has succeeded.
- Avoid a second reload replacing the first recovery message before the window is visible.
- A render/refresh/notification failure must leave undisplayed records unacknowledged and the write lock intact where required.
- Add real Tkinter-window tests with at least five terminal project results plus an open intent; verify every result can be read, the exact displayed set is acknowledged, unresolved records remain pending, and failures between startup loads do not lose messages. Include restart/reopen coverage.

### C2R1-04 — Validate project-operation identity and historical coverage

The report demonstrated that two projects can resolve to the same applied project operation and a validated snapshot can return contradictory project identities.

Correct validation and schema constraints:
- Enforce one-to-one uniqueness for applied project-creation references.
- Verify the normalized operation subject matches the linked project name and the operation kind/state/identity is correct.
- Detect duplicate, reordered, wrong-target, missing-first-link and dangling project references.
- Introduce a durable, explicit v1-to-v2 migration boundary / baseline so validation does not infer historical coverage from the smallest surviving operation link.
- Validate token format and bounded, printable/safe subjects on reads, reporting record ID, field and reason without echoing arbitrary raw database contents.
- Keep old v1 projects/events valid and preserved; do not fabricate operation records for historical projects unless the migration design explicitly and safely establishes their provenance.
- Add corruption tests for duplicate references, swapped references, wrong names, missing first link, missing later link, malformed token, control characters, oversized subject and migration boundary corruption.

### C2R1-05 — Mandatory Windows NTFS symbolic-link evidence gate

The Codex report skipped four leaf symbolic-link cases because Windows returned error 1314. These cases are not verified.

Required cases on an already-authorized Windows NTFS environment:
1. symbolic link to an ordinary existing file;
2. symbolic link to a valid ATM database;
3. symbolic link to a directory;
4. symbolic link to a missing target.

For each, verify that notice creation neither follows nor modifies the target, target bytes remain byte-for-byte identical, an existing database still opens and validates, no existing path is overwritten, and the operation fails closed or safely chooses a distinct exclusive notice name. Also retest hard links, junctions/reparse points, collisions, concurrent creators, parent/path replacement and injected failures.

Do not install tools, elevate privileges, change ACLs, enable Developer Mode, or modify system settings to obtain test privileges. Do not ask the owner to approve those changes from inside this task. If the current environment lacks the privilege, capture the exact OS error, environment, skipped case and consequence; leave the gate UNRESOLVED. Do not substitute Linux tests, source inspection or mocked Windows calls as proof of the Windows gate.

### C2R1-06 — High: block all writes from already-open legacy stores after migration

Codex reproduced a real mixed-version integrity failure:
- Legacy T1 and T2 store processes opened a v1 database before migration.
- After migration to v2 and creation of a current open intent, those still-open legacy stores successfully wrote a project.
- The new store's validation still accepted the resulting database.
- Legacy T3 refused in the same experiment.

This is a blocking High finding and is NOT the previously accepted T3 Option A folder/sidecar race. Do not conflate them.

Design and implement a fail-closed mixed-version boundary so an already-open T1/T2/T3 process cannot mutate a database after it has been migrated to v2, including while any current intent/outcome is open and when no intent is open. Do not rely on an instruction telling users to close old windows. Do not rely only on checking schema version at initial open. The authorization must be enforced at the database write boundary for every relevant legacy write path.

Explore a robust connection-specific write authorization mechanism (for example, schema triggers that require a connection-local SQLite authorization function registered only by the current v2 application and bound to the exact active operation/expected write set; legacy connections lacking that function must fail closed). This is a design direction, not permission to assume it is safe: analyze SQLite trigger/function behavior, migrations, connection setup, transaction boundaries, and all mutation paths before implementation. Alternative designs are acceptable only if they provide equivalent fail-closed enforcement and are proven by tests. Never weaken foreign keys, triggers or integrity validation to make legacy writes pass.

Acceptance tests must open each historical T1, T2 and T3 Store in a separate process before migration, then attempt every relevant mutation:
- before migration (baseline behavior);
- after migration with no open intent;
- after migration with an unrelated task intent;
- after migration with an open simulation outcome;
- after migration while a current v2 operation is applying;
- after current v2 restart/reopen.
For each legacy attempt, assert the write is rejected and all database bytes/rows remain unchanged. Also prove current v2 authorized writes still work, and that unauthorized/current-but-wrong-token or wrong-write-set attempts fail. Test every relevant table (projects, tasks, events, operations and any auxiliary state) and any direct SQL mutation path. Add regression tests for the exact Codex reproduction. If this cannot be solved safely within scope, stop implementation of this finding and report alternatives plus the exact remaining risk; do not claim the task accepted.

### C2R1-07 — Ambiguous migration COMMIT must have explicit UNKNOWN resolution

Correct migration outcome reporting:
- Distinguish verified success, verified unchanged v1 failure, and UNKNOWN / unresolved migration outcome.
- If COMMIT may have persisted but subsequent resolution cannot prove the result, do not report “migration incomplete” or advise restoring/retrying as if v1 were certainly unchanged.
- Preserve and display the exact verified backup path and instruct the user not to restore, overwrite, or retry until the original file is independently re-opened and its schema/version/data/identity and backup are checked.
- Report success only after reopening and validating v2 on the intended original file and verifying the retained backup.
- Report unchanged v1 only when the original v1 image is verified byte-for-byte and its identity is stable.
- Include rollback-failure, sidecar-appearance, path replacement, process termination before/after COMMIT, COMMIT-persisted-then-raised and COMMIT-rolled-back-then-raised tests. Never lose the backup path from an error.
- Preserve explicit consent, default No, verified backup before original mutation, original identity checks, no-overwrite publication, and v1 read-only until consent. Do not weaken C-2.

### C2R1-08 — Low: resource ownership during Windows/Linux notice handle transfer

Close every acquired Windows handle / POSIX descriptor if conversion or ownership transfer fails. Define exactly which layer owns the handle at each point; prevent leaks and double-close. Validate final-path buffer length before using it. Add injected tests for conversion failure, descriptor wrapping failure, close failure and oversized final-path result.

### C2R1-09 — Low: narrow validation claims and harden diagnostics/WAL checks

Address the report's concrete inherited limitations where feasible:
- Bound/sanitize diagnostics; preserve record ID, field and reason, but do not echo arbitrary malformed DB values.
- Validate project timestamps according to a documented format and test invalid values; do not silently accept arbitrary text such as `x`.
- Treat an empty WAL distinctly from an absent WAL and validate journal-mode/sidecar combinations consistently.
- Ensure direct record helpers do not claim full-database validation when they do not perform it; either enforce the required validation at write/read boundaries or narrow documentation claims precisely.
- Add tests for each changed behavior. Do not broaden scope into unrelated refactoring.

## 4. Architecture, compatibility and safety constraints

- Keep Python 3.11+ as the minimum. Do not raise it.
- No third-party dependencies.
- Preserve simulation-only behavior. No real Claude/Codex execution, provider API, subprocess in application code, network access, credentials, billing, scheduler, retries, or in-app Git integration.
- Preserve all existing v1 data and the explicit consent/verified-backup migration model.
- Preserve the accepted T3 Option A residual race exactly as previously accepted. Do not reopen it merely because the residual assumption exists; do not expand it or claim it is eliminated.
- Keep current task scope limited to the findings above and their necessary tests/docs. No UI redesign or unrelated cleanup.
- Never delete, rewrite or amend historical T1, T3 or Codex R1 reports.
- Update `app/README.md` to describe the actual implemented behavior, version compatibility boundary, unresolved/unknown states, migration outcomes, acknowledgement semantics, notice limitations and test evidence. Do not promise guarantees that are not demonstrated.
- Keep comments and diagnostics factual. Never fabricate test runs or report skipped/unavailable tests as passed.

## 5. Required workflow and evidence

This is a complex data-integrity/security task. First create a concise implementation plan at:
`development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md`
The plan must map each C2R1 finding to code areas, design, failure modes, tests and unresolved assumptions. It must include a detailed proposal for C2R1-06 before implementing that boundary. You may proceed to implementation after your own plan review because the owner has authorized this T2 scope; do not ask for routine approval. If the plan reveals a new owner risk decision or a design outside the approved constraints, stop only that portion and report it.

Then implement and test. At minimum:
- Add a regression test for every Codex reproduction before/alongside the fix.
- Exercise real Store/service boundaries and real Tkinter windows where the defect involves GUI behavior; do not substitute fake GUI-only tests for required window behavior.
- Use subprocess/multiprocess tests only in the test suite as needed for crash and mixed-version behavior; no subprocess execution in application runtime.
- Test T1/T2/F transaction ordering, ambiguous COMMIT, restart, acknowledgement, simulation outcome, migration and old-store behavior.
- Run the full applicable test suite and targeted tests. Record exact commands, OS, filesystem, Python, SQLite, counts, skips and failures.
- Run Python 3.11 if available; otherwise say it was not available. Do not claim unrun versions.
- Re-run all relevant Windows NTFS notice tests. Clearly separate passed, failed, skipped and not-run cases.
- Inspect the final diff and ensure no generated DB, backup, temporary file, private data, secret, unrelated file or test artifact is committed.
- Verify branch HEAD, staged diff and report before commit.
- Commit and push the in-scope implementation, tests, app README and report to the existing branch as authorized above. Do not create a new branch. Do not force-push.
- Do not create a PR, merge, deploy, release, or start Codex. Stop after publishing T2 and its report.

## 6. Required deliverables

1. `development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md`
2. Updated application code/tests and `app/README.md`
3. `development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md`

The report must include:
- exact starting and ending commit SHAs and branch;
- files changed and rationale;
- a finding-by-finding disposition for C2R1-01 through C2R1-09;
- for every finding: fixed / partially fixed / unresolved, code/test evidence, and residual risk;
- full test environment and exact commands/results, distinguishing author-run tests from skipped/unavailable tests;
- Windows NTFS link gate with each of the four cases separately marked PASS / FAIL / NOT RUN and exact error evidence;
- migration/backup and legacy T1/T2/T3 process test outcomes;
- any design deviation and why;
- confirmation that no prohibited action was performed;
- commit and push SHAs/URLs.

Do not mark T2 complete or release-ready if any blocking finding remains unresolved, if C2R1-05 is unverified, or if the evidence does not support the claim. It is acceptable to publish an honest partial result and mark the gate unresolved.

## 7. Stop conditions and communication

Stop and report if:
- branch/HEAD/worktree does not match the preflight;
- preserving existing data cannot be guaranteed;
- C2R1-06 requires a new owner risk decision or cannot be made fail-closed;
- Windows NTFS link tests require prohibited privilege/system changes;
- a test reveals data corruption or a newly discovered critical/high risk outside the authorized fix;
- the work would exceed the stated scope.

Do not ask the owner for commit/push permission. Do not send progress updates or long reports to the user in chat. Publish the plan, code, tests and report in the repository. When finished, send only:
`ГОТОВО`
and the direct GitHub link to `development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md`.

If blocked before publication, send only the concrete blocker and exact reason.