# PROMPT_CLAUDE_FIX_R55_STEP_2.md

Implement only the minimum safe correction for Codex finding R55-01 in ATM prototype Step 2. Do not start Step 3.

## Exact source

Repository: `2255845/atm`
Source branch: `prototype/step2-r53-fixes`
Exact source HEAD: `61d4543b7cac6537b61f02f77f74c719c42095f9`
R54 report-only commit: `b949c9bf22b4fbd065ddf49baef0fd0b2fc36823`
Step 1 accepted source baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
R55 independent review: `https://github.com/2255845/atm/blob/review/step2-r55/r55.md`

Create a NEW branch `prototype/step2-r55-fixes` from the exact source HEAD above. If it already exists, STOP; do not reuse, reset, overwrite or force-push it.

Work only in `D:\gh\projects\ATM`. Inspect current branch, HEAD, status, remotes and local commits first. Preserve unrelated work. If the working tree is dirty, source commit unavailable, or branch setup is unsafe, stop and report without modifying anything.

## Required correction — R55-01 (Medium)

The current validator in `prototype/atm_proto/controller.py` validates schema and checks only that each task's last event destination equals its current status. This accepts internally contradictory histories and orphan events, then replaces the active database session and loses its in-memory quota observations.

Before switching away from the currently open database, validate the candidate's COMPLETE event journal against the supported state machine and task records. Validation must be read-only and must reject inconsistent candidates. Do not repair, migrate, initialize, rewrite, truncate, or delete candidate files.

At minimum verify:

1. Every task has a valid initial creation event representing the supported transition from no prior task to queued. Event IDs/order and timestamps must be valid and ordered.
2. Every subsequent event forms a continuous chain: its `from_status` equals the previous event's `to_status`; each transition is permitted by the existing `TRANSITIONS` state machine. Reject missing middle events and impossible predecessor states.
3. The final event and task row agree on status and all persisted terminal/transition evidence that the supported workflow requires (including relevant result, error, pause reason and run identity, where applicable). Do not invent semantics; derive expected invariants from existing Store, models, Orchestrator and emulator code.
4. Reject malformed event detail JSON, non-object detail values, invalid field types, invalid/missing timestamps, unknown statuses/roles, and orphan events whose task does not exist.
5. Validation must cover all event rows, not just events reached by iterating existing tasks. Ensure deterministic ordering and detect duplicate/ambiguous event sequences.
6. On any validation failure: close only the candidate connection; preserve the currently active Store, database path, task list and in-memory quota observations; leave candidate bytes unchanged. The current session must remain usable.
7. Keep the existing valid-database and R54 protections: schema and append-only trigger validation, read transaction cleanup, details widget read-only on errors, and clear error feedback.

Do not change the Step 1 state machine, core schema, quota policy, dispatch semantics, or emulator behavior. Prefer a focused validator and focused tests. If the existing event schema does not persist enough information to prove a proposed invariant, do not silently infer it; document the precise limitation and implement all checks that are actually supported by stored data.

## Mandatory regression tests

Add deterministic tests that reproduce R55's counterexamples using the exact expected schema and restored original journal triggers, not merely malformed schema:

- Missing middle event: a completed task with queued -> completed but no running predecessor must be refused.
- Contradictory predecessor: final completed event claiming a cancelled (or otherwise impossible) predecessor must be refused.
- Terminal mismatch: task result/error/pause/run evidence inconsistent with the final journal must be refused where the schema stores that evidence.
- Orphan event for a nonexistent task must be refused.
- Event details containing a JSON list/scalar instead of an object must be refused.
- Invalid/missing timestamp must be refused.
- For every failed-open case, assert candidate bytes unchanged and active path, task, quota observation and ability to continue using the active session are preserved.
- Retain and run existing R54 regression tests for fractional reset and captured cancellation target, as well as damaged-schema and GUI error-state tests.

Do not weaken or delete existing tests to obtain a pass. Add tests that would fail on the R54 implementation and pass only after the validator correction.

## Boundaries

- Python standard library only. No package installation, pip, external dependencies or network calls.
- No real agents/CLI, provider APIs, credentials, telemetry, subprocesses or automatic fallback.
- No Stage 0A, production projects/data, `_AI_TEAM`, sibling directories, Windows/WSL/PATH/registry/security settings.
- Do not modify Step 1 core files or schema. If you believe a core/schema change is unavoidable, STOP before making it and report why.
- Implementation and tests only under `prototype/`; root report `r56.md` is permitted.
- No merge, PR, changes to main, or Step 3.

## Verification and report

Run the complete standard-library test suite on already-installed Python 3.14 and 3.15, if available. Also run focused new R55 regression tests. Report exact interpreter versions, commands, test counts and results. Do not claim a test ran unless it actually ran. Check the final diff against the exact source HEAD and confirm Step 1 core/schema and all protected boundaries are unchanged.

Commit and push only `prototype/step2-r55-fixes`, without force-push. Publish an English `r56.md` at repository root containing:
- exact base and implementation commit SHAs;
- files changed;
- how the complete event-chain validation works and which persisted invariants it checks;
- each R55 regression and result;
- full and focused test commands/results for each interpreter;
- confirmation that failed candidate validation preserves active session/quota and candidate bytes;
- confirmation that no Step 1 core/schema, real-agent integration, or Step 3 work was changed/started.

Stop after publishing the report. Do not launch Codex or perform any further work.