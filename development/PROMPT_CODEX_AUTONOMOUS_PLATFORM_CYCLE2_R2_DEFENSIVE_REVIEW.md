# Codex Cycle 2 R2 — Defensive assurance review of ATM Cycle 2 T2

**Language:** English  
**Repository:** 2255845/atm  
**Review cycle:** Cycle 2, R2  
**Implementation branch:** development/autonomous-atm-cycle2-t1  
**Exact implementation commit:** f90fd66b5249cf0a971c0db67a3399adb0758560  
**Expected implementation branch HEAD:** 58453cdd7be7aff4bcd586664c6ec744567182f8  
**T2 report:** development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md  
**T2 plan:** development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md  
**Prior independent review:** development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md at 5a2588dec8ad724566641ffbe8de5c964b3deead  
**Required report:** development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md  
**Report branch:** review/autonomous-atm-cycle2-r2, based on the exact implementation branch HEAD above.

## 1. Assignment

Perform an independent, defensive assurance review of the Cycle 2 T2 implementation. Assess whether the implementation meets its documented safety and data-integrity requirements, whether the nine R1 findings have been adequately addressed, and whether any residual risks or regressions prevent acceptance.

This is a defensive code-quality and reliability review. Focus on expected behavior, documented trust boundaries, safe failure, data preservation, compatibility, and evidence-based remediation. Do not develop, describe, or demonstrate techniques for defeating, bypassing, disabling, or evading security controls. Do not create exploit code or reusable bypass procedures. Where a control is in question, evaluate its implementation and verify that the application rejects an unauthorized or malformed operation using bounded, synthetic test cases and the documented public application interfaces.

Codex is an independent reviewer only. Do not modify source code, tests, application documentation, or governance documents. Do not create patches or fix defects.

Separate clearly:
- facts independently verified by Codex;
- claims made only by Claude;
- tests Codex actually ran;
- platform/filesystem conditions Codex could not test;
- residual risks and owner decisions required.

## 2. Mandatory preflight and target identity

1. Read the current root README.md and OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md on main. Root README is the canonical common governance document. Do not read the prohibited _AI_TEAM directory.
2. Read in full:
   - development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T2_IMPLEMENTATION.md on main;
   - development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md and development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md on the implementation branch;
   - development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md at the exact commit above;
   - development/PROMPT_CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md on main;
   - the Cycle 2 T1 implementation prompt, plan, clarification and report;
   - relevant T3 implementation and R3 reports, especially the accepted T3 Option A boundary and Windows notice-file acceptance condition.
3. Verify current implementation branch HEAD and ancestry. Expected HEAD is 58453cdd7be7aff4bcd586664c6ec744567182f8. Verify f90fd66b5249cf0a971c0db67a3399adb0758560 is the T2 code commit and the report commit contains only the report. If the branch moved, inspect ancestry and exact diffs; do not silently review a different target. Stop if target identity is ambiguous.
4. Verify the complete code diff and list every changed file. Check for scope expansion, generated data, secrets, or unexpected files.
5. Verify the report and plan match the exact implementation commit. Do not infer test evidence from commit history or test names alone.

## 3. Fixed owner decisions and boundaries

- Independently disposition C2R1-01 through C2R1-09. R1 marked C2R1-06 High and blocking; do not downgrade without evidence.
- C2R1-05 includes four Windows NTFS symbolic-link cases that Claude could not execute because Windows returned WinError 1314: link to an ordinary file, valid ATM DB, directory, and missing target. These remain unresolved unless Codex can safely run the required tests in an already-authorized environment. Do not change permissions, enable Developer Mode, elevate privileges, install tools, or alter system settings to make them run. If unavailable, record each as NOT RUN and retain the acceptance gate. Linux results do not close a Windows-specific gate.
- Preserve the previously accepted T3 Option A database-folder race within its documented boundary. Do not reopen that accepted residual risk merely because it exists; report only behavior outside that boundary or inaccurate claims.
- Python 3.11+ remains the minimum; no new dependencies or silent runtime increase.
- The application remains simulation-only. No real Claude/Codex execution, provider integration, subprocess execution in the application, network, credentials, billing, scheduler, automatic retries, in-app Git/GitHub, or deployment.
- No implementation changes are authorized for Codex.

## 4. Review C2R1-01 — operation lifecycle and uncertain database outcomes

Trace the operation lifecycle from durable intent through mutation, terminal state, reconciliation, acknowledgement, restart, and recovery.

Assess whether the application consistently distinguishes:
- confirmed success;
- confirmed failure with no mutation;
- an outcome that cannot yet be determined.

