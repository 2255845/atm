# Claude T1 — Documentary architecture study of ВАР-1 (separate physical Linux machine)

## Assignment

Prepare one rigorous, documentary-only architecture study of **ВАР-1: move the Linux execution/verification environment to a separate physical computer**, as a candidate alternative to the WSL environment in ATM architecture v0.3.10.

This is a new, separately authorized documentary cycle T1/R1. The owner explicitly authorized Claude T1 followed by an independent Codex R1 review. This authorization is limited to this documentary study and publication of its report. It does not authorize implementation, environment access, purchases, account creation, installation, testing, real CLI/agent launches, credentials, production data, spending, PR, merge, or deploy.

## Authoritative baseline and inputs

- Repository: `2255845/atm`
- Base branch: `main`
- Exact base commit: `90727fdbfe733ed104773ba6713a6b16731696b6`
- Canonical project rules: root `README.md` and `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`.
- Active architecture: `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`.
- Frozen Stage 0A plan: `ATM_STAGE_0A_EXECUTION_PLAN.md`.
- Prior alternative-architecture study (reference, not authority): `V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md` in branch `revision/v0310-independent-observer-alternatives-r2-fixes`.
- Independent final review: `CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_R3_FINAL_REVIEW.md` in branch `review/v0310-independent-observer-alternatives-r3`.
- The R3 report is a review result, not an architecture amendment or owner approval.

Read the applicable authoritative documents and the prior study/review before writing. Do not read `_AI_TEAM`.

## Owner decisions and mandatory carry-forward constraints

1. Owner policy **ВР-1 = Б**: an independent repeat must detect intentional interference by a process running under the same Windows account, including root of the checked distribution. Do not weaken this threat model.
2. Stage 0A is **CLOSED/FROZEN and BLOCKED**. Do not execute it, reopen it, or treat this study as permission to do so.
3. v0.3.10 remains the active architecture. AM1–AM5 and ВАР-1 are unapproved proposals.
4. The prior R3 review found the 0.5 pinned required-file list for `/opt/atm` and `/etc/atm` incomplete/not present. Carry this forward explicitly as **UNKNOWN** (including completeness of the list); every dependent check/admission remains **BLOCKED**. Do not infer or invent file paths, claim completeness, or silently resolve this UNKNOWN.
5. The prior R3 review cycle T1/R1–T3/R3 is exhausted. This assignment opens a new, narrow documentary cycle. It does not authorize any additional task/review beyond this new T1 and its separately authorized R1.
6. Quota availability for Claude/Codex is not established by this prompt. If the agent's applicable quota is exhausted or unavailable, stop safely, preserve the partial state, identify the agent and limit state, and do not claim completion. Do not estimate reset time unless reliable.

## Core question

Can a separate physical Linux machine provide a trustworthy independent verification path under policy ВР-1, while preserving the relevant guarantees and workflow requirements of ATM v0.3.10? If not proven, identify exactly what remains UNKNOWN and why.

**Do not assume that physical separation alone creates independence.** Analyze the complete trust and control chain, including who controls each machine, firmware, boot chain, hypervisor (if any), operating system, image/build pipeline, signing keys, observer, registrar, evidence store, decision component, network, update path, recovery path, and reviewer. Identify common administrators, common credentials, common physical operator, shared accounts, shared secrets, shared management consoles, and rollback/replay opportunities.

## Required analysis

### A. Scope and compatibility
- Define the exact candidate topology for ВАР-1 and distinguish:
  - original Windows/ATM working computer;
  - separate physical Linux execution node;
  - any independent repeat node;
  - evidence/receipt/anchor services;
  - owner and reviewer workstations/accounts.
- Clearly distinguish the original WSL object (ОБ-1), replacement Linux object (ОБ-2), and independent repeat object (ОБ-3).
- Explain which v0.3.10 components stay on Windows, which move, which are replaced, and which require protocol/architecture changes.
- Map all relevant v0.3.10 requirements and all 20 Stage 0A checks to the candidate. Do not use a selective subset as if exhaustive. Identify each check's applicability, evidence source, observer, trust dependency, and whether it is independently repeatable.
- State clearly that validating ОБ-2/ОБ-3 does not establish equivalence to ОБ-1 or prove the original v0.3.10 working environment. Identify the owner decision/amendment required if the target environment is replaced rather than verified.

### B. Policy ВР-1 threat model
- Treat intentional interference by a process under the same Windows account as in scope.
- Analyze compromise/interference by:
  - the working Windows account;
  - local Windows administrator/SYSTEM/kernel;
  - Linux root on the separate node;
  - administrator of the separate node;
  - administrator of the repeat node;
  - physical operator;
  - image builder and signing-key holder;
  - network attacker;
  - evidence-store/registrar/decision-component operator;
  - reviewer and owner-side devices.
- Separate adversary capabilities from assumptions explicitly accepted outside the protection boundary. Do not imply protection from firmware/hardware or administrators if they are common trust roots.

### C. Independent observation and evidence
- For every decisive fact, specify who observes it, from where, through which mechanism, and why the subject being checked cannot silently forge, suppress, reorder, replay, roll back, or selectively present it.
- Distinguish:
  - authenticity;
  - integrity;
  - completeness;
  - ordering;
  - freshness;
  - truth of the underlying observation;
  - continuity across disconnection/restart;
  - proof of receipt versus permission to resume.
