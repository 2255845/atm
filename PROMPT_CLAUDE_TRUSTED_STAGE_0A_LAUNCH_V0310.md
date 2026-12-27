# Claude Task: Design a v0.3.10-Compliant Trusted Stage 0A Launch and Evidence Architecture

## Task type
Read-only architecture analysis and proposal. This is NOT implementation, NOT a Stage 0A plan approval, and NOT authorization to execute any operation.

## Authoritative baseline
- Repository: `2255845/atm`
- Target branch for this task: `design/step0a-trusted-launch-v0310`
- Baseline commit: `90727fdbfe733ed104773ba6713a6b16731696b6`
- Governing architecture: `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md` (owner-approved 25.12.2026).
- Current owner decisions and clarifications: `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` (owner-approved 27.12.2026), plus the canonical root `README.md`.
- Current status: `AI_TEAM_MANAGER_SECTION_STATUS.md`.
- Relevant planning/evidence sources include `ATM_STAGE_0A_EXECUTION_PLAN.md`, `ATM_STAGE_0A_KIT/README.md`, and the v0.3.11 proposal. These are comparison material only where not approved.
- Prior analysis: `audit/step0a-v0310-basis/STAGE_0A_V0310_BASIS_OPTIONS.md`.

Read the complete relevant sections and exact referenced decision records before drawing conclusions. Respect the repository's canonical root README. Do not read `_AI_TEAM` if prohibited by the current instructions.

## Objective
Prepare a narrowly scoped architecture proposal that answers:

**Can a trusted, owner-controlled mechanism launch the approved Stage 0A checks and independently establish their evidence/results while remaining within v0.3.10? If not, identify exactly which requirements cannot be satisfied without an explicit architecture change.**

The proposal must be based on v0.3.10 itself, not silently import v0.3.11 or the frozen execution plan's additional controls.

## Mandatory prior decisions
1. The owner rejected manual command entry by the owner as the operating model for Stage 0A. Do NOT present manual command entry as an available default option or ask the owner to reconsider it. If no compliant automated mechanism is feasible, report a blocker rather than reverting to manual commands.
2. Stage 0A is closed and frozen. No part of it may be started, resumed, or treated as authorized by this task.
3. The 27.12.2026 owner-approved root README and synchronized policy documents are already approved. Do NOT reopen README approval or ask for it again. If v0.3.10 §1.5 contains an obsolete path/hash, describe the exact narrow documentation reconciliation needed; do not modify it.
4. v0.3.11 is an unapproved proposal. Its technical mechanisms, trust model, controller/registrar design, and additional restrictions are not approved merely because they appear there.
5. The prototype is a technical experiment, not an implementation of v0.3.10. Reuse its ideas only as evidence/options, never as proof of architectural compliance.
6. No real CLI, provider account, credentials, API key, production project, or external spend is authorized.

## Required analysis

### A. Establish the exact v0.3.10 contract
Create a traceability matrix for all v0.3.10 requirements relevant to:
- owner authorization and the boundary between owner decision, controller, executor, and evidence registrar;
- privileged/root operations and who may request, authorize, execute, observe, and record them;
- isolation boundaries and separation of duties;
- trusted launch, integrity of bootstrap/code/configuration, and protection against self-attesting test kits;
- positive controls and negative controls;
- independent evidence capture, provenance, timestamps, hashes, event ordering, interruption/recovery, and final verdict;
- fail-closed behavior, unknown/ambiguous outcomes, stop conditions, and dependency gates;
- any Stage 0A scope or prerequisites explicitly defined in architecture §17 and its linked sections.

For each requirement record:
- exact section/clause in v0.3.10;
- normative strength/status ([В], [Р], [?], etc.);
- whether it is mandatory for Stage 0A or only a later-stage requirement;
- whether the frozen plan preserves, strengthens, changes, or conflicts with it;
- what concrete design property and evidence would satisfy the v0.3.10 requirement.

Do not assume the frozen plan's 20 logical checks, 21 command launches, or all of its prerequisites are identical to the architecture's normative scope. Resolve each against the actual architecture text.

### B. Design the smallest compliant trust and launch model
Provide a component and trust-boundary design for a mechanism that does not require the owner to type operational commands.

At minimum distinguish:
- owner decision/approval interface;
- trusted authorization record and its authenticity/integrity;
- policy/preflight verifier;
- privileged action executor;
- test subject and isolated environment;
- independent evidence collector/registrar;
- verdict derivation and audit journal;
- stop/recovery path.

For each component specify:
- identity and privilege level;
- what it can read/write/execute;
- what it cannot do;
- which other component authenticates or verifies it;
- how it prevents self-authorization, self-attestation, replay, substitution, and privilege escalation;
- behavior on crashes, partial execution, lost acknowledgements, clock changes, stale state, and unknown outcomes.

