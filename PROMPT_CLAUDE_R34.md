# PROMPT_CLAUDE_R34.md
# ATM — resolve R33 documentary findings in the v0.3.11 proposal

Work as the implementation-plan/document editor for this task. Read the team rules first, then only the sources listed below. Keep the work narrowly scoped and conserve tokens.

## 1. Objective
Resolve the actionable findings in Codex R33 in the v0.3.11 proposal and its dependent implementation and Stage 0A plans. This is a documentary/design correction only. Do not claim that design corrections establish runtime safety.

Primary sources:
- `r33.md`
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- `ATM_STAGE_0A_EXECUTION_PLAN.md`
- `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- `ATM_DOCUMENT_REGISTER.md` and `.sha256`
- `r32.md`, `PROMPT_CLAUDE_R32.md`
- Relevant sections only of approved `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md` and `README.md`

## 2. Required corrections
Address every open High finding and each Medium/Low discrepancy explicitly identified in R33, including:
- H1: create and seal the complete pair manifest before any T11 pre-control; reserve both primary launch slots and ordered auxiliary control slots; bind each control to its exact pair, case, source, subject, object, method, neighbor state and phase; reject duplicates, substitutions, retries and cross-pair references.
- H2: provide a complete case-by-case independent-control schedule for every required role, service, object, method, neighbor state and phase. Specify how controls bracket individual probes without silently changing a single required launch. Where equivalent control cannot be performed or evidenced, require UNK/AMBIGUOUS and block PASS. Reconcile 0.1 registration coverage, 0.2 UID transition, 0.3 actor attribution, 0.4 service equivalence and 0.5 mutable-object starting states.
- H3: define bounded supported-format parsing and exact per-case expected deltas for content and metadata (ownership, permissions, links, file types and other supported attributes). Any unexplained or unsupported change must fail closed as UNK; do not imply that a snapshot proves behavior between snapshots.
- H4: define an explicit, evidence-bound handover across the planned reboot between 0.1 pairs. Distinguish planned reboot from an observation gap; define the inclusive final event boundary through durable sealing and event-delivery completeness. A broken/unreadable interval or late event must invalidate the seal and dependent results.
- H5: define one unambiguous terminal ordering for CANCEL, QUIET/SAFE, STOP evidence, PERMIT_CLOSED and SEALED, including crash/restart behavior. Align the implementation and Stage 0A plans.
- H6 and R30 defect 3: define exact admissible recovery prefixes by operation type, including interruption before the first reference exists, absent/incomplete/invalid references, administrative actions and executor actions. Unknown tails, missing references, broken observation intervals or incomplete cross-store prohibitions must remain fail-closed; no stale PASS may be revived.
- R30 defects 1–2: preserve read-only comparison subjects and define a provable inclusive QUIET-to-SEALED boundary with late-event invalidation.
- T11: retain the owner's narrow scope exactly. Do not broaden root access. Address R33's concern that the distribution owner can technically request root: specify enforceable confinement and a one-use authorization bound to exact program, interpreter, input, target, case/phase and pair. If enforcement cannot be demonstrated from the proposed architecture without an unapproved capability or host change, explicitly keep the relevant control unavailable and the gate blocked; do not pretend policy/review alone enforces it.
- T12: preserve exact path and subject restrictions; retain v0.3.10's "needed files" qualification for other roles; define denial for unlisted operations.
- Stage 0A: synchronize all control schedules, R18 scope (only each individual T11 control), dependencies, reboot, recovery and stop/seal logic. Resolve R33's listed R18/R14 and other plan discrepancies without changing already-approved owner decisions.
- Provenance: do not guess who actually executed R32. Preserve the evidence exactly: the R32 task filename/content assigns Claude Code, while the R32 report/register state Codex performed the editorial work. Record this as unresolved provenance/assignment discrepancy; do not rewrite history or claim independent review of R32. Future work in this task is assigned to Claude Code and must be independently reviewed by Codex.

For each R33 finding, record one of: fixed in documents, remains blocked by design, or cannot be resolved without a new owner decision. Give exact section references. Do not weaken any approved baseline rule or owner decision to obtain a PASS.

## 3. Scope and safety boundaries
- Documentary/static work only.
- Do not run code, scripts, tests, builds, CLI tools, WSL, systemd, bootstrap, K10, NK or agents.
- Do not install packages, create accounts/distributions, change ACLs, firewall, network, host or system settings.
- Do not access secrets or read any .env/credential files.
- Do not start Stage 0A, implement the architecture, transfer files into a project, commit project code, merge or deploy.
- Do not modify `README.md` or the approved v0.3.10 architecture.
- Do not alter owner decisions T1-V, T10, T11, T12 or any other approved decision. If a safe resolution requires changing one, leave the gate blocked and identify the precise owner decision needed.
- Preserve v0.3.10 as the active architecture and v0.3.11 as an unapproved proposal.

## 4. Deliverables
Update only the minimum necessary documentary files among:
1. `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
2. `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
3. `ATM_STAGE_0A_EXECUTION_PLAN.md)
4. `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md)
5. `ATM_DOCUMENT_REGISTER.md` and its SHA-256 sidecar
6. New report `r34.md)

Do not edit historical reports or prompts. In `r34.md`, provide a finding-by-finding disposition table for all R33 findings, exact changed sections, unresolved blockers, owner decisions required (if any), and explicit NOT VERIFIED runtime limitations. State that the task was documentary/static only.

Recompute SHA-256 for every registered file changed or added, update the register state and sidecar consistently, and verify the resulting hashes. Do not claim hash verification unless actually performed.

## 5. GitHub publication and response
Publish the authorized documentary changes and `r34.md` to repository `2255845/atm`, branch `main`, using the available GitHub workflow. Do not modify unrelated files. No project-code commit, merge or deploy.

After successful publication, reply in chat only:
`ГОТОВО — R34`

If publication fails, report the failure briefly and do not claim completion.
