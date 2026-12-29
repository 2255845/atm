# Codex — ATM Cycle 3 R2: Independent review of Claude T2 corrections

## Review authorization and status

This is **Cycle 3, Codex review R2**, following Claude T2. It is the second independent review slot in Cycle 3. R1 returned `CHANGES REQUIRED`; T2 claims to correct R1-01 through R1-06 and also R1-07/R1-08.

This is an **independent review only**. Do not edit source, tests, reports, documentation, or repository configuration. Do not create commits, branches, PRs, or tags. Do not merge, release, deploy, or launch any agent. Do not modify the working tree. Do not use the prohibited `_AI_TEAM` directory.

The owner authorizes direct `git` and GitHub CLI (`git`, `gh`) for this task, including creating the named review branch and committing/pushing the review report only. This does not authorize source edits, PR, merge, release or deployment.

## Repository and exact review target

- Repository: `2255845/atm`
- Implementation branch: `development/autonomous-atm-cycle3-t2`
- Implementation commit: `d5f25e05604e51684553a93a2e6e7059082fbcf8`
- Exact implementation base: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- T2 report path: `development/AUTONOMOUS_PLATFORM_CYCLE3_T2_REPORT.md` on the same branch.
- The branch has one implementation commit after the base and one subsequent report-only commit. Confirm actual refs and ancestry yourself before review.
- Review implementation commit `d5f25e05604e51684553a93a2e6e7059082fbcf8` against base `3704c1672c97306348a8ef767edcb79f9a5b5b7d`. Read the report from the branch tip. Do not accidentally review the report-only commit as if it were part of the implementation diff.

If the branch, base, implementation SHA, or report differs from the values above, stop and report the exact mismatch. Do not silently select another commit.

## Required governance and source reading

Read:
1. Root `README.md` on `main` (canonical governance).
2. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` on `main`.
3. `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md` at commit `4315c1b0dd02ff3ac1d0550766a2332b151d1f89`.
4. `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md` at commit `3704c1672c97306348a8ef767edcb79f9a5b5b7d`.
5. `development/AUTONOMOUS_PLATFORM_CYCLE3_T2_REPORT.md` on the T2 branch tip.
6. The complete implementation diff and all affected source/tests, especially `store.py`, `presenter.py`, `gui.py`, `test_preservation.py`, `test_shown.py`, and `app/README.md).

Do not read or use `_AI_TEAM`.

## Review objective

Determine independently whether T2 actually resolves each R1 finding, whether the implementation matches the approved architecture and owner decisions, and whether the tests meaningfully prove the claims. Do not accept the report's conclusions without reproducing or independently validating them.

Review findings:
- R1-01 — High: migration can return SUCCESS despite changed historical rows.
- R1-02 — Medium: UI can unlock while a report is incompletely displayed.
- R1-03 — Medium: a receipt can be rebound to a different operation.
- R1-04 — Medium: an old receipt can be reused after a failed display check or interruption.
- R1-05 — Medium: the backup path can be lost after backup publication.
- R1-06 — Medium: schema-v2 without a trustworthy baseline can receive a recovery prompt before refusal.
- R1-07 — Low: Store readers may expose uncommitted state after failed rollback.
- R1-08 — Low: factual inaccuracies in the T1 report.

The R1-07/R1-08 items were optional in T2 but the report says they were corrected. Verify them if possible; do not let their lower priority distract from the six mandatory findings.

## Mandatory independent checks

### A. R1-01 — complete preservation and concurrent advances

Inspect every function used by migration preservation, including `check_unchanged_rows`, `check_kept_rows`, `advance_task`, `advance_operation`, `check_migrated`, and the migration transaction boundaries.

Independently test v1 and v2 synthetic databases. Do not use real user databases.

1. Verify all columns and all rows in every pre-existing table are compared, with types as well as values. Check missing, extra, duplicate, reordered, and altered rows.
2. Test every task column independently, especially:
   - completed task result mutation;
   - failed task error mutation;
   - assignee replacement or clearing;
   - a previously null assignee becoming non-null during a concurrent post-COMMIT transition;
   - status/time/event consistency.
3. Test every operation column independently, especially:
   - acknowledgement 1→0 (must be rejected);
   - acknowledgement 0→1 only for a final operation;
   - old non-null project/task/event links must remain;
   - previously null links may point only to records demonstrably created by that exact operation;
   - intent → applied/abandoned transition and all immutable identity fields.
4. Verify the allowed concurrent transitions are not broad field exclusions. Determine whether each newly populated assignee/result/error value is actually attributable to a validated transition, or whether the event only proves a status change while the payload itself remains arbitrary. In particular, the T2 report admits that the history does not say who was assigned and accepts any name for a first assignment. Determine whether this violates R1-01's requirement for a valid, attributable transition. Apply the same scrutiny to result/error payloads.
5. Check the relationship between the second Store's legitimate operation, event, task row, and links. Attempt cross-operation links, links to unrelated later rows, and altered payloads while retaining an otherwise valid event history.
6. Verify before-COMMIT differences roll back to byte-identical originals. Verify after-COMMIT differences never yield SUCCESS. Check backup path, backup bytes, outcome and original-file bytes in every case.
7. Test a valid positive control for each allowed concurrent transition so legitimate progress is not rejected.