Review each transaction boundary, especially the first durable intent write, the mutation plus terminal transition, and the fence/abandonment operation. Use controlled fault-injection tests on disposable synthetic databases to verify the application's documented error handling. Tests should establish that the UI and service preserve operation identity, communicate uncertainty accurately, prevent a duplicate submission while the result is unknown, and reconcile from durable database state before allowing another write.

Review competing-window/process ordering at the application level. Verify that only one terminal outcome is recorded and that a failed or uncertain fence is never presented as a confirmed failure. Review process restart and second-window behavior. Do not produce general-purpose transaction-interference or database-control defeat techniques.

Check project/task creation with identical user-entered text, assignment, status changes, simulation start/outcome, interruption, recovery, and direct GUI handlers. Confirm Operation.sent and related state names accurately describe what has happened.

## 5. Review C2R1-02 and C2R1-03 — acknowledgement and user-visible results

### Acknowledgement integrity

Inspect Store.acknowledge and every caller. Confirm that unresolved local or durable operations cannot be discarded or acknowledged as completed; acknowledgement is limited to the exact operations included in the final report; local state is not cleared before the database confirms acknowledgement; and a partial/invalid batch cannot silently acknowledge unrelated results.

Use direct Store/service tests as well as GUI tests. Include open intent, unknown outcome, simulation outcome, applied and abandoned operations, acknowledgement errors, restart, and multiple windows.

### Complete startup report

Confirm every unacknowledged result is represented in a scrollable, visible report; unresolved operations receive clear priority; no fixed truncation hides a result; and acknowledgement occurs only after the final startup refresh and complete report render.

Test more than four results, mixed with an unresolved operation, refresh failures, restart, and errors between rendering and acknowledgement. Verify the exact set shown to the user matches the acknowledged set. Do not claim that rendering proves a person actually read the report.

## 6. Review C2R1-04 — identity and database integrity

Inspect schema v2, immutable baseline, operation-to-record mapping, indexes, constraints, triggers, and full validation.

Use disposable fixtures to assess detection and safe refusal for:
- duplicate, missing, reordered, dangling, or mismatched project/task references;
- duplicate applied operation references;
- a project/task name or title inconsistent with its operation subject;
- malformed operation tokens, subjects, and field types;
- missing, duplicated, changed, or inconsistent baseline records;
- event linkage, ordering, status transitions, timestamps, and operation identity;
- corruption introduced after a database was opened but before a subsequent write.

Verify the migration boundary exempts only historical v1 records, not new records or later inconsistencies. Check that the post-baseline record sequence detects gaps and duplicate references. Describe the documented threat model and do not imply that application-level integrity checks protect against a hostile process that can rewrite the database schema and data.

## 7. Additional review — completeness of database write authorization

This is a defensive completeness assessment, not an instruction to defeat or bypass authorization.

Inspect every trigger that authorizes writes using the connection-local SQL function atm_writer, the function implementation, and its lifecycle. Compare the database schema columns with the exact fields that the application intends each operation to change.

Pay particular attention to:
- task status updates and whether all other task fields remain unchanged;
- task creation and whether all initial field values match the documented creation contract;
- event creation and whether its fields match the documented event contract;
- project creation;
- operations insertion, terminal transition, and acknowledgement;
- protected baseline records and delete/update restrictions.

For each legitimate application operation, create bounded synthetic tests that verify:
1. the documented operation succeeds and changes only its intended records and fields;
2. malformed or unauthorized application requests are rejected safely;
3. unrelated fields and records remain unchanged;
4. the connection-local authorization state is cleared or replaced at the correct lifecycle boundary, including exception paths.

Report any field or record that is not sufficiently constrained by the documented contract. Do not provide a procedure for bypassing the controls, do not build a reusable bypass harness, and do not attempt to disable or remove protection mechanisms. State the threat model accurately: the design may protect against older application versions and application mistakes, but it is not cryptographic protection against a process intentionally changing the schema or registering its own SQL function.

## 8. Review C2R1-05 — safe notice-file handling and Windows acceptance gate

### Windows NTFS

Use only the existing authorized environment. Inspect the Windows implementation, API signatures, file creation flags, sharing behavior, parent/target identity checks, and resource ownership. Review the four required symbolic-link scenarios individually:
1. link to an ordinary existing file;
2. link to a valid ATM database;
3. link to a directory;
4. link to a missing target.

If an existing approved test fixture/environment permits a scenario without privilege changes, run it and record exact OS, filesystem, Python version, command, outcome, and target-preservation evidence. If creating the link is not permitted, record NOT RUN and the exact error. Do not alter permissions, enable Developer Mode, elevate, or work around system restrictions.

