# Claude Code — ATM Cycle 3 T2: Corrective implementation after Codex R1

## Authorization and task status

This is **Cycle 3, Claude task T2**, following completed T1 and independent Codex R1. R1 returned **CHANGES REQUIRED**. This task is implementation of the six required R1 corrections, not a new design phase.

The owner has authorized the Cycle 3 workflow and explicitly permits direct `git` and GitHub CLI (`gh`) operations within an issued task, including `git add`, `git commit`, and `git push` for the scoped changes. This permission applies only to the exact branch and files below. Do not ask for per-commit or per-push approval.

Do not launch Codex or perform a review. Stop after the implementation and report are committed and pushed.

## Repository and exact baseline

- Repository: `2255845/atm`
- Reviewed T1 branch: `development/autonomous-atm-cycle3-t1`
- Exact reviewed T1 branch tip / required source commit: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- R1 report commit: `4315c1b0dd02ff3ac1d0550766a2332b151d1f89` (the report is available on main; it is not the implementation base).
- Create branch: `development/autonomous-atm-cycle3-t2`
- Create it directly from the exact source commit above.

Before changing anything, verify the source commit exists and is the reviewed T1 branch tip. If the branch is absent, points elsewhere, or the target T2 branch already exists with unexpected history, stop and report the exact mismatch. Do not rebase, force-push, overwrite, or silently choose another base.