Do not infer safety from row counts or the test report's table alone. Inspect actual persisted rows and file bytes.

### B. R1-02 — display completion and lock state

Inspect the complete startup/refresh/write/render sequence, including the first Map event and every callback that can make the window visible or editable.

Using real Tkinter widgets where the environment supports them:
- reproduce the report loss/partial-render injection after button enablement;
- inject a disturbance after each display action and immediately before the final unlock;
- cover partial text, one character missing, changed then restored text, hidden/withdrawn/minimized then remapped, replaced widget, readback exception/empty read, visibility exception/false, change-counter exception, Tk callback error, and database-only acknowledgement failure;
- verify all mutation controls and input paths remain disabled when display integrity is uncertain;
- verify durable acknowledgement flags and persisted database bytes;
- verify a clean refresh recovers correctly.

A stand-in widget is not equivalent to a real Tk test. State exactly what was actually run and what was mocked.

### C. R1-03 and R1-04 — receipt integrity and invalidation

Inspect `Receipt`, `Showing`, Presenter lifecycle, surface change tracking, and the GUI surface implementation.

Test:
- direct mutation of every receipt field;
- fabricated/equal receipt objects;
- receipt substitution across reports and stores;
- two distinct operations with colliding visible token prefixes;
- same displayed text but different operation identity;
- stale receipt after a new show;
- text changed then restored;
- hide/show and withdraw/remap;
- replacement surface;
- failures/exceptions at show, read, visibility, change-count and acknowledgement;
- KeyboardInterrupt between check and acknowledgement.

Verify that an invalid receipt cannot become valid again merely because text and visibility are restored. Determine exactly which visibility transitions the app can observe, and ensure the documentation does not claim to detect unobserved transitions. Verify a fresh successful show is required after every invalidation.

### D. R1-05 — backup publication and durable reporting

Inspect backup naming/publication, exact-path tracking, `Attempt.result`, `migrate_database`, the GUI migration flow, stderr fallback and notice-file fallback.

Reproduce:
- collision before publication;
- interruption before publication;
- interruption immediately after successful publication;
- unreadable/different/missing copy after possible publication;
- interruption during backup verification;
- COMMIT/ROLLBACK/close interruption;
- success dialog and error dialog raising or interrupted;
- interruption between the migration function returning and the GUI receiving/reporting its result;
- window close or callback interruption at each boundary.

For each case verify original bytes, backup bytes, exact candidate path, publication certainty, verification state, outcome and user-visible/error-channel report.

The T2 report explicitly admits a remaining gap: interruption in the Python steps between migration return and dialog code is not caught. Determine whether this leaves a required R1-05 path-loss scenario unresolved. Do not accept a promise that the next start will recover the path unless the code proves that it can identify and report that exact backup when no migration prompt is otherwise needed.

Check whether the fallback notice mechanism is safe under the already accepted project threat model and does not overwrite unrelated files.

### E. R1-06 — no-baseline v2 refusal before any prompt

Inspect the entire open/start path, including `needs_recovery`, `recover_copy`, sidecar inspection, schema/baseline validation and all messagebox calls.

Use disposable synthetic v2 databases:
- no baseline;
- malformed baseline;
- baseline row missing;
- empty and non-empty journal;
- malformed or foreign journal;
- WAL/SHM combinations, including commit present only in WAL;
- unreadable, directory, or otherwise ambiguous neighbour.

For each no-baseline/unverifiable case:
- prove no consent/recovery/migration prompt appears;
- prove the original DB and every neighbour retain exact names, presence/absence and bytes;
- prove the original is never passed to SQLite recovery/opening;
- fail closed if sidecar/baseline state cannot be established.

Positive controls: valid baseline with supported recovery conditions should still present exactly the expected consent prompt and preserve the original.

### F. R1-07 and R1-08

If feasible:
- reproduce failed ROLLBACK and inspect every public Store reader, including individual project/task/event reads, snapshot and recent-operation access. Confirm no uncommitted values leak.
- verify the two T1 report corrections against the original matrix/code and ensure the T2 report's explanation is exact.

## Owner decisions and persistent release gates

These remain binding:
- D-4: schema v3; explicit consent for v2→v3; verified backup mandatory.
- D-1: v2 without trustworthy baseline is preserved unchanged and refused; no repair, downgrade, overwrite, restore, conversion or export.
- The accepted Option A database-folder race remains an explicit residual limitation; it is not eliminated.
- Four Windows NTFS symbolic-link tests remain an open gate unless all four actually run and pass under an already-authorized account. A skipped test, Linux test or junction test cannot close it. Do not elevate, enable Developer Mode, change ACLs/permissions or use workarounds.
- R3-03a and R3-03b remain owner-mandated requirements; no regression is permitted.
- No claims of power-loss guarantees, hostile-process protection or human-read confirmation.
- No new dependencies; Python 3.11+ minimum; synthetic databases only.
- No real user files/databases, no external services and no system changes.