Also review the documented handling of ordinary files, empty files, valid DB files, hardlinks, directories, junctions/reparse points, collisions, concurrent notice creation, and injected write/flush/sync/close errors. Distinguish tests that were actually run from source inspection and author-reported tests. Verify existing target bytes and databases are preserved in all tested refusal cases.

### Linux, if already available

If an already-installed Linux/ext4 environment is available, review and run the documented safe tests for symlink refusal, exclusive creation, collisions, concurrent writers, and preservation of existing files. Do not install tools or change system configuration.

### Durability claims

Distinguish exclusive creation, write, flush, file sync, close, and directory-entry durability. Do not claim Windows directory-entry power-loss guarantees that have not been established. The durable DB operation record, not the notice file, is the source of correctness.

## 9. Review C2R1-06 — compatibility with old T1/T2/T3 windows after migration

This was the R1 High blocker.

Review the compatibility fence as a defensive guarantee. Verify the exact historical source revisions for T1, T2, and T3. Use disposable v1 databases and separate processes if the existing environment permits:
- open an old-version Store before migration;
- migrate a disposable database using current T2;
- confirm the old Store receives a safe refusal for supported write operations after migration;
- confirm the database remains logically unchanged after the refusal;
- confirm the current v2 Store can still perform legitimate writes;
- repeat for T1, T2, and T3, including the open-operation state where safely testable.

Cover all documented write routes and relevant tables. Confirm the test uses real historical code and not a mock that simply assumes the expected result. If a negative control is already available, report it; do not modify historical source to manufacture one.

Inspect whether the authorization fence consistently applies to all legacy write routes. State clearly that this is a compatibility safeguard against old ATM versions and accidental application writes, not protection against arbitrary hostile code that can change the schema or connection setup.

## 10. Review C2R1-07 — migration and uncertain migration outcomes

Trace the migration workflow, explicit user consent, default No choice, backup creation and verification, original database identity checks, transaction boundaries, rollback/close handling, and backup retention.

Confirm the application distinguishes:
- migration verified successful;
- migration verified not applied and original v1 remains intact;
- migration outcome unknown and must not be retried or restored until reconciled.

Use bounded fault-injection tests on disposable synthetic databases for commit/verification errors, unavailable database, rollback errors, backup validation failures, and restart while state is unresolved. Confirm the exact backup path remains available in actionable error messages and no destructive restore, overwrite, retry, or deletion is suggested before state is verified. Confirm historical records survive migration and old windows are fenced.

Review the T2 decision to refuse unreleased schema-v2 databases created by T1 without a baseline. Determine whether this is consistent with the approved recovery scope, whether a user could plausibly have data in such a database, and whether the app explains a safe recovery path without implying that an older backup contains later changes. Do not downgrade or rewrite schemas.

## 11. Review C2R1-08 / C2R1-09 and regression scope

- Review Windows HANDLE, CRT descriptor, raw file, and buffered-file ownership; review Linux descriptor ownership. Check cleanup on every documented handoff failure and close failure. Inspect path-length and buffer-boundary handling.
- Verify diagnostics do not echo arbitrary untrusted database values while retaining useful record ID, field, and reason.
- Verify timestamp parsing and compatibility with supported historical versions.
- Verify empty WAL/SHM handling and journal-mode checks.
- Review changed, removed, weakened, or skipped tests and document the impact. In particular inspect the Windows ACL-denial test status and test helpers that register atm_writer.
- Verify Python 3.11+ compatibility, dependencies, simulation-only boundary, GUI behavior, and accepted T3 constraints.
- Check README claims against evidence. Distinguish single-record validation from full database validation. Do not claim untested platform, filesystem, durability, GUI, or symbolic-link behavior.
- Check for unintended files, generated databases, temporary artifacts, secrets, network/provider features, subprocess integration, or scope expansion.

## 12. Testing rules

1. Inspect available runtimes first. Use only already-installed compatible runtimes.
2. Run the full safe test suite where feasible, then targeted defensive tests for each finding.
3. Do not edit source, tests, app documentation, or governance files. Do not create patches. Temporary test scripts and fixtures may be used outside the repository with synthetic data only.
4. Do not install packages, change system settings or permissions, enable Developer Mode, elevate privileges, or start real agents.
5. Never use a real/user database or external user data.
6. Classify GUI evidence precisely: source inspection, fake-widget tests, automated actual Tk tests, headless tests, or manual visual inspection.
7. Record exact OS/build, filesystem, Python/SQLite versions, commands, test counts, pass/fail/error/skip counts, and duration. Separate Codex-executed evidence from Claude-reported evidence.
8. A skipped or unavailable test is not a pass. Environment failure is not automatically an implementation defect.
9. Do not make network/provider calls or access credentials/secrets.

