# Claude Cycle 2 T3 — Plan only: address Codex R2 blockers

**Language:** English  
**Repository:** 2255845/atm  
**Cycle:** Cycle 2, third and final Claude task slot (T3)  
**Task type:** PLAN ONLY — no implementation in this assignment  
**Implementation branch:** development/autonomous-atm-cycle2-t1  
**Required starting branch HEAD:** 58453cdd7be7aff4bcd586664c6ec744567182f8  
**Code under review:** f90fd66b5249cf0a971c0db67a3399adb0758560  
**Independent R2 review:** ae72524dbf992154be762931b8f048964345211b  
**R2 report:** development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R2_REVIEW.md  
**Required plan:** development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md  
**Required task report:** development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_REPORT.md

## 1. Assignment and stop condition

Prepare a detailed, evidence-based implementation plan for the unresolved Cycle 2 R2 findings. This is a plan-only task. Do not modify application source code, tests, application documentation, schema, database files, or governance documents. Do not begin implementation.

Read the canonical root README.md and OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md on main. Do not read the prohibited _AI_TEAM directory. Read the full T2 implementation prompt, T2 plan/report, R1 report, and R2 report. Inspect the exact T2 code and relevant tests before proposing changes.

After publishing the plan and plan report, stop and wait. ChatGPT will review the plan and present any remaining owner decision. No implementation is authorized by this task. This consumes the T3 Claude task slot even if interrupted or unresolved. It is the final Claude task slot in Cycle 2; do not assume another task will be authorized.

## 2. Target identity and scope

Before analysis, verify:
- implementation branch is development/autonomous-atm-cycle2-t1;
- expected HEAD is 58453cdd7be7aff4bcd586664c6ec744567182f8;
- code commit is f90fd66b5249cf0a971c0db67a3399adb0758560;
- R2 report commit is ae72524dbf992154be762931b8f048964345211b;
- ancestry and report target match.

If the branch has moved, identify the exact movement and stop if the target is ambiguous. Do not silently plan against different code.

The task is to plan minimal, testable fixes for:
- R2-01 — operation lifecycle, uncertainty and acknowledgement boundaries;
- R2-02 — acknowledgement must not discard unresolved or unpresented results;
- R2-03 — complete startup report, exact displayed/acknowledged set, and safe behavior on partial rendering;
- R2-05 — incomplete field-level SQL authorization contract;
- R2-06 — migration close/verification errors, backup path preservation, and accurate three-outcome messaging.

Also assess the two non-blocking findings:
- R2-07 — malformed text/SQLite decoding errors can leak raw marker/value content into diagnostics;
- R2-09 — compatibility and filesystem guidance overstates some refusal/detection behavior.

Address R2-08 as a product/owner-decision boundary, not as permission to invent a recovery migration:
- T2 refuses schema-v2 databases created by Cycle 2 T1 that lack a baseline.
- Such a database may contain real user-created projects/tasks despite the previous build being unreleased.
- The conservative default is to preserve the original database unchanged, refuse normal writes/opening where integrity cannot be established, and clearly explain that an older v1 backup does not contain later v2 data.
- Do not downgrade, rewrite, auto-repair, delete, overwrite, or automatically restore such a database.
- Do not implement an unapproved recovery path.
- In the plan, compare safe options (retain the original as an inaccessible preserved artifact; separately commission a read-only/export-based recovery tool; or another clearly justified option). State the data-loss and integrity implications of each. Identify exactly what decision the owner must make before any recovery implementation. Propose the safest immediate UI wording and user instructions that do not imply the old backup contains the later data.
- Do not treat this plan task as the owner's approval for a recovery procedure. No real/user database may be opened or used.

## 3. R2-01 — operation uncertainty and acknowledgement

Trace the complete lifecycle: durable intent, apply transaction, terminal state, fence/abandonment, reconciliation, acknowledgement, restart, and multiple windows.