Read:
1. Root `README.md` on `main` (canonical ATM governance).
2. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` on `main`.
3. `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md` at commit `4315c1b0dd02ff3ac1d0550766a2332b151d1f89`.
4. The T1 implementation report `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md` at commit `3704c1672c97306348a8ef767edcb79f9a5b5b7d`.
5. Relevant source, tests, and `app/README.md`.

Do not read or use the prohibited `_AI_TEAM` directory.

## Objective and priority

Correct R1-01 through R1-06, all of which are required for acceptance. The independent reviewer found no evidence of actual user data loss, but demonstrated that current checks can overstate preservation and display guarantees. Treat these as verification and integrity defects, not as proof that production data was already lost.

Keep changes focused. Reuse the current T1 architecture and the approved Cycle 2 plan/clarification. Do not redesign unrelated components or weaken existing safeguards to make tests pass.

## Required corrections

### T2-01 / R1-01 — High: migration must not certify changed historical data

**Observed defect:** migration can return `SUCCESS` even when a fresh post-migration read shows a change to an old row. Existing checks compare projects and events comprehensively, but only selected task columns; they do not fully verify acknowledgement flags or prior intent links. History checks do not prove preservation of previous result, error, or assignee. Codex reproduced false SUCCESS for both v1 and v2 synthetic migrations, including:
- changing the result of a completed task while preserving the simulation prefix;
- changing a v2 task assignee;
- reverting an operation acknowledgement from acknowledged to pending.

**Required behavior:**
1. Verify preservation against the complete pre-migration image and a fresh post-migration read, not only selected columns or counts.
2. Compare every persisted column of every pre-existing row in all relevant tables, including task result/error/assignee and operation acknowledgement state, plus all existing intent links and history fields.
3. Preserve immutable/terminal historical data exactly. Do not permit a completed task's result, error, or other terminal fields to change.
4. Allow only narrowly defined legitimate concurrent advances that the approved plan permits and that can be proven from the durable state transition. At minimum:
   - an existing task assignee must not be silently replaced or cleared; any allowed first assignment must match a valid, attributable transition;
   - an acknowledgement flag may remain unchanged or advance only from 0 to 1; it must never move from 1 to 0;
   - an existing non-null intent link must remain intact; only a legal, validated resolution may change an unresolved link, and the change must be demonstrably attributable to that valid transition.
5. If any old row has an unexplained difference, any expected row is missing, or comparison cannot be completed reliably, the migration result must be `UNKNOWN` (or the existing conservative non-success outcome), never `SUCCESS`. Retain and report the verified backup path and preserve the original.
6. Perform the decisive comparison within the migration transaction before COMMIT where possible, and also perform a fresh read/verification after the transaction as required by the existing migration outcome model. Do not claim that a post-COMMIT comparison can undo a committed migration.
7. Do not reject valid, explicitly permitted concurrent progress merely because it occurred after the initial snapshot. Define the allowed transition set precisely and prove it; do not use broad field exclusions.

**Tests required:**
- Synthetic v1 and v2 cases, one field altered at a time for every relevant column in projects, tasks, events, operations, intents, and history.
- Explicit regression tests for completed-task result mutation, error mutation, assignee replacement/clearing, old intent-link alteration, acknowledgement 1→0, and valid 0→1.
- Missing, extra, duplicate, and unexpectedly changed rows.
- Positive controls for every allowed concurrent transition, including the legitimate second-Store task assignment / operation progression cases described in the R1 report.
- Assert the exact outcome, backup path availability, original-file preservation, and full before/after row images. Do not assert only row counts.

Use disposable synthetic databases only.

### T2-02 / R1-02 — Medium: keep UI locked until report rendering is complete

**Observed defect:** an incomplete or altered feedback display can leave editing enabled. The reviewer injected a partial display during the enable/refresh path; the app became unlocked while the report was incomplete and acknowledgement remained pending. A later display mismatch was incorrectly handled like a database-only acknowledgement failure.

**Required behavior:**
1. Keep the final report integrity/display check inside the locked refresh/render sequence.
2. Any display mismatch, partial write, readback failure, visibility failure, or rendering exception must leave the app locked and disable all editing/mutation controls.
3. Distinguish a database-only acknowledgement failure after a fully verified display from a display/render failure. The former must not falsely imply that rendering failed; the latter must not be logged or handled as merely a failed database acknowledgement.
4. Do not unlock until the exact complete report has been successfully rendered, read back, verified, and the existing acknowledgement protocol has completed as designed.
5. Recheck the first Map event and any callback that can make the window visible or editable.

**Tests required:** reproduce the R1-02 injection in a real Tkinter widget test; inject partial text after the first readback and before confirmation; inject changed text, readback failure, visibility failure, and render exceptions. Assert lock state, all relevant button/control states, durable acknowledgement flags, feedback, and recovery after a clean refresh.

### T2-03 / R1-03 — Medium: make the issued receipt immutable and bound to its issued report

**Observed defect:** the public `receipt.report` field can be reassigned. A report displayed for one operation can be rebound to another operation sharing the same token prefix, then acknowledge the wrong operation while preserving the displayed text.

**Required behavior:**
1. Make issued receipts immutable through the supported API.
2. Retain the exact issued report and the exact operation identities independently in the Presenter; do not trust caller-mutable receipt fields as the source of truth.
3. Bind a receipt to the exact report instance/content, exact operation IDs/tokens/states, Store/Presenter context, display surface, and presentation generation as appropriate to the existing design.
4. On consumption, compare the receipt against the independently retained issued record and reject reassignment, substitution, fabricated values, cross-report use, cross-store use, and same-text/different-operation substitution.
5. Preserve the existing narrow in-process threat model: this is protection against accidental API misuse, not a security boundary against hostile code in the same Python process.

**Tests required:** regression with two distinct operations whose displayed token prefixes collide; display only operation A, attempt to mutate/rebind its receipt to operation B while keeping identical report text, and prove B remains unacknowledged. Test direct mutation attempts and cross-report/cross-store receipt use.

### T2-04 / R1-04 — Medium: invalidate receipts after failed display checks or observed interruptions

**Observed defect:** after a failed display check (changed text, hidden surface, replaced surface, or acknowledgement exception), restoring the original text/surface can allow the same receipt to be reused without a new presentation. A withdraw/remap path can also reuse an old receipt.

**Required behavior:**
1. Invalidate the affected receipt immediately when a display check fails or raises.
2. Bind receipts to the exact display surface and presentation generation.
3. Require a fresh successful presentation after any observed hide, text change, surface replacement, failed readback, visibility failure, or acknowledgement attempt that leaves the receipt's display validity uncertain.
4. Ensure a receipt from an earlier Map/unmap or withdraw/remap generation cannot be reused.
5. Be explicit about the limit: the app can invalidate only transitions it observes; do not claim detection of arbitrary external/unobservable tampering.

**Tests required:** change text then restore it; hide then show; replace surface; force exceptions at show/read/visible/acknowledgement; withdraw and remap a real Tk window. In each case prove the old receipt remains invalid and a new show/presentation is required before acknowledgement can succeed. Include the previously missed restored-text case.

### T2-05 / R1-05 — Medium: preserve the backup path across interruptions

**Observed defect:** if backup publication succeeds and a later verification step or success dialog raises (including `KeyboardInterrupt`), the interruption can escape without the backup path even though the backup exists and the original remains unchanged.

**Required behavior:**
1. Track backup publication independently from later readability/equality verification.
2. Preserve the exact candidate/full backup path in every result and error path once publication may have occurred.
3. Distinguish:
   - confirmed name collision before publication;
   - publication confirmed;
   - publication uncertain;
   - published backup whose later inspection is unreadable or unequal.
4. Never discard a possible backup path merely because subsequent verification failed or an interruption occurred.
5. Preserve the migration outcome and backup reference if a success/error dialog, window close, or reporting callback is interrupted.
6. Keep original database bytes unchanged on failed/unknown migration; no automatic restore, downgrade, overwrite, rename, retry, or cleanup of original/backup.
7. A real process kill still requires a subsequent startup check; do not claim protection beyond the tested behavior.

**Tests required:** inject interruption immediately after successful publication; combine it with unreadable/failed copy inspection; interrupt the success dialog after a successful migration; test collision before publication; test ambiguous publication. Assert that the result/error shown to the caller retains the candidate backup path and accurately labels its verification state.

### T2-06 / R1-06 — Medium: reject schema-v2 without baseline before any recovery prompt

**Observed defect:** a v2 database without a trustworthy baseline is refused when opened alone, but an empty neighbouring `-journal` causes a recovery prompt before the baseline check. This conflicts with D-1.

**Required behavior:**
1. Establish whether the v2 database has a trustworthy required baseline before offering any recovery, migration, repair, or consent choice.
2. If the baseline is absent or cannot be established safely, refuse immediately without asking a question and preserve the database and all neighbours byte-for-byte.
3. Do not invoke SQLite recovery against the original. Do not repair, downgrade, convert, overwrite, restore, or export the database.
4. Keep the original and its neighbours unchanged for all untrusted/incomplete cases.
5. Cover empty journal, non-empty/interrupted journal, WAL, SHM, missing baseline, malformed baseline, and unreadable neighbour conditions. If safety cannot be established, fail closed without a recovery prompt.

**Tests required:** compare exact bytes and presence/absence of every relevant file before and after; assert zero recovery/consent questions for no-baseline cases, both with and without neighbouring journal/WAL files. Include positive controls for a valid baseline where the existing approved recovery flow is expected to be offered.

## Bounded low-priority findings

R1-07 (public Store readers may expose uncommitted state after failed rollback) and R1-08 (two factual inaccuracies in the T1 report) are Low, not blockers for this T2 task. Address them only if the fix is small, directly related, and does not expand the architecture or jeopardize the six required corrections. Otherwise:
- do not silently broaden the implementation;
- record each as not addressed in the T2 report with a short reason;
- preserve the evidence and exact descriptions from R1.
For R1-08, correct the factual statements in the new T2 report or app documentation where relevant; do not rewrite the historical T1 report.

## Existing owner decisions and release gates that remain in force

- D-4 remains approved: schema v3 and explicit-consent v2→v3 migration with verified backup.
- D-1 remains mandatory: a schema-v2 database without a trustworthy baseline is preserved unchanged and refused.
- The accepted Option A database-folder race remains an explicit residual limitation; do not claim it is eliminated.
- The four Windows NTFS symbolic-link cases remain **NOT RUN / open gate** unless they actually run and pass under an already-authorized account. Do not elevate, enable Developer Mode, change ACLs, alter permissions, or use workarounds. Do not substitute junction/Linux tests.
- Preserve the owner requirements recorded as R3-03a and R3-03b in the owner-decision document. Do not regress existing protections. They are not a license to expand this T2 scope into unrelated redesign; if a required R1 correction materially conflicts with them, stop and report the concrete conflict.
- No claims of power-loss guarantees, hostile-process protection, or human-read confirmation.

## Testing and evidence requirements

- Use synthetic disposable databases only. Never open or alter real user databases or personal files.
- Python 3.11+ remains the minimum. Do not raise the minimum version.
- No new dependencies.
- Run all relevant existing and new tests, including the full Windows suite where available. Do not weaken or delete tests to obtain a pass.
- Exercise real Tkinter widgets where the environment supports them. State whether checks were automated widget interactions or manual visual inspection; do not claim manual inspection unless actually performed.
- Report exact OS/build, Python version, SQLite version, Tk version if applicable, commands, and pass/fail/error/skip counts.
- A skipped test is NOT RUN, never PASS.
- Keep the four NTFS link cases individually marked PASS / FAIL / NOT RUN, with exact errors.
- Include focused fault-injection tests for every R1 probe and positive controls. Tests must assert persisted row values and file bytes, not just return values or row counts.
- Do not claim a test ran unless it actually ran. Separate author-run results from unavailable environments.
- Run only local tests. No network/provider calls, credentials, billing, scheduling, subprocess integration, or external services in the product.

## Allowed files and change boundary

Expected files:
- `app/atm_app/model.py`
- `app/atm_app/store.py`
- `app/atm_app/gui.py`
- `app/atm_app/presenter.py`
- `app/atm_app/service.py` only if a narrowly necessary dependency is demonstrated
- `app/tests/**`
- `app/README.md`
- new required report: `development/AUTONOMOUS_PLATFORM_CYCLE3_T2_REPORT.md`

Do not modify:
- root `README.md`;
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`;
- historical Cycle 1/Cycle 2/Cycle 3 T1 reports or prompts;
- Codex R1 report;
- unrelated files or configuration/dependency manifests.

If a necessary change falls outside the allowed list, stop and ask. Inspect the complete diff and `git status` before committing; include only allowed files.

## Non-negotiable constraints

- Windows 11 is the primary target; Python 3.11+ minimum.
- Simulation-only ATM. No actual Claude/Codex execution from the app.
- No subprocess integrations, network/provider calls, credentials, billing, scheduler, in-app Git/GitHub, or deployment behavior.
- No new dependencies.
- No system changes, installs, elevation, Developer Mode, ACL changes, or permission workarounds.
- No real user databases or personal files.
- No merge, PR, release, or deploy.
- No force-push, reset --hard, history rewrite, or destructive cleanup.

## Git and publication

- Work only on `development/autonomous-atm-cycle3-t2`, created from exact commit `3704c1672c97306348a8ef767edcb79f9a5b5b7d`.
- Git and GitHub CLI (`git`, `gh`) are authorized within this task.
- The owner explicitly authorizes automatic `git add`, `git commit`, and `git push` for scoped files to this exact branch.
- Commit and push the implementation and T2 report to that branch.
- Do not push to main or any other branch. No force-push, PR, merge, release, or deploy.
- Before committing, inspect `git status` and the complete diff; commit only allowed files.
- Record exact source SHA, branch, implementation commit SHA, changed-file list, and test evidence in the report.

## Required T2 report

Create `development/AUTONOMOUS_PLATFORM_CYCLE3_T2_REPORT.md` with:
1. exact baseline and resulting commit SHA;
2. implementation summary for each R1-01 through R1-06;
3. for each finding, the exact regression test(s), commands, and observed results;
4. before/after persisted-row and file-byte verification evidence for migration cases;
5. receipt immutability, binding, invalidation, and display-generation semantics;
6. backup publication/verification states and how paths survive interruptions;
7. no-baseline refusal behavior and zero-prompt evidence;
8. all changed files and reasons;
9. OS/build, Python, SQLite, Tk versions and exact test counts;
10. GUI test type and limitations;
11. each NTFS symbolic-link case marked PASS / FAIL / NOT RUN with exact evidence;
12. R1-07 and R1-08 status (fixed or not addressed with reason);
13. unresolved defects, risks, owner decisions, and release gates;
14. explicit statement that Claude's self-test is not independent Codex review.

Do not claim that T2 resolves the R1 review until independently reviewed.

## Stop conditions

Stop the affected subtask and report if:
- exact baseline or branch state does not match;
- a correction requires a new owner decision or a material architectural change beyond the approved plan;
- a test suggests possible data loss and cannot be safely isolated;
- a safe migration/backup outcome cannot be established;
- a required change falls outside the allowed files;
- implementation would require a dependency, system change, permission change, real user database, or external action.

Continue independent in-scope corrections when one subtask is blocked. Do not silently make an unauthorized design choice.

After committing and pushing the implementation and report, stop. Do not launch Codex, start T3, open a PR, merge, release, or deploy.

## Final response format

Reply to the owner only:
`ГОТОВО`
and direct GitHub links to the T2 report and implementation commit/branch.

If blocked, reply only with the concrete blocker and why it prevents completion.