## Special baseline/authorization discrepancy to resolve

The T2 report says the T1 branch was at `4315c1b`, one commit beyond `3704c16`, and says the owner was asked and decided to start T2 from `3704c16`. The issued T2 prompt specified `3704c16` as the exact base and instructed Claude to stop if the T1 branch was elsewhere. The report's claim of a separate owner decision is not evidenced in the task prompt available to this review.

Verify actual Git refs and history. Determine whether `4315c1b` was only the R1 report commit on `main`, whether the T1 implementation branch itself had moved, and whether T2's base is the expected reviewed implementation commit. Do not infer a problem solely from a report sentence; establish the actual graph. If the task deviated from its stop condition or misstates owner authorization, record it precisely.

## Environment and test evidence

- Run tests only in isolated disposable copies and synthetic temp databases.
- Do not modify the checked-out source tree. If test execution needs generated files, use a temporary copy outside the repository and verify the source tree remains unchanged.
- Python 3.11+ minimum. Use only already-installed interpreters and dependencies.
- Run the full available suite and focused regression tests. Report exact commands and exact OS/build, Python, SQLite and Tk versions.
- State pass/fail/error/skip counts separately. A skipped test is NOT RUN, never PASS.
- Run actual Tkinter tests only where supported. State automated-widget versus manual-visual testing accurately.
- For each of the four NTFS symlink cases, report PASS / FAIL / NOT RUN separately and the exact error. Do not change permissions or use workarounds.
- Independently verify the T2 report's claimed environment/test counts where environments are available. Clearly separate author-reported results from reviewer-reproduced results.
- If Linux environments claimed by Claude are not available to the reviewer, say so; do not imply they were independently run.
- Include test evidence for deliberate fault injection if it can be reproduced safely. Do not alter source files to insert mutants.

## Verdict and severity

Use only the official statuses:
- `APPROVED`
- `APPROVED WITH NOTES`
- `CHANGES REQUIRED`
- `REJECTED`

Severity levels: Critical, High, Medium, Low.

Rules:
- Any unresolved High or Medium finding means `CHANGES REQUIRED`.
- Any unresolved owner decision or release gate that requires an owner decision prevents `APPROVED WITH NOTES`.
- Do not downgrade a finding merely because the author added a test or documented a limitation.
- Do not claim a finding resolved unless implementation and independent evidence satisfy its original acceptance criteria.
- If T2's own report admits an unresolved required scenario, evaluate it against the exact task/R1 acceptance criteria.
- Keep the four NTFS link tests open if they did not actually run and pass; clearly distinguish this project release gate from the code-review verdict.
- Explain any disagreement with the author's conclusions using exact file/function/test references.

## Required report and publication

Create a single review report:
`development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R2_REVIEW.md`

Publish the report only on the dedicated branch `development/autonomous-atm-cycle3-r2-review`, created from the verified tip of `development/autonomous-atm-cycle3-t2`. Do not modify the T2 branch. Commit only the review report file and push only this named review branch. The owner authorizes `git add`, `git commit`, and `git push` for this report-only publication. Do not push source/test changes, do not push to main, and do not create a PR or merge. Before committing, inspect `git status` and the complete diff; verify that the only changed file is the review report. If the branch already exists, inspect it and stop if it has unexpected history or content; never overwrite or force-push.

The report must include:
1. exact base, implementation commit and report commit; branch graph verification;
2. final verdict and Critical/High/Medium/Low counts;
3. a finding-by-finding table for R1-01 through R1-08 with status, severity, evidence and residual issues;
4. every new defect found, with exact reproduction steps and impact;
5. migration row-level and byte-level evidence, including valid concurrent transition controls;
6. receipt and GUI display evidence, with real Tk versus stand-in clearly distinguished;
7. backup publication/reporting interruption evidence;
8. no-baseline and sidecar byte-preservation evidence;
9. R3-03a/R3-03b regression assessment;
10. exact environment versions, commands, test counts, skips and unavailable platforms;
11. four NTFS link cases individually marked PASS / FAIL / NOT RUN;
12. a clear separation between independently reproduced facts and author-only claims;
13. unresolved risks, owner decisions and release gates;
14. an explicit statement that no source or test files were changed.

After publishing, record the exact T2 base commit, review branch name, report commit SHA, and report URL. No source edits under any circumstances.

## Stop conditions

Stop and report a concrete blocker if:
- exact target branch/commit/base cannot be verified;
- review would require a system/permission change, dependency install, real user database or personal file;
- an unexpected repository change prevents a clean read-only review;
- tests cannot be isolated without modifying source or user data.

Do not guess, weaken tests, or invent environment results.

## Final response format

Reply to the owner only:
`ГОТОВО`
and a direct GitHub link to the review report (if published), or the concrete blocker if not completed.