Plan fixes so the UI and Store consistently distinguish confirmed success, confirmed no-mutation failure, and UNKNOWN. Ensure:
- first intent COMMIT ambiguity cannot be displayed as definite failure;
- operation identity and user input remain recoverable while state is unknown;
- no duplicate submission is enabled before reconciliation;
- acknowledgement cannot clear unresolved or unpresented operations;
- acknowledgement is atomic and limited to the exact fully rendered report set;
- local state is changed only after durable acknowledgement succeeds;
- every failure/exception path has explicit state semantics.

Codex R2's concrete evidence and affected functions/tests must be mapped into the plan. Include test cases for first-intent COMMIT ambiguity, failed fence, process restart, direct Store acknowledgement, batch acknowledgement, duplicate submission, and multiple windows. Do not weaken existing protections.

## 4. R2-02 / R2-03 — complete startup reporting

Plan a UI/reporting contract where every pending result is visible in a scrollable accessible surface before acknowledgement. Include more than four results, mixed unresolved/terminal results, long Unicode content, refresh errors, widget/render failures, and acknowledgement failures.

The exact set acknowledged must equal the exact set successfully rendered in the final report. If complete rendering cannot be established, retain the lock and do not acknowledge. Do not claim that rendering proves a human actually read the report. Explain how the UI avoids silently losing results when refresh or feedback fails.

## 5. R2-05 — exact database field authorization

Plan a least-privilege, field-complete application write contract. Compare every mutable schema column and every authorized operation. In particular:
- project creation: announced identity and all initial fields;
- task creation: identity, project, title, description, initial status, nullable fields, timestamps and generated values;
- assignment/status changes: intended assignee/status and every field that must remain unchanged;
- simulation start/outcome/interruption: task identity, event identity, status, timestamp, note/result/error and operation links;
- operation intent, terminal transition, acknowledgement;
- protected baseline and historical records.

For each operation, specify the complete expected before/after record contract, what must be bound to the connection-local announcement, what is generated by the database/application, and what is verified before COMMIT. Include safe negative regression tests proving malformed or unauthorized application requests are refused and unrelated columns/records remain unchanged. Do not design bypasses, hostile-process procedures, exploit code, or a security guarantee against a process intentionally changing the schema or registering its own SQL function. Keep the threat model explicit: this is protection against old application versions and accidental application writes, not cryptographic protection against a hostile process.

Prefer a minimal, auditable design. If complete binding is impractical, explain the exact limitation and propose a fail-closed alternative. Do not expand scope into a general database security framework.

## 6. R2-06 — migration outcome and backup path

Plan a single guarded three-outcome boundary covering every operation after backup creation, including close/cleanup failures:
- SUCCESS — migration and required verification established;
- FAILED — migration did not apply and original v1 state is verified unchanged;
- UNKNOWN — neither outcome can be established safely.

The plan must retain the exact backup path in every relevant error/result, distinguish previously verified from currently available/verified backup state, and never advise restore/retry/delete/overwrite while outcome is UNKNOWN. Include post-COMMIT close failure, backup missing/altered/unavailable, failed verification, rollback failure, process exit/restart, and GUI message tests. Ensure cleanup errors cannot escape and replace the meaningful migration result. State precisely which file(s) must be verified before any recovery recommendation.

## 7. R2-05 Windows NTFS acceptance gate — mandatory and unresolved

The four Windows NTFS symbolic-link cases remain an explicit owner acceptance gate:
1. link to an ordinary existing file;
2. link to a valid ATM database;
3. link to a directory;
4. link to a missing target.

Codex could not create the links because Windows returned WinError 1314. Do not treat this as passed. Plan safe tests that can run only in an already-authorized environment. Do not elevate, enable Developer Mode, change ACLs/permissions, alter system settings, or work around restrictions. If unavailable, record NOT RUN. The plan must keep the gate open until all four cases are actually run and pass.

