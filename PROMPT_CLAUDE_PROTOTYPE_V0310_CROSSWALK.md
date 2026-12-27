# Claude Task — Read-only Prototype / v0.3.10 Architecture Crosswalk

## Objective
Prepare an evidence-based decision document showing how the completed prototype work (Steps 1–3) relates to the owner's approved ATM v0.3.10 architecture. The prototype is a learning/technical experiment within the ATM project, not a separately approved product and not an implementation of v0.3.10. Do not assume either that it must be discarded or that it can be adopted unchanged.

## Authoritative inputs
1. Read the current canonical team rules on `main`: `README.md` and `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`.
2. Read the approved architecture `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md` in full, including its stage gates, security model, MVP boundaries, acceptance criteria and sections 5.5 and 5.9.
3. Read the current status/register documents, but verify their claims against the actual repository and known later work. In particular, do not repeat stale Step 3/R67 status as current.
4. Inspect the prototype source at the exact accepted Step 3 implementation baseline: `6532a63d2fad6949a9c72a468ace27b983c3467a` (R73), plus the accepted Step 1 and Step 2 implementation history as needed. The R73 implementation was independently reviewed APPROVED WITH NOTES. Real CLI execution remains disabled.
5. Consider the Claude and Codex Step 3 readiness audits and their reports, especially the conclusion NOT READY and Codex's scope/architecture checkpoint. Treat reports as evidence to verify, not as unquestionable truth.

## Required analysis
Produce a concise but substantive crosswalk with these classifications for each relevant v0.3.10 requirement/component:
- MATCH — prototype demonstrably implements the same requirement.
- PARTIAL — some behavior exists, but material architecture requirements are missing.
- ABSENT — not implemented.
- CONFLICT — prototype design materially differs from or conflicts with v0.3.10.
- UNKNOWN — evidence is insufficient; state exactly what evidence is missing.

For every row provide:
- v0.3.10 section / requirement;
- prototype component and exact file(s)/symbols;
- classification;
- evidence (code/tests/docs, not merely agent claims);
- gap or risk;
- whether the prototype work is reusable as-is, reusable after adaptation, or should remain experimental.

At minimum compare:
- application/UI architecture and platform (Windows GUI vs v0.3.10 Windows + WSL2 split);
- task lifecycle, sequential execution, task limits and review workflow;
- Claude executor and Codex independent reviewer roles;
- project snapshots, working copies, T0/T1 and file transfer/package model;
- security boundaries, identities, filesystem/network confinement, secrets and credentials;
- quota/account state, cross-process coordination, durable pause/recovery and owner authorization;
- runners, fixed operations, process lifecycle and cancellation;
- checks/test execution isolation;
- trust journal, SQLite databases, event integrity, backup/recovery and cross-store consistency;
- manual owner-controlled transfer/publication and disabled components;
- GUI, reporting, logs, status and recovery;
- dependencies, Python/platform requirements and test evidence.

## Critical scope distinction
Explicitly separate three different activities:
A. Read-only evidence collection / architecture crosswalk.
B. Continued native prototype development as a learning experiment outside the v0.3.10 implementation stages.
C. Implementation governed by v0.3.10, including its applicable 0A/0B checks and agent-specific admission requirements.

Do not conflate A, B and C. Stage 0A remains closed/frozen and is not authorized. Do not start Stage 0A or 0B, alter the approved architecture, or treat this task as permission to begin v0.3.10 implementation. Identify which approvals and gates would be needed before any C activity. Do not assume that a separate account alone provides confinement. A Claude API route does not authorize use of an existing profile subscription. List decisions still required from the owner about identity, filesystem reach, network destinations, credentials, spending limits and stop criteria, without deciding them on the owner's behalf.

## Boundaries
- READ ONLY. Do not edit source, tests, architecture, status documents or the document register.
- Do not create commits, push, merge, deploy, install packages, change Windows/WSL settings, inspect secrets, or access production/customer data.
- Do not invoke, probe, or launch Claude Code, Codex CLI, or any other real agent process. Do not enable real execution.
- Do not run broad or expensive test suites unless already required and clearly safe; this is an architecture/code inspection task. Existing test evidence must be reported with its exact provenance and limitations.
- Do not propose an automatic migration or declare the prototype accepted as v0.3.10.
- If an input document or historical baseline is unavailable, state that explicitly; do not silently substitute another version.

## Deliverable
Create one report only: `prototype-v0310-crosswalk.md` on your assigned audit branch. Include:
1. Executive conclusion: what the prototype proves, what it does not prove, and whether it is a useful technical foundation.
2. The requirement crosswalk table described above.
3. Reusable components vs components requiring redesign.
4. The architecture conflicts and critical missing gates, prioritized by severity.
5. A staged recommendation that preserves completed work but does not bypass v0.3.10 controls.
6. A short list of explicit owner decisions required before any next implementation step.
7. Exact baseline commit, files inspected, commands/tests actually run (if any), and limitations.

Do not modify any other file. Do not make a commit unless your task environment requires it for publishing this report; if a commit is created, it must contain only this report. End with a clear status: `CROSSWALK COMPLETE`, `INCOMPLETE`, or `BLOCKED`, and explain why.