## 13. Findings and official verdict

At minimum, disposition:
1. C2R1-01 — operation lifecycle and uncertain outcomes.
2. C2R1-02 — acknowledgement integrity.
3. C2R1-03 — complete visible startup report.
4. C2R1-04 — identity and database integrity.
5. C2R1-05 — notice-file safety and Windows NTFS gate.
6. C2R1-06 — old T1/T2/T3 windows after migration (High).
7. C2R1-07 — migration outcomes and backup safety.
8. C2R1-08 — resource ownership and cleanup.
9. C2R1-09 — diagnostics, timestamps, WAL, and validation claims.
10. Database write-authorization completeness in Section 7.
11. T2 schema-v2-without-baseline recovery decision.
12. Any other defect or regression found.

Every finding must include unique ID, severity (Critical/High/Medium/Low), exact file/function/line, reproducible defensive test or source evidence, impact, minimal remediation, and whether it blocks acceptance or requires an owner decision.

Use only official statuses:
- APPROVED
- APPROVED WITH NOTES
- CHANGES REQUIRED
- REJECTED

Use APPROVED WITH NOTES only if no remaining issue requires an owner decision. Use CHANGES REQUIRED for unresolved Medium/High findings or required owner decisions. Do not inflate severity. An unverified mandatory Windows gate must remain explicitly unresolved and must not be described as passed. A positive review verdict does not close the owner's Windows gate unless all four required Windows cases were actually run and passed.

## 14. Required report

Prepare one complete Markdown report at:

development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md

Include:
- review date;
- exact implementation commit, branch HEAD, parent/baseline, report blob SHA and ancestry;
- complete diff file list and scope verification;
- official verdict;
- finding-by-finding disposition for C2R1-01 through C2R1-09;
- defensive database authorization review and test matrix;
- independent legacy-process compatibility evidence for C2R1-06;
- migration and unknown-outcome analysis;
- Windows symbolic-link case table with PASS/FAIL/NOT RUN for each of the four cases;
- exact Codex test evidence and separate Claude-reported evidence;
- GUI verification level;
- platform/filesystem gates passed, failed, and unresolved;
- deviations and residual risks, including schema-v2-without-baseline;
- owner decisions required, with evidence, consequences, and options;
- explicit confirmation Codex changed no source/test/app-documentation/governance files.

## 15. Permissions and publication

The owner authorizes Codex to perform this defensive independent review only, using already available tools/runtimes and synthetic temporary test data.

Codex may use git and GitHub CLI gh within this review. The owner's standing direct instruction authorizes automatic git add, git commit, and git push for the assigned task; this direct instruction overrides older generic README wording that requires separate approval for each commit/push. Do not ask the owner to approve each commit or push.

Publication boundary:
- Create branch review/autonomous-atm-cycle2-r2 from exact reviewed implementation branch HEAD 58453cdd7be7aff4bcd586664c6ec744567182f8.
- Commit and push only development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md to that review branch.
- Do not commit/push source, tests, app README, governance documents, temporary files, or other artifacts.
- No PR, merge, deploy, release, branch-protection change, force-push, reset, rebase, amend, or history rewrite.
- Do not modify the implementation branch.
- Do not install tools, elevate privileges, change ACLs/system settings, enable Developer Mode, or bypass safeguards.
- Do not access secrets, provider accounts, credentials, API keys, or billing.
- Do not launch real Claude/Codex agents or add agent execution to the app.

Before publication, inspect the staged diff and ensure the only changed file is the required review report. If publication is blocked, do not claim it was published; report the concrete blocker. If a commit/push error leaves its outcome ambiguous, verify the remote branch and commit before retrying.

All substantive findings and test evidence belong in the GitHub report, not chat. After successful publication, the only chat response must be:

ГОТОВО
and the direct GitHub report URL.

If publication is blocked, the chat response must contain only the concrete blocker and why it prevents publication.

## 16. Stop condition

This is Cycle 2 R2. After completing the review and publishing the report, stop. Do not ask Claude to fix findings, do not launch another Codex attempt, do not prepare T3/R3, do not merge or deploy. Wait for the owner's next explicit instruction.

This review consumes the R2 review slot even if interrupted or unresolved. Be concise, skeptical, and evidence-driven.