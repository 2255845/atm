# Codex R2 — independent review of corrected ВАР-1 architecture study

## Authorization and scope
The owner explicitly authorized this single Codex R2 review after Claude T2. This authorization covers only an independent documentary review and publication of exactly one Russian review report in this branch. It does not authorize implementation, environment inspection, tests, probes, agent launches, or any changes beyond that report.

Repository: 2255845/atm
Base: revision/v0310-var1-independent-architecture-r1-fixes
Expected base HEAD: 9ffec34dcb7f361f0f47dada8cc8f5753215eb4b
Review branch: review/v0310-var1-independent-architecture-r2
Target report: CODEX_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R2_REVIEW.md

## Review objective
Independently review Claude T2's corrected report:
V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY_CORRECTED.md

Do not rely on Claude's self-assessment. Verify claims against the authoritative repository materials and the prior Codex R1 findings. Decide whether the report is accurate, complete enough for documentary design, and honest about unresolved evidence. Do not select or approve an architecture merely because the report is improved.

## Required source review
Read, as applicable:
- root README.md;
- OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md;
- AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md;
- ATM_STAGE_0A_EXECUTION_PLAN.md;
- Claude T1 and T2 prompts/reports;
- Codex R1 review;
- relevant AM1–AM5 draft/revised proposal and prior independent-observer reviews.
Do not read anything under _AI_TEAM.

## Required checks
1. Verify branch base/head and exact changed-file list. Confirm no source, architecture, plan, README, owner-decision, register, status, or unrelated report changes.
2. Reassess all Codex R1 findings H1–H5 and medium findings. State RESOLVED / PARTIALLY RESOLVED / UNRESOLVED with evidence and exact locations.
3. Independently inspect the 20 Stage0A check numbers and their dependencies. Confirm that 0.5 file list and its completeness remain UNKNOWN and that dependent admissions remain BLOCKED. Do not invent file paths or treat UNKNOWN as PASS.
4. Scrutinize the T2 traceability matrix, especially:
   - 0.1 prerequisites, reference baselines, controls and admission order;
   - 0.2–0.5 individual root controls, R18 requirements, phase objects, T12/T13 and the UNKNOWN pinned file list;
   - 0.13 project-code isolation and proof of no temporary access;
   - 0.14 every resource limit, filesystem memory accounting, expected failure result, and Windows/ATM responsiveness;
   - 0.27 T0-view/T0-full and architecture/plan fingerprint discrepancy;
   - 0.31 restoration, atm_db_id, late events, counters, hello, stale commands;
   - 0.32/0.33 positive controls, decoys, evidence/output absence, prerequisite semantics.
5. Check stop/restart/recovery: cancellation accepted vs process tree actually stopped; descendants, queued/delayed launches, auto-restart, power/network loss, ambiguous outcomes, delivery retry vs execution retry, and explicit owner permission before resumption.
6. Assess independent repeat and common-mode risks under policy ВР-1 = Б. Keep ОБ-1 (original WSL), ОБ-2 (replacement physical runtime), ОБ-3 (independent repeat) distinct. Do not infer equivalence of ОБ-2/3 to ОБ-1.
7. Review evidence trust chain: primary observer, Registrar, decision component, evidence store, independent anchor, protected records, completeness, ordering, freshness, continuity, rollback/split histories, receipt vs permission to resume. Identify unresolved circular trust and common controllers.
8. Independently verify important technical sources and the scope of what they prove. Flag mutable/unpinned sources, claims not supported by cited text, and distinctions between published dates and metadata dates.
9. Quota reporting: report only directly available quota state. If unavailable, write UNAVAILABLE. Do not infer exhaustion or reset. Do not estimate countdown.
10. Compliance: task forbids all shell/terminal/PowerShell/Git CLI/commands/scripts/browser JavaScript/console/developer tools/automation/tests/probes/environment checks. Use only supported GitHub web/API reading and writing. No shell, no CLI, no scripts, no browser automation. If any prohibited action occurs, stop that action, disclose it exactly, and do not conceal it. Do not claim compliance without an independently available action record.

## Required report
Create exactly one new Russian Markdown file:
CODEX_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R2_REVIEW.md

The report must include:
- verdict: APPROVED / APPROVED WITH NOTES / CHANGES REQUIRED / REJECTED;
- executive conclusion;
- verified branch/base/head and changed-file scope;
- findings table with severity, status, evidence, and required correction;
- explicit review of each R1 finding;
- 20-check/dependency assessment and 0.5 UNKNOWN treatment;
- evidence and recovery analysis;
- technical-source verification and limitations;
- quota status, with uncertainty explicit;
- compliance assessment, including prior reported deviations and current review limitations;
- clear statement of what remains BLOCKED and what this review does not authorize.

## Strict prohibitions
Do not edit or create any file except the single report above. Do not edit the target Claude report. Do not modify source, architecture, plan, README, owner decisions, register, status, or other reports. Do not create a PR, merge, deploy, install packages, create accounts, change Windows/WSL/Linux settings, run tests or probes, launch real Claude/Codex/CLI agents, use credentials/API keys, access production data, or incur spending. Do not use shell, terminal, PowerShell, Git CLI, scripts, browser JavaScript, console, developer tools, or automation.

If an essential source cannot be inspected within these limits, mark the point UNKNOWN and explain why. Do not guess.

## Final self-check
Before publication, verify through supported GitHub views that the branch contains exactly this prompt and the one review report as its changes relative to the specified base. If that cannot be established without prohibited means, state it UNKNOWN; do not use shell or Git CLI to check.

No follow-up agent task, no T3, and no second review are authorized by this prompt.
