# PROMPT_CLAUDE_R40_CORRECTION.md

## Task

Complete the narrowly bounded documentary correction for Codex R39 finding **39-01** in repository `2255845/atm`, branch `main`.

This prompt supersedes `PROMPT_CLAUDE_R40.md` only where the original prompt's scope conflicts with the explicit requirement below. The original R40 attempt stopped before making changes; do not assume any R40 edits exist.

Sources:
- R39: https://github.com/2255845/atm/blob/main/r39.md
- Original R40 prompt: https://github.com/2255845/atm/blob/main/PROMPT_CLAUDE_R40.md

## Why this correction is necessary

R39 explicitly requires the same VERDICT predecessor-hash rule in both:
1. `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md` §19.3.1; and
2. the existing Г-61 acceptance criterion.

The only Г-61 criterion is in `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`. The original R40 prompt prohibited changing that plan while also requiring Г-61 to be updated, then instructed you to stop if the criterion was outside scope. That made the task impossible.

**This revised prompt explicitly authorizes one minimal edit to the existing Г-61 row in the implementation plan.** This is the only expansion of the original file scope.

## Required semantic correction

In proposal §19.3.1, replace the current wording that requires VERDICT to contain CLOSED and CONFIRMED hashes for “all” places with this exact rule:

> VERDICT contains hashes of CLOSED and CONFIRMED for every preceding inventory slot, including snapshot comparison, strictly in inventory order. Its own verdict slot is excluded from that predecessor list. The verdict slot's own CLOSED operation references VERDICT. To use the result, the verdict's own SEALED, BOUND and CONFIRMED operations, the closing registry row, and a fresh eligibility check under §19.6 are mandatory.

Preserve all existing safety properties:
- backward-only references; no forward or circular references;
- immutable records and exact pair binding;
- every predecessor must be present, correctly ordered, confirmed, and not invalidated;
- no self-reference;
- no use of a verdict before its own confirmation and all required closing evidence;
- any independently proven violation remains binding and cannot be downgraded by unrelated invalid or missing evidence;
- missing, foreign, reordered, invalidated or ambiguous predecessor evidence blocks success.

## Г-61 acceptance criterion

In `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`, locate the existing Г-61 row (currently the only occurrence).

Make the smallest possible edit to its **expected-result** cell so it explicitly tests the same rule as the revised proposal:
- VERDICT includes CLOSED and CONFIRMED hashes for every preceding inventory slot, including snapshot comparison, in inventory order;
- VERDICT's own slot is excluded from that predecessor list;
- VERDICT must not reference its own future CLOSED or CONFIRMED record;
- its own CLOSED operation references VERDICT;
- use of the result is blocked until its own SEALED, BOUND and CONFIRMED operations, the closing registry row, and a fresh §19.6 eligibility check are present;
- missing, foreign, reordered, invalidated or ambiguous predecessor evidence blocks success.

Preserve every existing Г-61 test case and expected outcome. Do not rewrite, shorten, remove, reorder or otherwise alter the existing test coverage. Do not create a duplicate Г-61 criterion.

## Strict permitted file scope

You may modify only:

1. `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md` — only the exact VERDICT predecessor-hash wording in §19.3.1.
2. `ATM_V0.3.11_IMPLEMENTATION_PLAN.md` — only the existing Г-61 expected-result cell, as described above.
3. `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md` — add a concise R40 entry recording this correction; update the current documentary iteration reference from R38 to R40 where appropriate.
4. `ATM_DOCUMENT_REGISTER.md` — update the SHA-256 values and descriptions for the changed proposal, implementation plan and changelog; add the new `r40.md` report entry in the existing reports section. Preserve all unrelated entries and statuses.
5. `ATM_DOCUMENT_REGISTER.sha256` — update the SHA-256 of the exact final UTF-8 bytes of `ATM_DOCUMENT_REGISTER.md`.
6. One new report: `r40.md`.

Do not modify any other file. In particular, do not modify README, the approved v0.3.10 documents, Stage 0A execution plan, prior reports or prompts, source code, scripts, tests, or any other implementation-plan content.

Do not change the implementation plan's revision number, date, author, status, approval state, or any content outside the Г-61 expected-result cell. Its status remains: project plan, not approved, not started.

## Execution and safety restrictions

- Documentary/static work only.
- Do not run code, tests, builds, agents, WSL commands, bootstrap, K10/NK, or any runtime operation.
- Do not install/update/remove packages, create accounts/distributions, change ACLs, firewall, networking, host settings, or access secrets.
- Do not access real projects or production data.
- Do not transfer project files, commit project code, merge, deploy, or authorize Stage 0A.
- Do not change owner decisions or infer approval for T13–T16. T11/T12 remain accepted only as design decisions.
- v0.3.10 remains the active approved architecture; v0.3.11 remains unapproved; Stage 0A remains closed and unauthorized.

## Verification before publication

1. Re-read the exact current text of proposal §19.3.1 and the Г-61 row from `main`; do not rely solely on this prompt.
2. Confirm that the proposal and Г-61 express the same predecessor boundary and lifecycle requirements.
3. Search the proposal for remaining wording that requires VERDICT to include its own CLOSED or CONFIRMED hash. Do not perform unrelated cleanup.
4. Confirm all existing Г-61 test cases and expected outcomes remain intact apart from the minimal added clarification.
5. Verify that only the six permitted files listed above changed.
6. Recompute SHA-256 over exact UTF-8 bytes, including final newline, for the proposal, implementation plan, changelog and report.
7. Update the corresponding register entries and the register sidecar consistently. The sidecar contains the SHA-256 of the exact final register bytes.
8. Distinguish content SHA-256 from Git blob SHA in the report.
9. Verify README and all v0.3.10 files are unchanged.
10. Do not claim runtime verification; all runtime properties remain NOT VERIFIED.

If the correction cannot be completed within this exact scope, stop without partial publication and report the blocker.

## Deliverable

Publish the permitted documentary changes and `r40.md` to `main` only after all checks pass.

The English-language `r40.md` must include:
- the original R40 scope contradiction and how this revised instruction resolves it;
- exact files and sections changed;
- before/after semantic rule;
- explicit explanation of why VERDICT has no self-reference;
- Г-61 location and exact revised acceptance wording;
- consistency and scope checks;
- exact content SHA-256 values and Git commit/blob identifiers;
- confirmation that no code, tests, runtime, environment or Stage 0A action occurred;
- unchanged statuses: v0.3.10 active and approved, v0.3.11 unapproved, implementation plan not approved/not started, Stage 0A closed/unauthorized.

Do not claim that R39 is approved overall. This task addresses only finding 39-01; R39 findings 39-02 through 39-05 remain open unless separately resolved and reviewed.

In chat, reply only:

`ГОТОВО — R40`

If any required check or publication fails, do not claim completion; report the concise blocker.
