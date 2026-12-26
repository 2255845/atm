# PROMPT_CODEX_REVIEW_R56_STEP_2.md

You are the independent reviewer for ATM prototype Step 2. Review the R56 implementation only. Do not modify source code, tests, branches, or the implementation branch.

## Exact target

Repository: `2255845/atm`

- Implementation branch: `prototype/step2-r55-fixes`
- Exact implementation commit to review: `21e5ece569655faa26c709b05b37637790cbd57d`
- Exact source baseline: `61d4543b7cac6537b61f02f77f74c719c42095f9`
- R56 executor report: `r56.md` on `prototype/step2-r55-fixes`
- Prior review finding: R55-01, full event-journal validation was incomplete.
- Step 1 accepted baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`

Review the exact implementation SHA, not a moving branch head. Confirm its parent and compare it with the stated baseline before reviewing. The branch contains the implementation commit followed by the R56 report-only commit; do not mistake the report commit for the implementation SHA.

## Review objective

Determine independently whether R56 actually fixes R55-01 and whether it preserves all accepted Step 2 behavior and boundaries. Do not accept the executor's report or test counts as proof.

### 1. Full event-journal validation — primary focus

Inspect `prototype/atm_proto/validation.py`, its integration in `controller.py`, the Store/schema/models/orchestrator contracts, and all validation tests.

Verify at minimum:

- Candidate validation is read-only and occurs before the active Store/session is closed.
- The candidate schema and all protective triggers are validated; SQLite integrity is checked.
- Every event is accounted for, including malformed rows, orphan events, missing rows, duplicate/ambiguous sequence numbers, and gaps. Verify the use of `sqlite_sequence` and the query that selects event IDs; do not assume SQL NULL/type edge cases behave as intended.
- Every task has exactly one valid initial creation event (no predecessor, queued status, correct role payload).
- Every subsequent event forms a continuous chain: `from_status` equals the previous event's `to_status`, and the transition is permitted by the actual `TRANSITIONS`.
- Event ordering is deterministic and consistent with the Store's append order.
- Timestamps are valid canonical UTC values, ordered within each task, and match the task's creation/update timestamps.
- JSON details are objects with the exact permitted structure for each event kind. Check malformed JSON, non-object JSON, unexpected/missing keys, invalid types, enum values, and nested quota fields.
- Dispatch evidence matches the assigned role, emulator marker, quota observation, and actual Orchestrator outcome. A running event must correspond to an available observation; a quota-blocked pause must correspond to the correct block reason and originate from queued.
- Completion/failure evidence matches the preceding running event/run ID and the task's persisted result/error. Result/error types and values must satisfy the actual Store/EmulatorResult rules.
- Task fields, pause reason, final status, result/error and timestamps agree with the final journal state.
- All existing legitimate histories written by the current Store/Orchestrator remain accepted, including queued, running, completed, failed, cancelled, manually paused, quota-blocked, interrupted, requeued and recovered histories, plus empty databases.
- Determine whether any event/task corruption can still pass validation. Add your own disposable adversarial probes where useful; do not alter the target branch.

### 2. Failed-open safety

For every rejected candidate, verify that:
- the candidate file is not modified;
- the active database path, Store, task list and in-memory quota observations remain intact;
- the active session remains usable for a subsequent task creation and dispatch;
- candidate connections and read transactions are closed/rolled back.

Also inspect GUI error handling and ensure the details widget remains in the correct disabled/read-only state after failures.

### 3. Preserve prior R54/R55 fixes and scope

Recheck:
- full-precision UTC reset countdown and fractional boundary behavior;
- cancellation captures the confirmed task ID, displays identity, and defaults to No;
- schema/trigger validation and transaction cleanup;
- unknown/suspected/exhausted quota blocks dispatch; no automatic fallback or requeue;
- quota becomes unknown after restart/database switch;
- no real agents, provider APIs, credentials, subprocess/network execution, package installs, or production data.

Confirm that Step 1 core, schema, state machine, quota semantics, emulators and accepted Step 1 tests were not changed. Confirm the diff from the exact R56 baseline is limited to the intended Step 2 validation implementation/tests/documentation.

### 4. Independent execution

Run the complete test suite and focused validation tests on installed Python 3.14 and 3.15 if available. Record exact interpreter versions, commands, counts, failures/errors/skips. Do not claim a version was tested if unavailable. Independently inspect or reproduce the claimed visible-window smoke test where feasible; distinguish a GUI initialization/automated smoke check from manual visual inspection.

Use temporary disposable databases only. Do not install packages or change OS/system settings. Do not access `_AI_TEAM`, sibling directories, Stage 0A, production projects or user data.

## Verdict

Choose one:
- **ACCEPT**
- **ACCEPT WITH CONDITIONS**
- **REJECT PENDING FIXES**

Every finding must include severity, exact file/line, reproducible scenario or concrete reasoning, impact, and required fix. Separate confirmed defects from limitations and optional improvements. If R55-01 is not fully fixed, state precisely what still passes incorrectly. Do not invent findings.

## Output and boundaries

- Publish a concise English report as `r57.md` on a new review branch `review/step2-r57`, based on current `main`.
- Do not modify the implementation branch or any source/test files.
- Do not merge, open a PR, start Step 3, or modify other branches.
- Include exact implementation SHA, baseline SHA, report commit SHA, changed-file list, commands/results, and any independently reproduced findings.
- Stop after publishing the report.