# ATM Prototype — Read-Only Repository Reconnaissance and Implementation Plan

**Role:** Claude Code — analysis only  
**Project:** AI Team Manager (ATM)  
**Repository:** `2255845/atm`, default branch `main`  
**Status:** Discovery task only. No implementation is authorized.

## 1. Objective

Inspect the existing ATM repository and the corresponding local working copy, then prepare a concise, evidence-based proposal for the smallest useful working ATM prototype and a closed test environment.

The product goal is now a working, safely testable application — not another documentation/review cycle.

## 2. Authority and constraints

Follow the current team README and the owner's explicit decisions. In particular:

- Architecture **v0.3.10 remains the last approved architecture**.
- v0.3.11 documents are proposals/reference material only; they are not approved architecture.
- The Stage 0A process is closed and is **not authorized**. Do not start it, bootstrap it, install or configure anything for it, or run any Stage 0A script or kit component.
- The existing `ATM_STAGE_0A_KIT` is an unexecuted experimental verification kit, not an approved prototype foundation.
- No access to real client/work projects, their data, credentials, secrets, or production systems.
- No package installation, dependency update, Windows/WSL/system configuration change, service creation, privilege elevation, network change, or external service connection.
- Do not execute project code, tests, scripts, installers, bootstrap files, or binaries. This is a read-only inspection.
- Do not commit, push, create branches, edit, delete, rename, or generate files in the repository or local workspace.
- Do not inspect secret files or secret values (`.env*`, credentials, tokens, private keys, etc.). If encountered, record only the path and skip it.
- Do not infer that a capability is implemented merely because it appears in a document.
- Do not launch a new architecture-review cycle (R42 or otherwise).

If a requested inspection would violate these boundaries, skip it and explain why. Do not ask for broader access; report what could be established safely.

## 3. What to inspect

1. Confirm the repository's current branch, HEAD, working-tree status, and top-level structure using read-only Git/file-listing operations.
2. Inventory all existing application/source code, tests, build files, dependency manifests, UI assets, and documentation relevant to a prototype. Distinguish:
   - actual application code;
   - Stage 0A verification-kit code;
   - documentation/specifications;
   - generated or archived review material.
3. Read the README and team instructions, the approved v0.3.10 architecture sections relevant to orchestration, agents, task state, logging, permissions, and limits, and only the relevant v0.3.11 proposal material needed to understand the later ideas. Do not reproduce huge documents in the report.
4. Inspect the v0.3.11 implementation plan and Stage 0A kit documentation only to identify dependencies or conflicts. Do not treat either as authorization or as an implementation blueprint.
5. Check whether any genuine prototype/application code has appeared in the current local working copy that is not present in the GitHub inventory. Do not scan unrelated project directories.

Use concrete paths, filenames, and line/section references as evidence. Clearly label facts, inferences, and unknowns.

## 4. Prototype direction to evaluate

Evaluate — do not assume — a minimal prototype with these initial characteristics:

- Local desktop application; Python + PySide6 is a candidate, not a predetermined choice.
- SQLite for durable task state and an append-oriented event/audit history, subject to a brief justification.
- Local orchestrator and a simple operator UI.
- Claude and Codex **simulators/emulators first**. No real CLI integration in this first prototype.
- A dedicated disposable test workspace containing synthetic projects and synthetic task data only.
- One end-to-end demonstrable workflow: create task → assign simulated agent → record progress/events → complete or pause → preserve state → inspect result.
- Agent availability and quota handling are foundational from the first prototype, not a later UI enhancement:
  - distinguish confirmed exhaustion, suspected exhaustion, and unavailable/unknown quota data;
  - safely pause affected work, prevent new assignments to the affected agent, and persist task and event state;
  - show the agent and affected limit (e.g. short usage window or weekly quota);
  - show a reset countdown only when reset time is reliably known; otherwise state that recovery time is unknown;
  - never mark interrupted work as successful;
  - never switch to the other agent automatically. Owner authorization is required;
  - explicitly flag missing independent review and reduced assurance in single-agent mode.
- Restart recovery and a visible event history should be considered core acceptance criteria.

Identify any conflicts between this direction and v0.3.10, and any safety-critical design decisions that must be resolved before implementation. Do not silently amend the approved architecture.

## 5. Required deliverable

Return a compact report in your final response; do not create or modify files.

### A. Current-state inventory
- What real application code exists, if any?
- What is only Stage 0A kit code or documentation?
- Is there an existing usable UI, orchestrator, persistence layer, agent adapter, simulator, or test harness?
- Repository and local-working-copy status; note any limits to the inspection.

### B. Recommended minimum prototype
- The smallest useful vertical slice and its user-visible behavior.
- Suggested component boundaries and data flow.
- Proposed task states and agent states, including safe pause/recovery behavior.
- How the quota/availability rules above are represented and enforced.
- What should deliberately be excluded from prototype v1.

### C. Closed test environment
- How to keep it separate from real projects and real agent credentials.
- Synthetic fixtures and simulator behavior needed to demonstrate normal completion, quota exhaustion, unknown reset time, interruption, restart recovery, and owner-approved single-agent continuation.
- How to prove that no real project or external agent is touched.

### D. Technology and implementation sequence
- Assess Python/PySide6 + SQLite against reasonable alternatives only where that changes the decision.
- List dependencies, but do not install them.
- Give small, independently testable implementation increments, each with a clear acceptance criterion.
- Identify which steps can be implemented without changing Windows/WSL configuration.

### E. Risks and owner decisions
- List only material blockers or decisions that genuinely require the owner.
- Separate mandatory safety decisions from reversible implementation choices.
- Identify any v0.10 requirements that cannot be safely represented in the proposed prototype without an explicit decision.

### F. Recommendation
End with one recommended first implementation increment and its acceptance criteria. Do not begin that implementation.

## 6. Report discipline

- Be concise and concrete; avoid rewriting the architecture.
- Support claims with exact paths and section/line references where practical.
- Distinguish **verified**, **inferred**, and **unknown/not inspected**.
- Do not claim runtime safety, successful isolation, or working quota detection: no code is to be executed and the prototype does not yet exist.
- Do not propose Stage 0A as a prerequisite or route around its closed status.
- Do not make changes. Stop after presenting the report and wait for the owner's next instruction.
