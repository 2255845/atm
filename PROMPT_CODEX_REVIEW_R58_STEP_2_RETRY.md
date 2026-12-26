# PROMPT_CODEX_REVIEW_R58_STEP_2_RETRY.md

The previous review publication target `review/step2-r59` contains a stale R57 report and is not a valid R58 review. Do not edit or overwrite that branch. Perform the independent review now and publish to a NEW branch named `review/step2-r59-retry`, created from current `main`.

Repository: `2255845/atm`

Exact target:
- Implementation branch: `prototype/step2-r58-fixes`
- Implementation commit: `a8d69a77da2f02815977483eac4c7ac9928878de`
- Exact source baseline: `21e5ece569655faa26c709b05b37637790cbd57d`
- Step 1 accepted baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
- Executor report: `https://github.com/2255845/atm/blob/prototype/step2-r58-fixes/r58.md`
- R57 findings: `https://github.com/2255845/atm/blob/review/step2-r57/r57.md`

First verify that `review/step2-r59-retry` does not exist. If it exists, stop and report; do not overwrite or reuse it. Review the exact implementation SHA detached/read-only. Do not modify source, tests, or any existing branch.

Required checks:
1. R57-01: sqlite_sequence exactly one integer events counter equal to last contiguous event ID for nonempty history; pristine absence for empty history; reject duplicate/NULL/noninteger/missing/contradictory counters; no allocations or loops proportional to untrusted counter; check all events and orphans.
2. R57-02: duplicate JSON keys rejected at every depth, including escaped-equivalent names; malformed JSON controlled failure; active session preserved.
3. R57-03: normalized quota observed_at <= associated dispatch event time for successful and blocked dispatch; before/equal/after tests; future reset_at remains allowed.
4. R57-04: public Store.pause arbitrary JSON-object notes remain compatible; OWNER pause with {"quota":"owner note"} reopens unchanged; ordinary partial marker notes behave consistently. Dispatch-shaped pauses require complete consistent evidence. Damaged partial dispatch records rejected. Assess and verify documented schema ambiguity for marker-free quota-reason pauses without demanding impossible provenance or changing Step 1.
5. R57-05: cursor closed/rows fetched before JSON decoding can throw; on Windows rename/replace rejected candidate immediately while exception is still referenced.
6. Re-run full and focused tests on Python 3.14 and 3.15 if available; independently probe candidate bytes, active Store/path/tasks/orchestrator/quota unchanged after rejection and continued task creation/dispatch.
7. Confirm R54 countdown precision and cancel-target capture preserved; Step 1 core/schema/state machine/quota/emulators/tests unchanged from 595cb37.
8. Check for scope violations, new defects, packages/network/subprocess/credentials/real agents/Stage 0A/production data.

Report exact commands, interpreter versions, counts, failures/errors/skips, probes, limitations and reproducible findings. Choose exactly one verdict: ACCEPT, ACCEPT WITH CONDITIONS, REJECT PENDING FIXES. Clearly separate independent observations from executor claims. If a check cannot be done, state that explicitly.

Publish only the English report at `review/step2-r59-retry/r59-retry.md` on the new branch. Verify after publishing that the branch points to a new report commit whose parent is current main and that the file content is this R58 review, not a stale R57 report. Include reviewed implementation SHA and report commit SHA. No merge, PR, source changes, or Step 3. Stop after publication.