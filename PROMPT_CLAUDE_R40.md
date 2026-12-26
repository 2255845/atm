# PROMPT_CLAUDE_R40.md

## Task

Perform one narrowly bounded documentary correction for R39 finding **39-01** in repository `2255845/atm`, branch `main`.

R39 report: https://github.com/2255845/atm/blob/main/r39.md

This is the final correction to the R39 circular-reference defect. Do not broaden the task into another architecture revision.

## Required correction

R39 identifies an impossible self-reference in proposal §19.3.1: VERDICT is the last pair slot, but the current wording requires VERDICT to contain CLOSED and CONFIRMED hashes for every slot, including its own future CLOSED/CONFIRMED records. The record cannot reference records that do not yet exist under the backward-only chain rule.

Implement the exact semantic rule recommended by R39:

> VERDICT contains hashes of CLOSED and CONFIRMED for every preceding inventory slot, including snapshot comparison, strictly in inventory order. Its own verdict slot is excluded from that predecessor list. The verdict slot's own CLOSED operation references VERDICT. To use the result, the verdict's own SEALED, BOUND and CONFIRMED operations, the closing registry row, and a fresh eligibility check under §19.6 are mandatory.

Preserve all existing safety properties:
- backward-only references; no forward or circular references;
- immutable records and exact pair binding;
- every predecessor must be present, correctly ordered, confirmed, and not invalidated;
- no self-reference;
- no use of a verdict before its own confirmation and all required closing evidence;
- any independently proven violation remains binding and cannot be downgraded by unrelated invalid/missing evidence;
- missing, foreign, reordered, invalidated or ambiguous predecessor evidence blocks success.

Update the existing **Г-61 acceptance criterion** so it tests exactly the same rule and does not reintroduce a self-reference or leave the auditor to infer which records are included. Locate the authoritative Г-61 entry in the repository; do not guess its location or create a duplicate criterion. If the criterion cannot be located unambiguously, stop and report the blocker without editing.

## Strict scope

You may modify only:
1. The exact paragraph/table row in `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md` §19.3.1 that defines VERDICT predecessor hashes.
2. The authoritative existing Г-61 criterion, wherever it is defined, and only the minimum text needed to align it with the rule above.
3. The v0.3.11 changelog, document register and SHA-256 sidecar, solely to record these exact changes and their hashes.
4. One new report: `r40.md`.

Do not change implementation plans, Stage 0A plan, README, approved v0.3.10 documents, prior reports/prompts, source code, scripts, tests, or any unrelated document. If cross-document synchronization appears necessary outside this explicit scope, report it as a blocker; do not silently expand scope.

## Execution and safety restrictions

- Documentary/static work only.
- Do not run code, tests, builds, agents, WSL commands, bootstrap, K10/NK, or any runtime operation.
- Do not install/update/remove packages, create accounts/distributions, change ACLs, firewall, networking, host settings, or access secrets.
- Do not access real projects or production data.
- Do not transfer project files, commit project code, merge, deploy, or authorize Stage 0A.
- Do not change owner decisions or infer approval for T13–T16. T11/T12 remain accepted only as design decisions.
- v0.3.10 remains the active approved architecture; v0.3.11 remains unapproved; Stage 0A remains closed and unauthorized.

## Verification

Before publishing:
1. Inspect the exact current text of §19.3.1 and the authoritative Г-61 criterion.
2. Confirm the revised rule is logically consistent with the existing backward-only evidence chain and the verdict's own CLOSED/SEALED/BOUND/CONFIRMED lifecycle.
3. Search the relevant proposal for any remaining wording that requires VERDICT to include its own CLOSED or CONFIRMED hash. Do not perform broad unrelated cleanup.
4. Verify only the permitted files changed.
5. Recompute SHA-256 over exact UTF-8 bytes, including final newline, for every changed document and report. Distinguish content SHA-256 from Git blob SHA.
6. Update the register and sidecar consistently.
7. Verify README and all v0.3.10 files are unchanged.
8. Do not claim runtime verification; all runtime properties remain NOT VERIFIED.

If the exact Г-61 criterion is in a file outside the permitted scope, or the correction cannot be made without changing an excluded artifact, stop without partial publication and report the reason.

## Deliverable

Publish exactly one new report, `r40.md`, plus only the permitted document changes listed above, to `main` after verification.

The report must include:
- exact files/sections changed and why;
- before/after semantic rule;
- explicit explanation of why there is no self-reference;
- Г-61 location and revised acceptance wording;
- consistency checks and any remaining ambiguity;
- exact SHA-256 values and Git commit/blob identifiers;
- confirmation that no code/tests/runtime/environment/Stage0A action occurred;
- unchanged status: v0.3.10 active and approved, v0.3.11 unapproved, Stage 0A closed/unauthorized.

Do not claim R39 is approved overall merely because this single finding is corrected. R39's other findings and feasibility blockers remain open.

In chat, reply only:

`ГОТОВО — R40`

If the exact Г-61 criterion cannot be identified, verification fails, or publication fails, do not claim completion; report the concise blocker.
