# Claude T3 — Final Corrections After Codex R2 Review

## Objective

Make one final, narrowly scoped correction to the existing Russian report:

`V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`

This is T3, the third and final Claude task in the current review cycle. Codex R2 returned `CHANGES REQUIRED`. Address all remaining material findings listed below. Do not start a new design study or broaden the subject.

## Binding inputs

- Target report currently at `revision/v0310-independent-observer-alternatives-codex-fixes`, commit `d9b38acd97a8a8e80f68186e14cd105042145e41`.
- Codex R2 review: `review/v0310-independent-observer-alternatives-r2/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_R2_REVIEW.md`.
- Previous Codex R1 review: `review/v0310-independent-observer-alternatives-r1/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_REVIEW.md`.
- Previous Claude correction prompt: `revision/v0310-independent-observer-alternatives-codex-fixes/PROMPT_CLAUDE_CORRECT_ALTERNATIVE_VERIFICATION_REPORT.md`.
- Approved v0.3.10, Stage 0A plan, owner decisions and main README remain authoritative.

Read the full R2 report and target report before editing.

## Non-negotiable project constraints

1. Approved architecture remains v0.3.10. AM1–AM5 and ВАР-1–ВАР-4 remain unapproved drafts.
2. Stage 0A remains **CLOSED/FROZEN and BLOCKED**.
3. Owner threat-model decision ВР-1 = Б remains binding: independent repeat must detect intentional interference by a process under the same Windows account, including root in the checked Linux distribution.
4. Documentary work only. Do not access the owner's computer, Windows, WSL, accounts, credentials, networks, provider accounts, or production data.
5. Do not run shell commands, Git CLI, terminal commands, scripts, browser JavaScript, probes, tests, builds, installers, environment checks, or helper agents. This includes harmless commands and attempts to execute blocked scripts. Do not delegate prohibited activity.
6. Do not install software, create accounts, change settings, provision infrastructure, or launch real Claude/Codex agents through ATM.
7. Do not modify source code, v0.3.10, Stage 0A plan, README, owner decisions, architecture/status/register documents, or any previous report other than the single target report below.
8. Do not create a PR, merge, or deploy.
9. Use browser reading and GitHub's supported web interface/API only. Do not use shell, Git CLI, terminal, scripts, local command execution, or browser scripting for publication. If the supported GitHub interface cannot publish the report, stop and report the blocker. Do not improvise.
10. Automatic publication permission applies only to the corrected target report on this task branch.

## Required corrections from R2

### M1 — Complete Stage 0A admission conditions
Codex found that the report's selected 20-check summary is not a complete admission checklist.

Correct §9.2 and relevant traceability tables:
- Label the table as a summary of principal blockers, not exhaustive prerequisites.
- State that every applicable condition in the plan's individual check cards and §5.4 remains mandatory.
- For 0.1 include stage И completion, REF-BASE, REF-CTL, НК-С, К11, the root-observability limit, and completed transfer confirmation across reboot.
- For 0.2–0.5 include separate Р18 for each root control Т11 and prohibit requests until all required conditions are confirmed.
- For 0.5 include the complete pinned required-file list and distinct phase objects.
- For 0.7 include PASS 0.6, positive controls for all required addresses, and prohibition on bypass network mechanisms.
- For 0.10A include В3 and reviewed service files with hashes.
- In §§9.4 and 9.8 preserve 0.6's rejection of extra field/path/second task and 0.14's “Сбой проверки”; include filesystem memory accounting and both-side response.
- For 0.33 clarify that absence of decoys is tested in outputs/evidence, while synthetic inputs themselves contain decoys. Include unknown-key stop, positive controls and alternate representations.
- Clarify the exact 0.11 plan-vs-architecture discrepancy.
- For 0.27 distinguish the plan's T0-view exclusion rationale from the architecture's two-fingerprint statement.
- For 0.30 make clear that step 9 confirms the pair and the prohibition is lifted only at step 10.
- For 0.31 add mandatory checks: preservation of atm_db_id when restoring only the journal, information mode for late events, block on unconfirmed counters, hello behavior, and rejection of stale commands.
- Preserve the fact that the 20 checks are a selected comparison set, not permission to skip any plan requirement.
- Preserve exact distinction between REPORTED and independently verified PASS; no check can be admitted solely because a future architecture might support it.

### M2 — Define who attests and protects the evidence receipt
Codex found that the report's diagram says the evidence store sends a receipt to the owner but does not identify who creates it or how it is protected.

