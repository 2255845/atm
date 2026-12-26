# PROMPT_CODEX_R37 — Independent review of Claude R36

You are Codex acting solely as the independent, read-only reviewer for the ATM project.

## Objective

Review Claude's R36 documentary changes and determine whether they actually resolve the findings from R35. Do not trust R36's report or changelog at face value. Independently inspect the current files on `main`, trace every material rule through the architecture, implementation plan, and Stage 0A plan, and report concrete evidence.

Repository: `2255845/atm`  
Branch: `main`

Primary inputs:
- `r36.md`
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- `ATM_STAGE_0A_EXECUTION_PLAN.md`
- `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- `ATM_DOCUMENT_REGISTER.md`
- `ATM_DOCUMENT_REGISTER.sha256`
- `README.md`
- approved v0.3.10 architecture and changelog
- `r35.md`, and earlier reports only where needed to establish an unresolved finding or decision history.

If a filename differs, locate the exact current counterpart in the repository; do not silently omit a required document.

## Review requirements

### 1. R36 report accuracy and owner-decision integrity
- Compare every R36 claim, status, and declared correction with the actual current documents.
- Resolve the apparent contradiction concerning T13: R36 report material appears to describe T13 as closed/settled, while the proposal, changelog, and prior owner decisions identify T13 as still open. The owner has accepted T11 and T12 only; no owner decision accepting T13 or T14 is present in the supplied decision history.
- Do not infer owner approval from an agent report, an architectural recommendation, or a proposed control.
- Confirm T13 and T14 remain blocked/open unless there is explicit, traceable owner authorization in the repository record.
- Check T15 and T16 status and ensure neither is treated as accepted by the owner.
- Preserve the distinction between design proposals, owner decisions, implementation, runtime verification, and authorization.

### 2. R35 High findings — verify actual closure, not wording
Re-evaluate each R35 High finding and any related newly introduced defect:
- H1: pair identity, sealed manifest, predecessor chain, evidence binding, control-before/probe/control-after ordering, no forward or circular references, retries, missing evidence, cross-pair substitution, immutable inputs, and a single reproducible verdict.
- H2: completeness and genuine independence of the control matrix; same-instant limitations; correct UNK/AMBIGUOUS handling; no claim that bracketing proves continuous or simultaneous equivalence.
- H3: explicit supported VHDX/ext4 profiles, parser trust boundary, allowlists, metadata consistency, expected per-slot deltas, and fail-closed handling. Confirm snapshots are not represented as proof of behavior between snapshots.
- H4: reboot handover, boot continuity, event source, inventory, authorization, evidence binding, owner confirmation immediately before reboot, and permit invalidation when handover is incomplete.
- H5: race-safe terminal ordering, cancellation, revoke/expiry, SAFE/LOST, PERMIT_CLOSED, SEALED, BOUND, crash/restart and recovery.
- H6: recovery grammar, missing/invalid references, journal tails/epochs/seals, repeated interruption during recovery, late VOID, and prevention of a lost FAIL/STOP becoming eligible.
- R35 observation gap: continuous observation from marker `m` through BOUND and every later export/audit/use; events or observation loss in the gap must prevent a valid BOUND; later VOID/prohibition must invalidate downstream use.
- Audit/export: current verified heads of all relevant stores, SEALED/BOUND and all later invalidations/prohibitions, fresh owner-confirmed boundary, and consumer-side revalidation at point of use.
- Cleanup/reference authority: exact object and reference selection, actor, owner approval, one-use authorization, retry behavior, and preservation of evidence.

For each finding give status (CLOSED / PARTIAL / OPEN / NOT VERIFIED), severity, exact file/section, concise evidence, and remaining consequence. Do not downgrade a High finding merely because text was added.

### 3. Persistence of prohibitions and history-loss behavior
Examine the entire proposed mechanism for preserving FAIL, STOP, VOID, project blocks, and unresolved/unknown outcomes across:
- journal truncation, rollback, corruption, missing or inconsistent stores;
- loss of a prior reference or failure before the first REF;
- restart, recovery, new session, new pair, and attempted reset/cleanup;
- disagreement between local journals and the owner-held prohibition register.

Determine whether the design can technically prove that no prior prohibition has been omitted. Identify any trust dependency on manual owner recordkeeping, a single writable copy, the same compromised host/disk, or an unverified external anchor. If completeness cannot be established, the system must fail closed and remain blocked; a fresh run or owner acknowledgement must not silently erase the earlier cause. Identify exactly what remains impossible or unverified.

### 4. Independent-control design and gate boundaries
- Verify control profiles and case-by-case coverage, including 0.1 control profiles, REF-CTL, paired primary runs, neighbor state/phase, self-control versus external control, reboot evidence, and all required before/after evidence.
- Identify any control that shares the same actor, SID, process lineage, disk, host, or trust root in a way that defeats the claimed independence.
- Treat simultaneous/same-instance properties as UNK/AMBIGUOUS where no genuine independent control exists.
- Confirm 0.2–0.5 are hard-blocked at every entry point (including pair:open, permit issuance, and downstream actions) until all required owner decisions and technical prerequisites are satisfied.
- Confirm any artificial-data-only branch remains closed unless the owner explicitly decides otherwise; do not infer permission from PASS 0.1 or a reported result.
- Confirm T13/T14 are prerequisites only, not evidence that a control exists or permission to run it.

### 5. Cross-document consistency and gate synchronization
Trace every relevant gate, dependency, status, and prerequisite across:
- proposal §19 and referenced sections;
- implementation plan, especially A.2, A.5/A.5.1 and related gate tables;
- Stage 0A plan, especially §§5–7 and the execution sequence;
- changelog and document register.

Check that all documents agree on:
- what is open/closed and why;
- T13/T14/T15/T16 and owner authority;
- whether 0.1 is eligible, what PASS requires, and all prerequisites;
- 0.2–0.5 closed status and exact reopening conditions;
- 0.32/0.33 and other downstream tests;
- artificial-data branch;
- no action before architecture approval, plan approval, and separate direct Stage 0A authorization;
- no implied permission to create environments, install packages, configure host/WSL, run tests, or launch agents.

Report any stale sequence, contradictory status, missing gate, or path that can bypass a block.

### 6. Document integrity and provenance
- Inspect the document register and SHA-256 sidecar. Recompute SHA-256 over exact UTF-8 file bytes for every R36-changed document and report, where the available tooling permits.
- Distinguish Git blob SHA from file-content SHA-256. Do not compare them as if they were the same.
- Verify that register entries, content hashes, and sidecar agree with the actual files.
- Verify README v1.0, approved v0.3.10 architecture/changelog, and earlier reports/prompts were not modified by R36. Use Git history/compare evidence where available, not only a statement in R36.
- Preserve the R32 provenance discrepancy as unresolved. Do not speculate about who authored or published it.
- If any hash cannot be recomputed or any historical comparison cannot be established, state NOT VERIFIED and why. Never claim a verification that was not performed.

## Required output

Create exactly one new file: `r37.md` in the repository root on branch `main`.

The report must include:
1. Review scope, commit/ref reviewed, and exact files inspected.
2. Overall verdict: `APPROVED`, `APPROVED WITH NOTES`, `CHANGES REQUIRED`, or `REJECTED`.
3. Findings table with unique IDs, severity, status, exact file/section, evidence, consequence, and required action.
4. Explicit disposition of every R35 High finding and each R36 claimed correction.
5. Explicit T13/T14/T15/T16 decision-status table distinguishing owner-approved, open, and merely proposed.
6. Cross-document gate matrix for 0.1, 0.2–0.5, 0.32/0.33, and all relevant downstream actions.
7. Hash/integrity results, including exact content SHA-256 values where independently computed and clear distinction from Git blob SHAs.
8. Runtime properties NOT VERIFIED; clearly state that this review is documentary/read-only and does not establish that any control works.
9. Final state statement: v0.3.10 remains the active approved architecture; v0.3.11 remains unapproved unless the owner separately approves it; Stage 0A remains closed and unauthorized.

Use concrete, concise evidence. Cite exact headings/section numbers and quote only short phrases as needed. Separate confirmed defects from design limitations and runtime unknowns.

## Verdict rules
- Any unresolved High blocker, unresolved contradiction affecting owner authority or a safety gate, or path that can bypass a required block means `CHANGES REQUIRED` (or `REJECTED` for a Critical defect).
- Do not use `APPROVED WITH NOTES` while any owner decision or High finding remains unresolved.
- Do not treat documentary correction as runtime verification.
- Do not make owner decisions, close T13/T14/T15/T16 on the owner's behalf, or recommend treating a proposed control as proven.

## Strict safety and scope limits
This is a documentary, read-only review only.
- Do not edit any existing file.
- Do not modify README, approved v0.3.10, previous reports/prompts, code, tests, scripts, plans, registers, sidecars, or unrelated files.
- Do not run project code, tests, builds, scripts, CLI agents, WSL, systemd, bootstrap, K10/NK, or any runtime verification.
- Do not create or modify accounts, distributions, packages, ACLs, permissions, firewall/network rules, host/Windows/WSL settings, or infrastructure.
- Do not read secrets or `.env` files.
- Do not transfer project changes, commit project code, merge, deploy, or perform any operation beyond publishing the single requested review report.
- Publishing `r37.md` is the only permitted write. Do not change any other path.
- Do not imply that this review authorizes implementation, Stage 0A, environment preparation, or any test/run.
- Do not resolve owner decisions or accept risks on the owner's behalf.

In chat, after successfully publishing the report, reply only:
`ГОТОВО — R37`

If publication fails, report only a concise factual error.