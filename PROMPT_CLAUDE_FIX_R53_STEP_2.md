# PROMPT — Claude: fix Codex R53 findings in ATM Step 2

Implement only the three findings below. Do not start Step 3.

## Exact source and branch
- Repository: `2255845/atm`
- Source branch: `prototype/step2-ui`
- Exact source HEAD: `f321b15d054e0031cd987733e3c16abbe748ba7e`
- Step 2 implementation commit: `45db35819d8cd6c5a36549b12077870448b45ae5`
- Step 2 executor report: `r52.md`
- Codex independent review: `review/step2-r53`, report `r53.md`
- Create a NEW branch `prototype/step2-r53-fixes` from the exact source HEAD above. If it already exists locally or remotely, stop and report; do not reuse, reset, overwrite or force-push it.
- Work only in `D:\gh\projects\ATM`. Inspect current branch, HEAD, status, remotes and local commits first. Preserve unrelated work. If the working tree is not clean or the exact source cannot be reached safely, stop and report.

## Required fixes

### 53-01 Medium — validate candidate database completely before switching
Current defect: `Controller.open()` checks `store.tasks()`, then closes the active database. A file with the ATM application_id and a readable tasks table but missing/corrupt events schema can pass this check, replace the active session, and fail later when details/history are requested.

Fix requirements:
- Validate a candidate database fully before closing or changing the currently active database, orchestrator or in-memory quota observations.
- Validation must confirm the required task and event schema, readable task rows and readable event history for every task. Confirm the expected append-only journal protections are present without mutating the candidate.
- If any validation fails, close only the candidate; preserve the active database path, task access and simulated quota observations unchanged.
- Ensure a failed task-detail/history load cannot leave the details text widget editable; restore disabled state reliably (e.g. try/finally).
- Do not silently repair, migrate, initialize, overwrite or delete anything in an existing candidate database.
- Add regression tests for a matching ATM application_id with a missing events table and other incomplete journal schema. Verify the current healthy database and its quota observation remain active after each failed open.

### 53-02 Medium — fractional reset countdown
Current defect: quota display truncates current UTC time to whole seconds before checking reset expiry, so it can display a positive countdown after the reset instant has passed.

Fix requirements:
- Pass the full-precision UTC current instant to the core recovery calculation.
- Display rounding/truncation must happen only after expiry has been evaluated.
- Keep dispatch blocked after reset until a fresh quota observation and explicit requeue, unchanged from Step 1.
- Add deterministic tests for both sides of a fractional reset within the same second, including current time 12:00:00.750000 UTC and reset 12:00:00.500000 UTC. The display must say reset reached, not show time remaining. Also test a genuinely future fractional reset.

### 53-03 Low — bind cancellation to the confirmed task
Current risk: cancellation dialog reads the selected task before confirmation, then the action reads the selection again. Bind the action to the same full task ID that was shown when confirmation was requested.
- Capture the selected full ID once before opening the dialog.
- Include enough identifying information (title and ID) in the confirmation.
- On Yes, cancel that captured ID, never a later selection.
- On No, make no change.
- Add a test that changes the selection inside the mocked confirmation callback and proves only the originally confirmed task can be cancelled; verify No remains the default.

## Constraints
- Keep the Step 1 core semantics unchanged. Do not modify `models.py`, `store.py`, `orchestrator.py`, `emulators.py`, or existing Step 1 tests unless an unavoidable defect is demonstrated; if unavoidable, stop and explain before changing them.
- No real agents/CLI, provider APIs, credentials, telemetry, network calls, packages, pip, subprocesses, Stage 0A, v0.3.10 stages, production projects or real business data.
- No Windows/WSL/PATH/registry/security setting changes. No installation or updates.
- Do not access or modify `_AI_TEAM` or any sibling directory.
- Keep implementation and tests under `prototype/`. Root-level numbered report `r54.md` is permitted by the owner's standing instruction to publish all reports.
- No Step 3, no merge to main, no PR, no changes to other branches.

## Verification and report
- Run the full standard-library suite on already-installed Python 3.14 and 3.15 if available, plus focused tests for the three findings. Report exact commands, interpreter versions, counts and failures/skips.
- Verify diff against the exact source HEAD. Confirm Step 1 core files remain unchanged, no packages/network/subprocess/real agents were introduced, and only intended Step 2 files plus `r54.md` changed.
- Commit and push only `prototype/step2-r53-fixes`, without force.
- Publish English `r54.md` in the repository root on that feature branch. Include baseline and implementation/final report SHAs, each finding's fix, tests and results, changed files, branch/working-tree status, and explicit confirmation that Step 3 was not started.
- Do not claim independent review or visible GUI verification unless actually performed.
- Stop after publishing the report. Do not begin further fixes or Step 3.