Clarify the proposed (not approved) IР model:
- Decision component, after independent reconciliation, creates the receipt.
- Evidence store delivers it.
- Registrar cannot modify the receipt or protected primary record.
- Identify who controls the primary record, who has write/read rights, and how the owner and Reviewer verify it outside Registrar privileges.
- If the entire trusted node can be rolled back or altered by a common controller, keep the claim UNKNOWN until an independent external anchor is demonstrated.
- Require the primary record to be anchored before the evidence is accepted.
- Require independent checking of process shutdown, descendants, queued tasks and delayed launches.
- Explicitly retain a common trust point if one person controls both the execution and evidence-controlling paths.
Do not present this as an implemented or validated protocol.

### M4 — Correct precise technical-source statements
- In §7.7, say systemd v255 UKI can be signed as a whole subject to the documented conditions; do not imply every UKI is signed or attested.
- Correct PCR claims: PCR 4 measures the image as a whole; PCR 11 covers eight of the nine described sections, excluding .pcrsig. External command line is measured in PCR 12 only when accepted and TPM is available. Under Secure Boot with embedded .cmdline, invocation parameters attempting to override it are ignored. Other resources have their own measurement rules.
- Explicitly state none of these claims proves a signed UKI, active TPM, or measurement of the actual ATM working environment.
- In §12, correct QEMU wording: the security-policy coverage depends on the accelerator and machine configuration; do not state that a guest is considered untrusted only under those conditions. QEMU master is mutable; version 11.2.50 is not selected/pinned for ATM.
- In WSL source references include both Trust boundaries lines 5–20 and Untrusted workloads lines 36–42. Distinguish visible publication dates from old `updated_at` metadata; do not claim historical content/version correspondence unless verified.
- Mark any unsupported source chain UNKNOWN.

### R2-1 — Separate admission status from observability classifications
- Correct §10.2 O3 range: use the actual applicable coverage, distinguishing 0.1–0.7, the 0.8 portion applicable to 0A, 0.10A, 0.11–0.14 and 0.27. Do not imply 0.9 is part of 0A or conflate 0.8/0.10 subparts.
- Resolve the inconsistency for 0.6 between Ч in §9.3 and the dash in §9.4. Name the exact externally observable fact and its limit, or mark that there is no independent source for P1.
- For each candidate distinguish: observability of one instance, existence of an independent repeat, and applicability to ОБ-1.
- For ВАР-4, do not generalize Windows object-read evidence into proof of the complete operation order.
- Ensure no classification implies the blocked check has passed or that the architecture is admitted.

### R2-2 — Independent continuity and split-history verification
- Clarify that matching one ID and hash after a disconnection does not establish continuity up to the final event.
- Separate proof that a data set was received from permission to resume activity.
- For split histories, require independently obtained tree heads/roots, sizes, ordering and consistency proofs, not mere inclusion of one record.
- Preserve the prohibition if any interval is unknown.
- Unknown outcome must not trigger automatic retry or resume.
- Keep RFC 9162 as an analogy/standard capability, not a deployed implementation guarantee.

## Compliance record

The corrected report must retain:
- the earlier confirmed Git CLI/shell publication violation in revision 1;
- the separate revision 2 attempt to invoke browser JavaScript, which was prohibited even though the author says it was blocked and returned no text;
- the fact that the latter disclosure is based on the author's report and was not independently verified;
- the claim that revision 2 was published using GitHub web editor must remain attributed to the author, not represented as independently proven.

Do not attempt any scripts or commands in this task. If you cannot publish through the supported GitHub interface, stop and report the blocker.

## Deliverable and scope

Modify only:
`V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`

Do not create a second report, checklist, source file, or other deliverable.

Keep the report in Russian. Include a concise change log mapping R2 findings M1, M2, M4, R2-1 and R2-2 to corrected sections.

Preserve the exact conservative conclusion:
`NO VIABLE OPTION PROVEN — BLOCKED`

Preserve:
- Stage 0A CLOSED/FROZEN and BLOCKED;
- ВАР-1 is only a candidate for further documentary study, not a proven architecture;
- no implementation, Stage 0A execution, environment activity, real agent launch, purchase, installation, test, account/key use, production data access, or spending is authorized.

Do not change architecture or owner policy. Do not claim that any UNKNOWN has been resolved without evidence.

## Stop conditions

If any correction cannot be substantiated from the supplied authoritative documents or primary sources, mark it UNKNOWN and retain BLOCKED. If publication requires a prohibited method, stop and report the blocker. Do not use shell/CLI/scripts as fallback.
