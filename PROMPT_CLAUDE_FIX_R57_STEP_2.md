# PROMPT_CLAUDE_FIX_R57_STEP_2.md

Fix the independently confirmed R57 findings in ATM prototype Step 2. Keep the change narrowly scoped. Do not start Step 3.

## Exact source

Repository: `2255845/atm`

- Implementation branch: `prototype/step2-r55-fixes`
- Exact source HEAD: `21e5ece569655faa26c709b05b37637790cbd57d`
- Source baseline for this implementation: `61d4543b7cac6537b61f02f77f74c719c42095f9`
- Step 1 accepted baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
- Independent Codex review: `review/step2-r57/r57.md`
- R57 verdict: REJECT PENDING FIXES.

Before editing, inspect the local workspace, branch, status and exact HEAD. Do not overwrite dirty work. Create a new branch `prototype/step2-r58-fixes` from the exact source HEAD above. If that branch already exists, stop and report; do not reuse or reset it.

## Required fixes

### R57-01 — sqlite_sequence integrity and bounded validation (Medium)

In `prototype/atm_proto/validation.py`:
- Do not use `MAX(seq)` plus a fallback to zero as proof of a valid AUTOINCREMENT counter.
- For a nonempty event journal, require exactly one `sqlite_sequence` row for `events`, with SQLite integer type and value equal to the last contiguous event ID.
- For an empty event journal, require the pristine absence of an `events` sequence row. Reject duplicate rows, NULL, non-integer and contradictory values.
- Validate event IDs incrementally / against row count without allocating `list(range(1, seq + 1))`. Reject inflated counters before any operation whose memory/time is proportional to the counter.
- Ensure all event rows are included. Do not silently filter malformed rows and then treat the remainder as the complete journal.
- Add adversarial tests for duplicate sequence rows, NULL sequence on empty and nonempty journals, non-integer sequence, inflated sequence and ordinary empty/nonempty valid databases.

### R57-02 — duplicate JSON object keys (Medium)

- Decode raw event details with a strict JSON decoder that rejects duplicate object keys at every nesting depth, including nested quota objects.
- Do not rely on ordinary `json.loads` last-key-wins behavior.
- Ensure malformed JSON and duplicate-key failures become a controlled validation error, close cursors and preserve the active session.
- Add tests for repeated top-level creation role keys and repeated nested quota availability keys, including contradictory values. Include a normal nested quota object that remains accepted.

### R57-03 — quota observation cannot postdate its dispatch event (Medium)

- In the validation of a running event and quota-blocked pause, compare normalized UTC `quota.observed_at` with that dispatch event's `at`.
- Reject an observation later than the event. Do not reject a future `reset_at` merely because it is later than the event; reset time is a different field and may legitimately be future.
- Keep timezone handling strict and canonical.
- Add tests for observation exactly at event time, before event time, and after event time. Ensure future reset time remains valid.
- Document the clock assumption briefly.

### R57-04 — pause metadata compatibility and dispatch evidence (Medium)

Current `Store.pause` is a public supported operation. It reserves only the `reason` key and permits arbitrary JSON-object notes. Do not break legitimate manual pauses or change Step 1 Store/Orchestrator semantics.

- A normal manual pause with `PauseReason.OWNER` and a note such as `{"quota":"owner note"}` must validate and reopen successfully.
- Validate manual pause metadata as a JSON object and preserve its contents; do not interpret an arbitrary manual note as a quota object merely because it uses the key `quota`.
- When a pause contains dispatch-evidence markers (for example `agent`, `emulated` or `quota`), require a complete, correctly typed and internally consistent dispatch evidence object. Reject partial/contradictory dispatch-shaped records, including missing quota with agent/emulated fields and `emulated: false`.
- For quota-blocked dispatch records, require the correct reason, matching role, emulator marker, valid quota structure and availability-to-reason mapping; require the prior state to be queued.
- There is an inherent ambiguity in the current schema: a caller can manually invoke `Store.pause` with any reason and arbitrary notes, so the existing persisted fields cannot prove whether a note-free or marker-free pause with a quota-related reason originated from Orchestrator. Do not invent provenance. Preserve valid manual behavior and explicitly document any exact ambiguity that cannot be resolved without a schema/semantics change. Do not change schema or Step 1 semantics in this task.
- Add positive and negative regression tests for these cases.

### R57-05 — release candidate file handles on decode errors (Low)

- Inspect cursor/statement lifetime in `Store.events`, `Store.tasks` and the validator's direct SQL reads.
- Explicitly close cursors in `finally` blocks or fully fetch rows before parsing JSON / raising.
- Ensure a malformed-JSON candidate can be renamed or replaced on Windows immediately while the caught exception is still referenced, not only after leaving the exception handler.
- Verify candidate DB connection is closed and transaction rolled back on every failure; active Store/path/tasks/orchestrator/quota remain unchanged and usable.
- Add a deterministic regression test that checks immediate file release in the failure handler where supported. Do not make platform-specific assertions that cannot run on other platforms; report platform coverage.

### Additional R57 resource-risk finding (Medium)

- Avoid constructing a list proportional to an untrusted sequence counter.
- Bound work by actual database row count and stream/check ordered IDs. A small database with an enormous sequence value must be rejected quickly without large allocation.
- Add a deterministic inflated-counter test. Do not attempt an actual memory-exhaustion test.

## Preserve all accepted behavior and boundaries

- Preserve R54 fixes: full-precision UTC countdown, correct expiry boundary, captured cancellation ID, confirmation identity and default No.
- Preserve R55/R56 checks and all existing supported histories, including empty, queued, running, completed, failed, cancelled, manually paused, quota-blocked, interrupted, requeued and recovered databases.
- Preserve active-session safety: rejected candidate must not replace active Store/path/tasks/orchestrator/quota; active session must still create and dispatch a task.
- Candidate bytes must remain unchanged.
- Do not change Step 1 core, schema, state machine, quota policy, dispatch semantics, emulator behavior or existing Step 1 tests. No schema migration or repair.
- No new packages, network, subprocesses, real agents, provider APIs, credentials, Stage 0A, production projects, `_AI_TEAM`, sibling directories or OS/system changes.
- Standard library only.

## Tests and verification

- Add focused regression tests for every R57 finding, including the valid manual-pause case and exact ambiguity documentation.
- Run the full suite and focused validation tests on installed Python 3.14 and 3.15. Record exact versions, commands, counts, failures/errors/skips. Do not claim unavailable interpreters.
- Check candidate bytes and active session preservation for all invalid-open fixtures.
- Check no changes to Step 1 core/schema/semantics and diff against the exact source HEAD.
- Do not claim independent review; Codex will review separately.

## Commit and report

- Commit implementation to `prototype/step2-r58-fixes` only. No force push.
- Publish concise English `r58.md` on that branch. Include exact implementation SHA, source baseline, changed files, commands/results, platform-specific file-release result and any limitation that cannot be resolved without schema changes.
- No merge, PR, main-branch changes, Step 3, or additional work beyond this task.
- Stop after publishing the report and report the exact branch, implementation commit and report commit.