- Design evidence continuity so independently obtained tree heads/roots, sizes, ordering, and consistency proofs can detect split histories, truncation, rollback, missing tails, replay, delayed delivery, key loss, and service unavailability. RFC 9162 may be used only as an analogy unless a concrete conforming transparency-log design is actually specified.
- Explain who creates and protects a primary record and receipt; who can read/write each; how owner and reviewer verify them outside Registrar privileges; and how an independent anchor is established before evidence is accepted.
- Explicitly state that a live remote session, matching hash, or successful receipt alone does not prove complete event observation or authorize resumption.

### D. Repeatability and equivalence
- Define what “same configuration” means for the two Linux nodes: hardware/firmware, kernel, OS image, packages, services, policy, identity, network, storage, permissions, environment variables, secrets, and ATM configuration.
- Explain how equivalence can be established without sharing a common control path that defeats independence.
- Explain which tests require the same account/configuration and which must be repeated independently.
- Identify any test where the separate physical design cannot observe the decisive event. Such a test remains UNKNOWN/BLOCKED; do not substitute a proxy without explaining its limits.
- Analyze the Windows-side application, Git, trust journal, GUI, decision logic, and local databases. A separate Linux node does not automatically protect these Windows components from the working Windows account.

### E. Operational failure and recovery
- Cover node loss, power/network loss, interrupted transfer, delayed/reordered messages, partial writes, stale commands, retries, duplicate delivery, clock skew, reboot, rollback, disk restore, credential/key rotation or loss, node replacement, software update, and owner/reviewer unavailability.
- Define fail-closed behavior: unknown interval or evidence gap blocks; no automatic retry/fallback; recovery requires explicit observation and owner authorization where applicable.
- Explain how the ATM two-store/recovery model, T0/T1 snapshots, file transfer, queued tasks, process lifecycle, GUI, and status reporting would change.
- Do not claim a recovery path is safe unless its trust and evidence chain are specified.

### F. Practicality and decision
- Provide a realistic component and responsibility inventory, minimum hardware/network assumptions, operating/administrative burden, single-person versus multi-person operation, recurring costs as categories (no invented prices), and principal failure modes.
- No shopping or vendor selection is required.
- Compare at least:
  1. one separate Linux physical node;
  2. two separately administered physical Linux nodes (execution + independent repeat);
  3. a separate evidence/anchor service;
  4. a design with no external service, if considered.
- Identify the minimum viable candidate architecture and explain why it is or is not sufficient under policy ВР-1.
- Provide a decision table with statuses: PROVEN FROM DOCUMENTATION, PLAUSIBLE BUT UNPROVEN, UNKNOWN, BLOCKED, NOT APPLICABLE. Do not use PASS for untested claims.

## Deliverables and publication scope

Create exactly one Russian report:
`V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY.md`

The report must include:
- concise executive conclusion;
- assumptions and explicit non-assumptions;
- topology diagram (Mermaid is acceptable);
- trust-boundary and role matrix;
- requirement/check traceability matrix;
- evidence lifecycle and failure/recovery sequences;
- unresolved questions and evidence needed to resolve each;
- alternatives and trade-offs;
- exact owner decisions required before any later stage;
- clear final status: PROVEN / PLAUSIBLE BUT UNPROVEN / UNKNOWN / BLOCKED, as appropriate;
- source list with exact version, date, URL, and the claim each source supports;
- explicit limitations of documentary-only analysis;
- change log.

Publish the report in the existing branch `design/v0310-var1-independent-architecture`. The branch is based on the exact main commit above. The only permitted new/modified file is the report named above. Do not modify source code, architecture, plan, README, owner decisions, status/register, or any other file.

## Strict prohibitions

- No shell, terminal, PowerShell, CMD, Git CLI, command execution, scripts, browser JavaScript, console snippets, developer tools, or automation.
- No tests, probes, environment inspection, installs, builds, account creation, configuration changes, network scans, or access to the owner's computer, Windows, WSL, disks, files, accounts, credentials, provider subscriptions, or production data.
- No real Claude/Codex CLI or other agent launches; no API keys, tokens, spending, or provider-account use.
- No source modifications, PR, merge, deploy, or changes outside the one report file.
- Do not reopen Stage 0A or propose manual command entry as a workaround.
- Do not convert UNKNOWN to PASS based on absence of contrary evidence.
- Do not claim an action was performed unless it was actually performed through an allowed mechanism. If publication cannot be completed without a prohibited method, stop and report the blocker instead of violating the restriction.

## Required final response

Return a concise Russian summary with:
1. report link and exact commit;
2. final status and the strongest supported conclusion;
3. what remains UNKNOWN/BLOCKED, especially the 0.5 file-list completeness;
4. confirmation of changed-file scope;
5. quota state (confirmed exhausted / suspected / unavailable / known available), with reset time only if reliably known;
6. compliance statement, distinguishing independently verified facts from author-reported actions.

Do not claim that the architecture is approved or ready for implementation.
