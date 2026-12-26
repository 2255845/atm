# PROMPT_CODEX_REVIEW_R58_STEP_2.md

You are the independent reviewer for ATM prototype Step 2. Review the R58 remediation. Do not modify source code, branches, reports, or repository state. Publish only an English review report at `review/step2-r59/r59.md` on a new branch `review/step2-r59`, based on current `main`. Do not merge, open a PR, or start Step 3.

## Exact scope

Repository: `2255845/atm`

- R58 implementation branch: `prototype/step2-r58-fixes`
- Exact implementation commit: `a8d69a77da2f02815977483eac4c7ac9928878de`
- Source baseline: `21e5ece569655faa26c709b05b37637790cbd57d`
- Step 1 accepted baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
- R58 executor report: `https://github.com/2255845/atm/blob/prototype/step2-r58-fixes/r58.md`
- Prior review with findings: `https://github.com/2255845/atm/blob/review/step2-r57/r57.md`

Review the exact implementation commit, not a moving branch head. Confirm its parent and changed-file scope. Independently inspect the source and tests; do not treat R58 claims as proof.

## Required checks

### R57-01 — SQLite event counter and resource bound
- For nonempty history, require exactly one `sqlite_sequence` row for `events`, integer-typed and equal to the last contiguous event ID.
- For empty history, require no event counter row.
- Reject duplicate, NULL, noninteger, missing, contradictory counters.
- Ensure no work or allocation is proportional to an untrusted counter. Check actual row count and IDs safely; probe a very large counter.
- Check every event row is accounted for, with no gaps/orphans.

### R57-02 — duplicate JSON object keys
- Confirm repeated keys are rejected at every nesting depth, including escaped-equivalent keys (for example `a` and `\\u0061`).
- Malformed JSON must produce a controlled validation failure.
- Confirm cursor/connection cleanup and that a failed candidate open leaves active session intact.

### R57-03 — quota observation timestamp
- A quota observation must not be later than its associated dispatch event, after timezone normalization.
- Test before/equal/after for both successful runs and quota-blocked dispatches.
- A future reset time must remain valid when otherwise reliable.

### R57-04 — manual pause compatibility vs dispatch evidence
- Public `Store.pause` allows arbitrary JSON-object notes. Verify OWNER pause with `{"quota":"owner note"}` reopens unchanged.
- Verify ordinary manual notes, including partial marker names, retain the documented behavior.
- When a pause is dispatch-shaped, require complete and consistent dispatch evidence (agent, emulated=true, valid quota structure, matching role/reason/outcome, valid queued predecessor).
- Verify malformed/partial blocked-dispatch records are rejected.
- Assess the documented schema ambiguity: a marker-free manual pause with a quota-related reason cannot be distinguished from a damaged dispatch record without changing Step 1/schema. Do not demand impossible provenance; verify the limitation is accurately documented and behavior is consistent.

### R57-05 — immediate candidate file release
- Verify cursors are explicitly closed / rows fetched before JSON decoding can throw.
- On Windows, while the validation exception is still referenced/handled, immediately rename or replace a rejected candidate file. Confirm no lingering connection/cursor/file lock.
- State tested OS and limitations.

### Regression and safety
- Re-run the full test suite and focused validation tests on Python 3.14 and 3.15 if available. Report exact versions, counts, failures/errors/skips.
- Independently probe all R57 regressions, candidate bytes unchanged, active Store/path/tasks/orchestrator/quota unchanged after rejection, and continued task creation/dispatch.
- Confirm R54 countdown precision and cancel-target capture remain intact.
- Confirm Step 1 core, schema, state machine, quota policy, emulators and Step 1 tests are unchanged from `595cb37`.
- Confirm no real agents, provider APIs, credentials, subprocesses, network integration, package installs, Stage 0A, production projects, or sibling directories were introduced.
- Check for new defects and report only reproducible, actionable findings with severity and evidence.

## Verdict
Choose exactly one: `ACCEPT`, `ACCEPT WITH CONDITIONS`, or `REJECT PENDING FIXES`. Distinguish independently reproduced facts from unverified claims. If a check cannot be performed, say so explicitly; do not infer success.

Commit only the review report on `review/step2-r59`. Include reviewed implementation SHA, baseline SHA, exact commands/interpreters, test results, probes, limitations, and report commit SHA if available. Stop after publishing the report.