Do not assume a GUI button alone proves owner authorization. Explain how the owner decision is bound cryptographically or by another defensible mechanism to the exact action, scope, environment, artifact hashes, expiry, and one-time use. If the existing architecture does not specify enough to implement this securely, mark the gap explicitly instead of inventing an approved rule.

Do not assume a separate account, service, container, WSL distribution, or process automatically provides isolation. State the actual OS-enforced boundary and residual access available under the identity.

### C. Resolve the known technical blockers without weakening controls
Analyze each item separately, grounding it in v0.3.10 first:

1. T13: inability to constrain root in the proposed control environment.
2. T14: missing equivalent positive controls for real services and parts of checks 0.2/0.4.
3. The three systemd properties in 0.10A:
   - `NoNewPrivileges`
   - `KeyringMode`
   - `SystemCallArchitectures`
4. The owner decision Б concerning a Windows listener/firewall change and check 0.7.
5. Orchestrator network isolation (C5): establish whether it is a Stage 0A prerequisite, a later-stage gate, or a genuine dependency of a particular Stage 0A check.

For each, state:
- whether the blocker is present in v0.3.10 itself, introduced by the frozen plan, introduced by v0.3.11, or caused by an owner decision;
- no more than two technically plausible options;
- security properties gained/lost and residual risks;
- whether the option preserves v0.3.10 or requires an explicit owner-approved architecture amendment;
- exact evidence needed to establish PASS, FAIL, or AMBIGUOUS.

Do not recommend weakening an existing security control merely to make a test pass. Do not treat a property listing or config-file hash as proof that a security control actually works.

### D. Reconcile decisions and open questions
Produce a table separating:
- already decided owner matters (including the rejected manual command-entry model, decision Б, prior D1–D4 directions, T1-V, T11, T12, and the 27 Dec policy decision);
- decisions that are genuinely still open;
- technical questions that can be resolved by design/research without asking the owner;
- questions that require an explicit owner decision because they change a normative requirement, risk acceptance, privilege boundary, or architecture.

Do not re-ask settled questions. In particular do not reopen the README approval or the rejected manual-command model.

### E. Deliver a decision-ready proposal
Conclude with:
1. the smallest viable architecture-compliant design, if one exists;
2. a list of precise v0.3.10 gaps that prevent a compliant design, if any;
3. a minimal proposed amendment set, only where unavoidable, with exact sections affected and why;
4. at most two viable next-step options;
5. the single smallest owner decision needed next, if any;
6. an explicit statement of what remains prohibited.

## Evidence and quality requirements
- Cite exact file paths, section numbers, table rows, and line/heading references wherever possible.
- Quote only short fragments; distinguish direct text from interpretation.
- Verify every claim against the source, not against prior summaries alone.
- Maintain a provenance column: v0.3.10 / owner decision / frozen plan / v0.3.11 proposal / prototype / technical inference.
- Clearly label assumptions and unknowns.
- Include a threat model and residual-risk register.
- Include failure-state tables for authorization, launch, execution, evidence capture, verdict, and recovery.
- Include a requirements-to-design traceability matrix.
- Do not claim a mechanism is secure merely because it is theoretically possible; identify the OS primitives and independent checks required, and flag anything that cannot be validated from repository evidence.

## Strict prohibitions
- No source-code, configuration, policy, architecture, status, README, or register modifications.
- Do not modify the frozen Stage 0A plan or kit.
- Do not run Stage 0A, Stage 0B, any test, script, command, shell, CLI, installer, probe, or environment check.
- Do not invoke Claude Code/Codex CLI or any real agent/provider account.
- Do not access production projects, credentials, secrets, API keys, or spend.
- Do not install packages, change Windows/WSL/systemd/firewall/network settings, create users/services/distributions, or alter any host environment.
- Do not commit, push, create a PR, merge, or deploy.
- Do not claim that any design is implemented, tested, approved, or authorized.
- Do not invent owner approvals or infer permissions from this task.

## Output
Prepare one Markdown report locally, in English, named:

`V0310_TRUSTED_STAGE_0A_LAUNCH_ARCHITECTURE_PROPOSAL.md`

The report must be self-contained and include a concise executive summary, the required matrices/tables, exact source references, open decisions, and a final status of exactly one of:
- `DESIGN PROPOSAL COMPLETE`
- `DESIGN PROPOSAL BLOCKED`

Do not publish the report or create any repository commit. Return the complete report text or attach the local report file, and state the exact baseline SHA used. If any source cannot be accessed or a conclusion cannot be verified, identify the gap and use `DESIGN PROPOSAL BLOCKED`.

This task is analysis only. A later owner decision is required before any architecture edit, implementation, Stage 0A activity, installation, real-agent launch, or environmental change.
