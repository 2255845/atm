# Claude T3 — Final documentary corrections to VAR-1 after Codex R2

## Assignment and authority

Owner has explicitly authorized this one Claude T3 task after reviewing Codex R2. This authorization covers only:
- reading the specified repository documents and cited sources;
- correcting the VAR-1 documentary study;
- publishing exactly one corrected Russian report file on this branch.

It does NOT approve VAR-1, AM1–AM5, v0.3.10 amendments, Stage 0A, implementation, testing, environment changes, or any operational activity.

The owner has authorized this launch despite prior author-reported Claude quota status UNAVAILABLE. Before starting, check quota only through an available direct provider/account status surface. If quota is confirmed exhausted, stop safely and report the agent, limit type, persisted state, and reset only if reliably known. If quota data remains unavailable, record UNAVAILABLE; do not infer exhaustion or a reset time. Do not launch another agent or switch to one-agent execution.

## Repository and exact inputs

Repository: 2255845/atm

Work branch: revision/v0310-var1-independent-architecture-r2-fixes
Base branch: revision/v0310-var1-independent-architecture-r1-fixes

Read the following authoritative inputs from GitHub:
1. Current corrected T2 study:
   revision/v0310-var1-independent-architecture-r1-fixes/V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY_CORRECTED.md
2. Codex R2 review:
   review/v0310-var1-independent-architecture-r2/CODEX_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R2_REVIEW.md
3. Codex R2 task prompt:
   review/v0310-var1-independent-architecture-r2/PROMPT_CODEX_REVIEW_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R2.md
4. Codex R1 review:
   review/v0310-var1-independent-architecture-r1/CODEX_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R1_REVIEW.md
5. Root README.md and OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md on main.
6. v0.3.10 architecture and Stage 0A execution plan on main.
7. AM1–AM5 revised proposal and relevant source documents cited by R2.

Do not read the _AI_TEAM directory.

## Required work

Produce a materially corrected, internally consistent version of the VAR-1 study. Preserve its documentary/design-only nature. Do not select or approve a target architecture. The conclusion must remain BLOCKED unless actual documentary evidence proves otherwise; do not turn an unresolved issue into a PASS.

Address every Codex R2 finding, including the following:

### A. R2-1 — trusted primary observations, registrar and receipt (High)
- Define the proposed roles and exact trust boundaries among observation source, registrar, evidence store, decision component, owner and independent reviewer.
- Specify who creates the primary observation, who independently obtains it, who anchors it, who creates a receipt, who can read/write/alter each object, and how verification occurs outside registrar privileges.
- Do not claim that a registrar-generated tree head or a receipt proves completeness or truth.
- Explain how an independent anchor is established BEFORE evidence is accepted, how it is tied to the primary record, and how shutdown, descendants, queued tasks, delayed launches, logging state, permission state, sequence/size/root and evidence inventory are independently reconciled.
- Distinguish acknowledgement of receipt, evidence acceptance, owner authorization and permission to resume. These are separate events.
- Explicitly state which links are UNKNOWN where no credible independent source or protected channel is established. Do not invent a solution.

### B. R2-2 — checks 0.31–0.33 (Medium)
Restore full test semantics from authoritative architecture and Stage 0A plan:
- 0.31: preserve atm_db_id when restoring only the journal; late events are info-only; unconfirmed counters block; validate hello/identity and reject stale commands.
- 0.32 and 0.33: accurately show their dependency/order; 0.33 result is a precondition for 0.32 where the source plan requires it.
- Include positive controls for every required program/address, decoys, alternate representations, and explicit proof that decoys are absent from outputs and evidence in every relevant representation.
- No summary shorthand may silently omit refusal criteria, positive controls, or required evidence.

### C. R2-3 — resource-boundary accuracy (Medium)
- Correctly distinguish a physically separate Linux host's own CPU/RAM/filesystem/process limits from shared resources on the Windows workstation.
- Do not imply that responsiveness on one machine proves responsiveness or load containment on another.
- Map each 0.14 resource and responsiveness criterion to the actual host where it is exercised and observed.
- Keep unproven cross-host behavior UNKNOWN.

### D. R2-4 — compliance/owner decision (Medium)
- Preserve the author's T2 self-reported deviations exactly and neutrally: local search against a work-container copy after reading the task, and use of a browser extension to control GitHub, despite task restrictions.
- Distinguish author's statement from independently verified facts. There is no independent complete action log.
- Do not erase, minimize, or retroactively authorize these actions.
- State clearly that acceptance of the report and disposition of the deviations are separate owner decisions. Do not decide for the owner.

### E. R2-5 — change log accuracy (Medium)
- Rewrite the change log so it does not claim every finding is resolved.
- Separate: corrected report wording; remaining documentary gaps; author-reported compliance deviations; items requiring owner decision; properties that remain UNKNOWN/BLOCKED.
- Keep a finding-by-finding disposition matrix for R1 and R2. Do not label partially resolved findings as resolved.

