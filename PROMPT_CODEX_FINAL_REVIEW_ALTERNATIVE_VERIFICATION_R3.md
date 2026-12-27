# Codex R3 — Final Independent Review of Corrected Alternative Verification Report

## Purpose

This is R3, the third and final Codex review in the current review cycle. Independently review the final Claude T3 correction of the alternative verification architecture report. This is a review-only task. Do not edit or fix the target report.

## Exact inputs

- Target branch: `revision/v0310-independent-observer-alternatives-r2-fixes`
- Target report: `V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`
- Claude T3 prompt: `PROMPT_CLAUDE_FINAL_CORRECTIONS_AFTER_CODEX_R2.md`
- Claude T3 base report commit: `d9b38acd97a8a8e80f68186e14cd105042145e41`
- Codex R2 review: `review/v0310-independent-observer-alternatives-r2/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_R2_REVIEW.md`
- Codex R1 review: `review/v0310-independent-observer-alternatives-r1/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_REVIEW.md`
- Approved architecture and frozen Stage 0A plan are on main at `90727fdbfe733ed104773ba6713a6b16731696b6`.
- Owner threat-model decision ВР-1 = Б is binding.

Read the full target report, T3 prompt, R2 and R1 reviews, and relevant authoritative project documents before concluding.

## Project constraints — binding

1. Approved architecture remains v0.3.10. AM1–AM5 and ВАР-1–ВАР-4 are unapproved proposals.
2. Stage 0A remains CLOSED/FROZEN and BLOCKED.
3. ВР-1 = Б: an independent repeat must detect intentional interference by a process under the same Windows account, including root in the checked Linux distribution.
4. This is documentary review only. Do not access the owner's computer, Windows, WSL, accounts, credentials, networks, provider accounts, or production data.
5. Do not run shell commands, Git CLI, terminal commands, scripts, browser JavaScript, probes, tests, builds, installers, environment checks, or helper agents. This includes harmless commands and attempts to execute blocked scripts. Do not delegate prohibited activity.
6. Do not install software, create accounts, change settings, provision infrastructure, or launch real Claude/Codex agents through ATM.
7. Do not modify source code, v0.3.10, Stage 0A plan, README, owner decisions, architecture/status/register documents, or any previous report.
8. Do not create a PR, merge, or deploy.
9. Use browser reading and GitHub's supported web interface/API only. If the supported GitHub interface cannot publish the single review report, stop and report the blocker. No shell/CLI/scripts as fallback.
10. Automatic publication permission applies only to the single new Codex R3 review report on this review branch.

## Required review

### A. Scope and provenance
- Verify branch comparison against the exact T3 base. Expected changes in the Claude branch: the T3 prompt and one modified target report only. Confirm no source, architecture, plan, README, owner-policy, status/register, or other report changes.
- Inspect commit and file metadata where supported. Separate independently verified facts from author-reported claims.
- Verify that T3 did not violate its no-command/no-script/no-browser-JavaScript restrictions based only on evidence actually available. Do not infer compliance from a report assertion alone.
- Preserve the historical compliance record: revision 1 Git CLI/shell violation is confirmed; revision 2 browser-JavaScript attempt is separately disclosed as author-reported and not independently verified; revision 2 web-editor publication remains author-reported. Do not erase or overstate these facts.

### B. Codex R2 findings — each must receive an explicit disposition
Review whether the T3 report fully and accurately addresses each item. Use RESOLVED / PARTIALLY RESOLVED / UNRESOLVED with reasons and exact report sections.

**M1 — Complete Stage 0A admission conditions**
- Is the 20-check table clearly only a summary of principal blockers, with all applicable individual check-card and §5.4 conditions still mandatory?
- 0.1: stage И completion, REF-BASE, REF-CTL, НК-С, К11, root-observability limit, complete transfer confirmation across reboot.
- 0.2–0.5: separate Р18 for each root control Т11, and no requests until all required conditions are confirmed.
- 0.5: is the complete pinned required-file list actually specified or merely referred to? Are phase objects distinct for each cell and phase?
- 0.7: PASS 0.6, positive controls for every required address, no bypass network mechanisms.
- 0.10A: В3, reviewed service files and hashes.
- 0.6 rejection of extra field/path/second task; 0.14 exact “Сбой проверки”, filesystem-memory accounting, and both ATM/Windows response.
- 0.33: synthetic inputs contain decoys, but outputs/evidence must show their absence; unknown-key stop, positive controls, alternate representations.
- Exact 0.11 plan-vs-architecture discrepancy.
- Exact 0.27 plan T0-view exclusion rationale vs architecture two-fingerprint statement.
- Exact 0.30 step 9 confirms the pair; prohibition lifted only at step 10.
- 0.31: preserve atm_db_id when restoring only journal; information-only mode for late events; block on unconfirmed counters; hello behavior; reject stale commands.
- Exact distinction between REPORTED and independently verified PASS; no future architecture capability can itself establish PASS.

