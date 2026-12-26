# Claude Code — ATM Prototype Step 1: Resolve Codex R47 Findings

**Repository:** 2255845/atm  
**Reviewed baseline:** `cd92169e65ab453e99b04f4d761e67a41f34daf8` (R47 report; implementation reviewed was `cda14016cce3864569b22f2703d738eccf94aaa7`)  
**Working copy:** `D:\\gh\\projects\\ATM`  
**Output report:** `r48.md` (English)  
**Scope:** corrective maintenance of Step 1 only. Do not start Step 2.

## 1. Safe repository setup

1. Inspect the working copy path, current branch, HEAD, `git status --short --branch`, remotes and local commits. Do not assume it is current.
2. Work only in `D:\\gh\\projects\\ATM`. Do not access or modify `D:\\gh\\projects\\_AI_TEAM` or any other sibling/parent project directory.
3. If the working tree is not clean, the branch is not `main`, or local commits/divergence exist, STOP without modifying anything and report the blocker.
4. If clean and on `main`, fetch `origin` and fast-forward only to the exact current `origin/main`. Never reset, rebase, force-push, discard changes, or use a non-fast-forward update. Verify that the resulting HEAD contains the reviewed implementation and R47.
5. Create a new branch named `prototype/step1-r47-fixes` from that verified HEAD. Do not commit implementation changes to `main`.
6. Before committing, use a one-command Git identity override with the account's GitHub noreply identity (GitHub numeric account ID 354637036; username 2255845): `2255845` / `354637036+2255845@users.noreply.github.com`. Do not change global or repository Git configuration. If this identity is rejected, STOP and report; do not use a personal email.
7. Do not modify or delete any files outside `prototype/`, except the required root-level numbered report `r48.md` under the standing owner instruction to publish numbered reports.

## 2. Required fixes

Resolve all five confirmed code findings and the documentation finding in R47. Keep changes minimal and consistent with the existing standard-library design.

### R47-01 — prevent fabricated completion (High)
- Make the orchestrator/dispatch path the only supported way to start and finish a run.
- Prevent callers from directly using public store transitions to manufacture a successful completion without a quota check and actual assigned emulator invocation.
- Bind a completion to the current dispatch/run so an old or reopened interrupted run cannot be completed by injecting a result.
- Preserve explicit interrupted/recovery semantics; do not silently treat an interrupted run as success.
- Add regression tests for direct start/finish attempts, blocked dispatch, and completion of a reopened interrupted run.

### R47-02 — validate emulator outcomes (High)
- Validate runtime result type, require `success` to be an actual `bool` (not truthy/falsy coercion), and require meaningful result text according to the existing model contract.
- Treat malformed values, including `None`, string booleans and empty/whitespace text, as explicit execution failures; never mark them completed.
- Ensure no malformed return leaves a task silently running because validation happened outside the error-handling path.
- Preserve KeyboardInterrupt/process-interruption semantics as distinct from ordinary failure.
- Add regression tests for each malformed case and for valid success/failure.

### R47-03 — quota check before emulator lookup (Medium)
- For an unregistered/missing emulator role, first evaluate and persist the quota block/observation according to fail-closed policy.
- Unknown, unavailable, suspected-exhausted or exhausted quota must block dispatch before emulator lookup and must not invoke any emulator.
- If quota is available but the assigned emulator is missing, return a distinct explicit configuration error; do not silently reassign to another agent.
- Add tests for both paths and assert emulator invocation count is zero on blocked paths.

### R47-04 — prevent conflicting pause reason metadata (Medium)
- Reserve the event metadata key used for the canonical pause reason, or reject conflicting caller-supplied values.
- Ensure task pause reason and event pause reason cannot disagree.
- Add a persistence/reopen regression test.

### R47-05 — validate quota observation types and ordering (Medium)
- Require `reset_is_reliable` to be an actual Boolean; strings such as `"false"` must be rejected and must never produce a countdown.
- Prevent an older quota observation from replacing a newer observation. Use a clear deterministic ordering rule based on existing timestamps/sequence data; if reliable ordering cannot be established, fail closed rather than downgrade a newer exhausted state.
- Preserve the rule that a reset countdown is informational only and expiry never authorizes dispatch.
- Add regression tests for wrong types, stale observations, and expired reset behavior.

### R47-06 — document owner policy (Medium)
Update the living `prototype/README.md` to state the owner's decision precisely:
- For a real agent, unavailable or unknown quota telemetry requires a warning and a separate explicit owner approval for **each individual launch**.
- Without that approval, the launch is blocked.
- Approval is not reusable and does not authorize automatic fallback or agent substitution.
- No automatic launch or fallback.
- Step 1 contains emulators only and remains fail-closed; this policy does not authorize connecting real CLI agents or starting Step 2.
Keep historical report text historically accurate; do not rewrite old reports to pretend the decision existed earlier. Update `STEP_1_REPORT.md` only if it currently presents the policy as unresolved rather than clearly historical.

## 3. Additional focused tests (R47-07 recommendations)

- Add an independent expected transition matrix in tests; do not derive expected results from the implementation's `TRANSITIONS` constant.
- Cover both Claude and Codex emulator success and failure.
- Assert zero emulator calls on every blocked quota path.
- Correct the README/report wording about the audit hook: it observes selected Python audit events, is not a security sandbox, and does not prove absence of all filesystem/process/network activity.
- Do not broaden into general hardening or unrelated redesign.

## 4. Constraints

- Python standard library only; SQLite and `unittest` only.
- No new packages, GUI, web/network features, real Claude/Codex CLI, provider API access, credentials, subprocess-based agent execution, Stage 0A, real projects or production data.
- Do not change Windows, WSL, PATH, registry, security settings, global Git settings, or install/update software.
- Do not access or modify `D:\\gh\\projects\\_AI_TEAM` or any other folder under `D:\\gh\\projects` except the ATM working copy explicitly named above.
- Do not modify architecture documents, document register, root README, or files outside `prototype/`, except `r48.md`.
- Do not start Step 2. Do not merge the branch into `main`.

## 5. Verification and delivery

1. Run the complete standard-library test suite from the corrected branch using the available supported Python interpreter. Record exact interpreter version and exact command.
2. Add/run focused regression tests for every finding above. Do not claim tests passed unless the command actually completed successfully.
3. Inspect the final diff and confirm only permitted paths changed.
4. Commit the implementation and tests on `prototype/step1-r47-fixes`; push that branch. Do not merge.
5. Publish `r48.md` in the same branch, in English. Include:
   - baseline and final commit SHA;
   - each R47 finding and exact resolution (or explicitly unresolved);
   - changed file list;
   - test commands, interpreter version and actual results;
   - any limitations or skipped checks;
   - confirmation that no real agents, Stage 0A, real projects, other sibling folders, system settings or packages were touched;
   - confirmation Step 2 was not started and branch was not merged.
6. Stop after publishing. Do not start Codex review yourself, do not implement Step 2, and do not perform follow-up cleanup.

**Acceptance target:** R47-01 through R47-06 resolved with regression coverage; R47-07 focused coverage/documentation corrections completed; full test suite passes; branch and report published. A report alone is not proof—include exact commit and test evidence.