Also preserve existing tests for hardlinks, junctions/reparse points, collisions, concurrent creation, ordinary/empty/read-only/DB files, and write/flush/sync/close errors. Do not claim Windows directory-entry power-loss durability that has not been established. The durable database operation record remains the source of correctness.

## 8. R2-07 / R2-09 low findings

Propose bounded fixes/tests for malformed database text that can leak through SQLite decoding exceptions, retaining safe table/field/record context without echoing raw values or exception payloads.

Correct documentation to describe compatibility refusal by behavior rather than predicting one exact error string. State Linux filesystem-identification limitations and do not claim physical locality/removability from ext4 identification. Preserve the accepted T3 Option A database-folder race; do not reopen it merely because it exists.

## 9. Cross-cutting constraints

Preserve:
- Python 3.11+ minimum; do not silently raise it.
- Standard library only; no new dependencies.
- Simulation-only application boundary.
- No real Claude/Codex execution from the application.
- No network/provider integration, credentials, API keys, billing, subprocess-based agent execution, scheduler, automatic retries, in-app Git/GitHub, or deployment.
- Existing schema/data safety and user-consent requirements.
- The previously accepted T3 Option A residual race and all other owner decisions.
- No use of real/user databases or external personal data.

Do not install packages, elevate privileges, change system settings/ACLs, enable Developer Mode, or change environment configuration. Use only already available tools/runtimes and synthetic disposable fixtures if any inspection requires execution. This task is plan-only; no application tests need to be executed unless a read-only inspection is essential to verify a claim. Do not claim tests were run if they were not.

## 10. Required plan contents

Create development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md with:
1. verified target commit and branch ancestry;
2. complete finding-to-change mapping for R2-01, R2-02, R2-03, R2-05, R2-06, R2-07 and R2-09;
3. separate R2-08 owner-decision analysis with safe options and recommended conservative default;
4. exact files/modules/functions expected to change and why;
5. data model/transaction/GUI state changes, if any;
6. implementation sequence and dependencies;
7. precise acceptance tests and failure-injection matrix;
8. Windows four-link gate, with no claim of completion;
9. migration and recovery safety;
10. compatibility, Python 3.11+, dependency and scope checks;
11. risks, residual limitations and owner decisions;
12. explicit out-of-scope list;
13. estimated complexity and any environment blockers.

Create development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_REPORT.md with:
- concise summary;
- target identity;
- files inspected;
- plan artifact link;
- unresolved questions and owner decisions;
- confirmation that no source/tests/app docs/governance/schema/database files were modified;
- confirmation that no implementation or real database operation was performed.

## 11. Permissions and GitHub publication

Claude may use git and GitHub CLI gh within this assigned task. The owner's standing direct instruction authorizes automatic git add, git commit and git push for the assigned task; this direct instruction overrides older generic README wording that requires separate approval for each commit/push. Do not ask for approval for each commit/push.

Publication is limited to:
- implementation branch: development/autonomous-atm-cycle2-t1;
- commit only the two required plan artifacts:
  - development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md
  - development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_REPORT.md

Before commit, inspect staged diff and confirm only these two files are staged. Commit and push only these files to the named branch. Do not change main, create a PR, merge, deploy, release, force-push, rebase, amend, reset, change branch protection, or alter any other branch. Do not modify source, tests, application README, governance, historical reports, or database files.

If branch HEAD has advanced since the expected starting commit, do not overwrite or reset it. Reconcile ancestry and report the exact current state. If commit/push outcome is ambiguous, verify the remote branch before retrying.

## 12. Chat response and stop

All substantive findings and planning details belong in the GitHub artifacts, not chat. After successful publication, reply only:

ГОТОВО
and the direct GitHub link to development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md.

If publication is blocked, reply only with the concrete blocker and why it prevents publication.

After publication, stop and wait for ChatGPT/owner review. Do not implement, do not ask Codex to review, do not create T4/R4, do not merge or deploy.