**M2 — Primary evidence record and receipt**
- Decision component creates receipt only after independent reconciliation; evidence store only delivers it.
- Who creates/controls the primary record and control mark? Who has read/write rights? Are these genuinely specified, or explicitly UNKNOWN?
- Can owner and Reviewer verify outside Registrar privileges? Is the verification channel actually defined or honestly UNKNOWN?
- Registrar cannot modify the receipt or protected primary record.
- Primary record must be anchored before evidence acceptance.
- Independent checks for process shutdown, descendants, queued tasks and delayed launches.
- If a common controller can alter/rollback the trusted node, freshness/integrity remains UNKNOWN until an independent external anchor is demonstrated.
- Retain the common trust point where one person controls execution and evidence paths.
- Do not let a proposal be described as implemented or validated.

**M4 — Technical-source accuracy**
- systemd v255: UKI can be signed as a whole subject to documented conditions; not every UKI is signed or attested.
- PCR 4 whole image; PCR 11 eight of nine described sections excluding .pcrsig; external command line in PCR 12 only if accepted and TPM available; under Secure Boot with embedded .cmdline, invocation parameters attempting override are ignored; other resources have their own measurement rules.
- None of this proves a signed UKI, active TPM, or measurement of actual ATM working environment.
- QEMU wording: guest trust classification and security-policy coverage must not be conflated; policy coverage depends on accelerator and machine configuration; QEMU master is mutable and 11.2.50 is not pinned for ATM.
- WSL source must cite both Trust boundaries lines 5–20 and Untrusted workloads lines 36–42.
- Distinguish visible publication dates from old updated_at metadata; no unsupported historical content/version mapping.
- Unsupported source chain must remain UNKNOWN.

**R2-1 — Admission vs observability**
- Verify exact O3 scope: 0.1–0.7, only applicable 0.8 portion for 0A, 0.10A, 0.11–0.14 and 0.27; no 0.9 and no conflation of 0.8/0.10 subparts.
- Resolve 0.6 classification consistently across §9.3 and §9.4. The report must distinguish an externally observable partial fact (machine state/traffic) from the decisive criterion (instance count, rejection of extra request, no queued task). Does its P1/P2 label accurately express this, or should P1 remain UNKNOWN?
- For every candidate, distinguish: observability of one instance; existence of an independent repeat; applicability to ОБ-1.
- ВАР-4 Windows object-read evidence must not imply proof of full operation order.
- No observability label may imply a blocked check passed or architecture admitted.

**R2-2 — Continuity and split histories**
- Matching ID/hash after disconnection does not establish continuity through the final event.
- Receipt/confirmation of data-set delivery is distinct from authorization to resume.
- Split histories require independently obtained tree heads/roots, tree sizes, ordering and consistency proofs, not mere inclusion of one record.
- Unknown interval preserves prohibition; no automatic retry/resume.
- RFC 9162 remains an analogy/standard capability, not a deployed implementation guarantee.

### C. Retained earlier review findings
Confirm that R1 H1–H5, M3, M5 and L1 remain addressed and have not regressed. Also check the R2 disposition table and exact cross-references for internal contradictions, stale statements, or unsupported assertions.

### D. Additional adversarial checks
At minimum, explicitly examine:
- whether “complete pinned required-file list” in §9.2 is truly complete or merely says the directories `/opt/atm` and `/etc/atm`;
- whether the 0.6 `Ч / ?` row in §9.3 conflicts with §9.4 saying decisive P1 facts have no independent source;
- whether the evidence receipt, primary-record anchor, control mark, and independent verification channel form a coherent chain or remain intentionally UNKNOWN;
- whether the report overstates what a hypervisor, disk snapshot, external network observation, TPM/PCR, QEMU or RFC 9162 can prove;
- whether all claimed changes in §14 are actually present and correctly described;
- whether T3 compliance statements are independently supported or merely author assertions.

Do not demand certainty where the evidence does not support it. Mark UNKNOWN where appropriate. A candid, correctly blocked report is preferable to a false resolution.

## Required verdict and output

Use exactly one review status:
- APPROVED
- APPROVED WITH NOTES
- CHANGES REQUIRED
- REJECTED

If evidence is insufficient to reach a verdict, state UNRESOLVED as the outcome and explain why; do not convert uncertainty into approval.

Create exactly one new Russian Markdown report:
`CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_R3_FINAL_REVIEW.md`

The report must include:
1. Verdict and concise executive summary.
2. Scope, base/head refs and independently verified branch/file comparison.
3. Findings table with severity, disposition, evidence/sections, and required action (if any).
4. Explicit disposition for every R2 item and every retained R1 item listed above.
5. Source verification limits and any UNKNOWN claims.
6. Compliance assessment, separating verified facts from author-reported statements.
7. Confirmation that Stage 0A remains CLOSED/FROZEN and BLOCKED and no permissions are granted.
8. Clear statement whether the report is suitable to close this review cycle without further corrections.

Do not edit the target report or any other existing file. Do not create auxiliary files, checklists, source changes, or implementation artifacts. Publish only this review report on the current R3 branch. If publication requires a prohibited method, stop and report the blocker.

## Stop conditions

- No fixes or follow-up task. This is the final review slot R3.
- Do not launch another review or Claude task.
- No T4/R4, new cycle, PR, merge, architecture adoption, Stage 0A, environment activity, real CLI/agent use, credentials, production data, or spending without a new direct owner instruction.
