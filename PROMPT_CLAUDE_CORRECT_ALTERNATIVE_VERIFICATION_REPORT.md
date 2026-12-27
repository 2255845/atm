# Claude Task — Correct Alternative Verification Architecture Report After Codex Review

## Objective
Revise the existing Russian report `V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md` in response to the independent Codex review:
`review/v0310-independent-observer-alternatives-r1/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_REVIEW.md`.

This is a narrowly scoped document correction task. Preserve useful analysis and the current conservative conclusion. Do not turn unknowns into claims of impossibility or imply that any candidate is approved.

## Binding project constraints
1. Approved architecture remains v0.3.10. AM1–AM5 and all alternatives remain unapproved drafts.
2. Stage 0A remains **CLOSED/FROZEN and BLOCKED**.
3. Documentary work only. Do not access the owner's computer, Windows, WSL, accounts, credentials, networks, provider accounts, or production data.
4. Do not run shell commands, CLI commands, scripts, probes, tests, builds, installers, or environment checks. This includes harmless commands such as `true`. Do not delegate prohibited activity.
5. Do not install software, create accounts, change settings, provision infrastructure, or launch real Claude/Codex agents through ATM.
6. Do not modify source code, v0.3.10, Stage 0A plan, README, owner decisions, architecture/status/register documents, or any previous report other than the single target report below. Do not create a PR, merge, or deploy.
7. Use browser/documentation research and GitHub's supported web/API interface only. **Do not use shell, Git CLI, terminal, scripts, or local command execution for publication.** If the GitHub interface cannot publish the corrected report without prohibited commands, stop and report the publication blocker; do not improvise.
8. You are authorized to publish the corrected report automatically on this task branch. This permission covers only the corrected report file.

## Required inputs
Read fully:
- Current report from `design/v0310-independent-observer-alternatives/V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`.
- Codex review from `review/v0310-independent-observer-alternatives-r1/CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_REVIEW.md`.
- Codex task prompt and Claude's original task prompt.
- Root README and owner decisions on main.
- Relevant v0.3.10 architecture sections and exact Stage 0A plan checks.
- Relevant source reports cited by Codex where necessary.

Do not open `_AI_TEAM`.

## Required corrections

### H1 — Internal observer/root independence
- Correct the inference that absence of a normal/authorized root path establishes detection of interference by an already privileged guest actor.
- State precisely which events are independently observed and which are only guest self-reports.
- For K1, explain that an internal audit source remains exposed to guest root/kernel unless an independently validated mechanism detects suppression or tampering.
- If no independent evidence source is established for a decisive event, mark it UNKNOWN and keep the result blocked.

### H2 — K1 P1/P2 classifications and Windows components
- Revisit K1 classifications for checks 0.2–0.6 and 0.11, and every other affected check.
- External hypervisor observation of VM lifecycle, disk, or network does not automatically attest every guest-internal refusal, permission check, service configuration, or GUI result.
- Distinguish the existing v0.3.10 working WSL environment, a proposed replacement Linux runtime, and a repeat copy. Similarity between the latter two does not prove properties of the former.
- Include the Windows ATM application, trust journal, Git operations, owner UI, startup/stop semantics, and working identity in the relevant trust/evidence mapping.

### H3 — Checks 0.27–0.31
- Rework evidence mapping for both Windows and Linux sides.
- For 0.27, show independent sources for both required sides.
- For 0.28–0.30, explain why endpoint snapshots do or do not prove operation ordering and decisions at each required step.
- For 0.31, distinguish full local rollback behavior from the specific mandatory recovery checks and their dependencies.
- Do not use a final state snapshot as proof of an entire transition history unless the source supports that conclusion.

### H4 — Evidence chain and closure
- A live external session is not by itself proof that the internal observer remained alive and complete.
- Specify, per candidate, who independently attests start, continuity, end-of-run, event completeness, and shutdown.
- Address missing tail, loss of final acknowledgement, split histories, rollback, key loss, replay, and service unavailability.
- Preserve the distinction between authenticity, integrity, ordering, completeness, truth, and freshness.

### H5 — Full comparison for K2–K4
- Add equivalent trust/evidence/independence-chain analysis for K2, K3, and K4, or explicitly mark each unanalysed link UNKNOWN and stop the candidate's admission chain at that point.
- Add K4 to the missing traceability/equivalence matrices.
- Show a repeat/control path for K2 if one is claimed; otherwise state that it is absent.
- Do not imply that K2 solves same-account interference inside guest Windows/WSL.

### M1 — Traceability and plan semantics
- Preserve the verified identifiers and exact source ranges, but explicitly explain the selected 20 checks and omitted checks.
- Clarify 0.10 versus 0.10A, 0.9 treatment, dependencies, owner decisions, existing admission restrictions, and REPORTED versus independently verified evidence.
- Include the actual admission status separately from candidate technical capability. No check can be PASS merely because a future architecture might support it.

### M2 — Common-mode trust
- Explain trust in firmware, physical operator, hypervisor administrator, image builder, source/build pipeline, signing-key holder, registrar, decision component, evidence store, and remote provider.
- Avoid calling the proposed three-node K1 topology "minimal" unless minimality is demonstrated. Label it a candidate arrangement.
- Clarify where registrar and decision component reside, who controls them, and who can independently inspect receipts.

### M3 — Equivalence and order of operations
- Correct any wording that could imply the working ATM is put into service before equivalence and admission are confirmed.
- State that any future configuration comparison would require separate owner authorization and, before admission, only a separately authorized synthetic-data sandbox.
- Add the missing change map for transport, two databases, failure ordering/retries, GUI, and network boundaries.
- Owner-defined tolerances are placeholders, not approved allowances. They cannot waive a mandatory property without a formal architecture decision.

### M4 — Source precision
- Correct source metadata and exact versions/dates/sections where Codex identified discrepancies.
- Give exact lines/sections for WSL audit code and systemd UKI/TPM claims.
- State QEMU version/configuration scope and the historical limits of LibVMI references.
- Distinguish standards' capabilities from implementation-specific guarantees.
- If a source chain cannot be validated, mark it UNKNOWN and say so.

### M5 — Compliance record
- Preserve the candid statement that the previous publication used Git CLI despite the explicit prohibition.
- Do not excuse it by the report-publication authorization.
- For this task, use only the permitted browser/GitHub interface. If blocked, stop rather than use CLI.

### L1 — Naming
- Resolve ambiguous identifiers such as Н1, К1, К3, К4 where they overlap with plan/source identifiers.

## Deliverable
Update only:
`V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`

The corrected report must:
- retain Russian language;
- include a short change log mapping Codex findings to corrected sections;
- preserve the exact conservative status, such as `NO VIABLE OPTION PROVEN — BLOCKED`, unless evidence justifies an even more restrictive conclusion;
- clearly state that K1 is only a candidate for further documentary study, not a proven architecture;
- explicitly state that no implementation, Stage 0A, environment activity, real agent launch, purchase, installation, test, account/key use, production data access, or spending is authorized;
- accurately disclose all compliance deviations, without inventing actions.

Do not add a new report, prompt, checklist, source file, or other deliverable. Only the single target report may change in this task branch.

## Stop conditions
If you cannot substantiate a correction from authoritative sources, mark it UNKNOWN and preserve BLOCKED. If you cannot publish through the supported GitHub interface without prohibited commands, stop and report that obstacle. Do not use shell/CLI as a fallback.