# Task: Draft the narrow v0.3.10 amendment AM1–AM5

## Authority and baseline
Repository: 2255845/atm
Branch: design/v0310-am1-am5-amendment
Base: main at 90727fdbfe733ed104773ba6713a6b16731696b6
Authoritative architecture: `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`, owner-approved 25.12.2026.
Also read `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, root `README.md`, current section status, and the trusted Stage 0A launch proposal:
https://github.com/2255845/atm/blob/design/step0a-trusted-launch-v0310/V0310_TRUSTED_STAGE_0A_LAUNCH_ARCHITECTURE_PROPOSAL.md

The trusted-launch proposal is analysis only, not approved architecture. v0.3.11 is unapproved and may be used only as comparative context. Prototype Steps 1–3 are experiments, not implementation of v0.3.10.

## Objective
Prepare a **document-only draft** of the smallest precise amendment to v0.3.10 covering exactly AM1–AM5 identified in section 9.3 of the trusted-launch proposal:

- AM1 — temporary Stage 0A trust zone and explicit treatment of Windows agents as untrusted; describe the user-account boundary and its limits.
- AM2 — narrowly scoped temporary accounts, only for Stage 0A.
- AM3 — a tightly bounded exception to the owner-personally-performs-root-actions rule, if and only if needed for preparing/installing the approved environment in named disposable Stage 0A test distributions after separate owner permission. The working ATM remains under the existing rule.
- AM4 — Stage 0A launch protocol: fixed executor, recorder, one-time owner authorization, exact action/scope binding, evidence, verdict, interruption/unknown outcome, recovery and stop rules.
- AM5 — state whether account-dependent results must be repeated for the working ATM, and define the narrow scope and rationale.

Do not expand the amendment beyond these five items. Do not silently include unrelated changes to 0.7, 0.10/0.10A, T14, decision Б, C5, Stage 0Б, Stage 1, product Trust Ledger, or v0.3.11.

## Required deliverable
Create `V0310_AM1_AM5_AMENDMENT_DRAFT.md` in this branch and publish it directly to GitHub when complete. Automatic publication of this report is explicitly authorized; do not ask for a separate publication instruction.

The draft must be usable as an actual proposed patch to the architecture, not just recommendations. Include:
1. Scope, status, provenance labels, and explicit statement that this is unapproved.
2. Exact insertion/replacement locations in v0.3.10.
3. Proposed Russian-language normative text for each AM1–AM5, with precise MUST/MUST NOT-equivalent wording in Russian.
4. Any necessary definitions, account/identity matrix, read/write/execute boundaries, authorization record fields, lifecycle and state transitions.
5. Threat model and residual risks, especially administrator compromise, same-account process substitution, Windows/WSL trust boundary, kernel/shared-resource limits, recorder integrity, replay, stale state, clock changes, crashes and lost acknowledgements.
6. Evidence criteria for PASS / FAIL / AMBIGUOUS. Unknown, incomplete, conflicting or unverifiable outcomes must fail closed and never become PASS.
7. A compact traceability table mapping every proposed clause to v0.3.10 requirements C1–C27 / gaps G1–G5 as applicable, and identifying any conflict with existing [В] decisions.
8. A minimal change summary and a list of issues deliberately left outside AM1–AM5.
9. A decision-ready owner approval checklist. Do not make decisions on the owner's behalf.

## Design constraints
- Preserve the rejection of manual command entry by the owner. Do not reopen or offer it as an option.
- Stage 0A remains CLOSED/FROZEN. This task does not authorize planning execution, preparing tools, running checks, creating accounts, distributions, services, folders, or changing the machine.
- Do not interpret the design as permission to use root, install packages, create users, configure Windows/WSL, alter firewall/listeners, or perform any test.
- No real Claude Code or Codex CLI launches, provider accounts, API keys, production projects/data, or external spending.
- No weakening of existing security requirements to achieve a PASS.
- Do not assume that a separate account, process, folder, WSL distribution, service, VM, or hash automatically creates a sufficient boundary. Explain what is enforced and what remains an assumption.
- Do not treat an owner click alone as proof of authorization. Explain authentication, exact scope binding, one-time use, anti-replay, expiry/boot binding and journal integrity.
- Do not allow executor to authoritatively attest its own result. Recorder must treat executor output as untrusted data; specify independent corroboration and what happens if unavailable.
- The amendment may propose a bounded exception to the current root rule only for disposable Stage 0A test distributions. It must not grant general sudo/admin rights to the orchestrator, agents, working ATM or project.
- Preserve the existing owner decision hierarchy and 27.12.2026 policy decisions. Do not reopen the root README approval or ask to approve it again.
- Do not modify the architecture, README, status, register, policies, plans, kit, source code, configuration or any existing file. Only add the prompt and the requested draft report to this task branch.

## Method and honesty
- Read the exact current source text and cite section numbers and line numbers where available.
- Distinguish source facts, owner decisions, technical inferences, and unresolved assumptions.
- No shell commands, Git commands, CLI probes, tests, installs, environment checks, or external system changes.
- Do not claim that WSL behavior, account isolation, privilege boundaries or any other mechanism was tested.
- If any critical requirement cannot be drafted safely from available evidence, publish a report marked `DRAFT BLOCKED` and explain the blocker rather than inventing a solution.
- Report any deviation from this task accurately.

## Git publication rules
- Commit only the new report file to the already specified branch. Do not create a PR, merge, or touch main.
- The prompt file is already published on this branch. No other files may be added.
- After publishing, report the exact report URL, commit SHA, base SHA, changed-file list and status.
- A Git commit for this report is allowed by the explicit task and automatic-report-publication policy. No other commit or publication is authorized.

## Required final status
Use exactly one:
- `DRAFT COMPLETE — OWNER DECISION REQUIRED`
- `DRAFT BLOCKED`

A completed draft is not approval of the amendment, implementation, Stage 0A, installations, account creation, environment changes or real-agent launches.