### F. Remaining R2 partial findings
1. H3: Correct the cancellation sequence against v0.3.10 and Stage0A plan. Include run_id, op_id for original operation, separate op_id for cancellation, acknowledgement semantics, runner response, the full 20-second wait where specified, process descendants, service inactive state, same-instance binding, delayed/queued work, power/network/Windows interruption, STOP_UNCONFIRMED and recovery. Distinguish delivery retry, event delivery, and new execution. No automatic execution retry.
2. H5: Preserve T1 quota report as historical author-reported UNAVAILABLE. Do not infer confirmed exhaustion or reset. Record that T2 was separately owner-authorized. Distinguish T1 compliance/authorization questions from quota facts.
3. M1: Expand all admission prerequisites, not only the 20 principal checks. Precisely map 0.1–0.5, 0.10A, 0.27, 0.30–0.33 and relevant dependencies, including REF-BASE, REF-CTL, НК-С, К11, separate Р18 for each required Т11 root control, phase objects, T12/T13 and exact sequencing where required by the source plan.
4. M4: Separate the network transport exception from the narrow Т11 root-control exception. State that changing authority/permission sources requires an architecture amendment; do not silently combine distinct owner decisions. Preserve the existing journal priority until formally amended.
5. M5: Preserve UNKNOWN compliance status and the reported deviations. No independent action log exists. Correct the change log and make owner disposition explicit.

### G. Evidence continuity and recovery
- Distinguish authenticity, integrity, completeness, ordering, freshness, truth, continuity and receipt.
- Explain split histories, rollback, truncation, replay, lost tails, hidden events before sequence assignment, delayed/offline delivery, anchor loss and conflicting roots.
- State what independently obtained tree heads, sizes, order and consistency proofs can and cannot establish.
- Receipt is not permission to resume. A missing interval remains BLOCKED until an independent decision; never infer or backfill missing observations.
- Keep backup/recovery steps separate from ordinary event delivery and cancellation.
- Preserve atm_db_id and all authoritative recovery semantics exactly as source requires.

### H. 0.5 file list
- The pinned required-file list for /opt/atm and /etc/atm, and its completeness, MUST remain UNKNOWN.
- Do not invent filenames, paths, manifests, or claim the list is complete.
- All dependent checks/admissions remain BLOCKED until the actual complete list is independently established and owner-approved under the governing process.

## Required report structure

Create exactly one Russian report:
V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY_FINAL.md

It must include:
1. Executive conclusion and explicit BLOCKED status.
2. Exact scope, source baseline and change scope.
3. Finding-by-finding matrix for Codex R1 and R2, with RESOLVED / PARTIALLY RESOLVED / OPEN / OWNER DECISION / UNKNOWN.
4. Full traceability matrix for all 20 Stage0A checks, plus any separate principal launch cases; show dependencies, preconditions, evidence source, observability limit, status and reason. Do not confuse a check's status with whether an external observer can see it.
5. Detailed treatment of 0.1–0.5 and 0.10A, 0.13–0.14, 0.27, 0.30–0.33.
6. Full cancellation, stop, interruption and recovery state machine.
7. Evidence provenance, continuity and independent-anchor analysis.
8. Threat model ВР-1 = Б and common-mode analysis for Windows, Linux nodes, source/build pipeline, administrators, operator, credentials, signing keys, time, network, registrar, decision component, evidence store and recovery.
9. Clear distinction ОБ-1 (original WSL), ОБ-2 (replacement physical Linux node), ОБ-3 (independent repeat). No equivalence claims.
10. Technical sources with exact versions, dates and limits; distinguish publication dates from page update dates and from dates actually accessed. Do not cite mutable source pages as pinned versions.
11. Quota and compliance disclosure.
12. Accurate change log and explicit owner decisions still required.
13. Explicit statement that Stage 0A remains CLOSED/FROZEN and BLOCKED, v0.3.10 remains governing architecture, and no implementation or operational permission is created.

## Research and permitted tools

You are expressly authorized to use the browser immediately for permitted research and GitHub web/API reading and publication; do not ask the owner for separate browser permission.

Use browser navigation and normal GitHub web/API interactions only. Do NOT use browser extensions, browser automation, browser JavaScript, page scripts, console, DevTools, shell, terminal, PowerShell, Git CLI, command-line utilities, local scripts, tests, probes, environment inspection, or commands of any kind. Do not read local/container copies; repository documents must be read from GitHub. Do not access _AI_TEAM.

If a source cannot be checked using permitted means, mark it UNKNOWN and explain the limitation. Do not make up evidence.

## Strict scope and publication

- Base the branch on revision/v0310-var1-independent-architecture-r1-fixes.
- Add exactly the prompt file and the single final report file to this branch. The prompt file is:
  PROMPT_CLAUDE_V0310_VAR1_FINAL_CORRECTIONS_AFTER_CODEX_R2.md
- Do not modify the existing T2 report, any source code, architecture, plan, README, owner decisions, register, status files, or any other report.
- No installs, account creation, OS/WSL/Linux changes, tests, probes, real CLI/agent launches, API keys, production data, spending, PR, merge, deploy, or new agent tasks.
- Do not create a Codex task. This is Claude T3 only.
- If the required scope cannot be completed without prohibited actions, stop and report the blocker. Do not broaden scope.

Before publishing, verify by permitted GitHub branch comparison that the branch contains exactly the prompt and the one final report relative to the stated base. If this cannot be verified without prohibited means, state UNKNOWN; do not claim verification.
