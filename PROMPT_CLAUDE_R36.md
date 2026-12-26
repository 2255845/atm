# PROMPT_CLAUDE_R36.md

## Role
You are Claude Code, the designated documentary editor. ChatGPT coordinates the work; Codex remains the independent read-only reviewer. The owner alone grants permissions.

## Repository and baseline
- Repository: `2255845/atm`
- Branch: `main`
- Start from current `main`; verify the exact current versions before editing.
- R35 review: `r35.md`
- R35 task: `PROMPT_CODEX_R35.md`
- Proposal: `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- Implementation plan: `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- Stage 0A plan: `ATM_STAGE_0A_EXECUTION_PLAN.md`
- Changelog: `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- Register and sidecar: `ATM_DOCUMENT_REGISTER.md`, `ATM_DOCUMENT_REGISTER.sha256`
- Normative baseline: `README.md`, approved `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`
- Historical context only as needed: `r34.md`, `r33.md`, `r30.md`, and their task prompts.

## Mission
Perform one narrowly scoped documentary correction cycle addressing R35. Do not redesign the project or reopen findings R35 marked fixed unless a direct contradiction requires it. Preserve all stricter safety restrictions. If a defect cannot be resolved without an owner decision, new capability, or technical evidence, leave it explicitly blocked; do not invent a solution or silently relax a gate.

### Required corrections

1. **High — prohibition persistence after history loss**
   - Define a fail-closed mechanism so a prior FAIL, STOP, VOID, project block, or unresolved prohibition cannot silently disappear when either/both histories are truncated, rolled back, unavailable, or inconsistent.
   - Define the minimum independently retained state, its binding to project/scope/epoch, how it is checked before any new series, pair:open, permit, auxiliary control, or other action, and what happens if the state cannot be verified.
   - Do not assume a fresh test clears the earlier cause.
   - If durable preservation cannot be guaranteed by the documentary design, require explicit owner risk resolution identifying the unknown prohibition and affected scope; ordinary continuation consent is insufficient. Do not decide this risk for the owner.

2. **High — pair evidence and predecessor chain**
   - Make every pair slot, control slot, launch, evidence object, predecessor seal, comparison, and verdict form one unambiguous end-to-end chain.
   - A probe must reference a control seal that already exists; correct any impossible forward reference or circular dependency.
   - Specify exact record/hash dependencies and ordering for primary and auxiliary slots, including retries, missing evidence, interrupted writes, and cross-pair rejection.
   - No verdict may be accepted if any required predecessor or evidence binding is absent, mutable, ambiguous, or from another pair.

3. **High — independent-control limits**
   - Preserve the explicit limit that controls bracketing an entire run do not prove availability at the exact instant of the probe.
   - Define case-specific UNK/AMBIGUOUS outcomes wherever the claimed property requires same-instance or simultaneous observation.
   - Keep 0.2–0.5 closed wherever any required independent control is unavailable. Do not let T13/T14 or a future conditional outcome imply current permission.
   - Resolve the 0.1 control-profile inconsistency: specify a distinct, bounded comparison profile for each control copy versus REF-CTL and its paired primary run, without ignoring material environmental differences. Define neighbor state and phase requirements for 0.1-a/b/g and distinguish external controls, self-controls, and reboot evidence. If equivalence cannot be established, 0.1 remains blocked/UNK.

4. **High — disk parser profile and expected deltas**
   - Define explicit supported VHDX layout/metadata and ext4 feature profiles, including version/feature allowlists and required metadata consistency checks.
   - Reject malformed, unsupported, conflicting, ambiguous, unexplained, or out-of-range structures fail-closed.
   - Pin exact expected per-slot deltas and permitted system-file changes before execution/verdict; no deferred or inferred allowlist.
   - State clearly that snapshots establish only observed snapshot state, not behavior between snapshots.

5. **High — reboot handover and inventory**
   - Resolve the circular/contradictory NK-S inventory path during boot:resume, the R17 authorization model, and the new-session/history-break rule.
   - Specify exactly where inventory occurs, its authorization, evidence binding, and the single-use handover exception (if any).
   - Preserve the immediate owner confirmation at the actual reboot; do not make PART_OK or any permit usable until the entire handover is verified.
   - If the handover cannot be proven, invalidate the attempt and require the defined fresh-start path.

6. **High — observation boundary after marker m**
   - Define how observation remains continuous after marker m through BOUND and any later export, audit, or use of the verdict.
   - An executor event or loss in the m-to-BOUND interval must prevent BOUND; a later-discovered event/VOID must invalidate affected results and downstream eligibility.
   - Define behavior when there is no next INTENT, when the final verdict is already sealed, and when export/use is delayed. No consumer may rely on a stale historical SEALED/BOUND without checking current invalidations and store heads.

7. **High — terminal state and recovery grammar**
   - Reconcile the outcome table, BOUND requirements, and recovery-prefix grammar for every outcome: success, FAIL, AMBIGUOUS, CANCELLED, LOST, NOT_STARTED, VOID, and interrupted recovery.
   - Explicitly resolve the contradiction where one rule requires BOUND for FAIL/AMBIGUOUS but another says BOUND is success-only.
   - Include REJECTED, REVOKED, EXPIRED, PERMIT_CLOSED, SAFE, LOST, CLOSED, SEALED, BOUND, and VOID in admissible transitions where applicable.
   - Define exact continuations for a second interruption after SAFE/LOST, a late VOID after BOUND, and loss during recovery. A surviving prohibition must dominate every success path.
   - Separate failure before a durable seal from failure after it. Unknown prefixes or inconsistent stores must enter RECOVERY/STOP, never infer success.

8. **High — complete audit boundary**
   - Update T6-B/export so an audit includes current verified heads of both stores, required SEALED and BOUND records, subsequent VOID/prohibitions, and a fresh owner-confirmed boundary.
   - A historical slice ending at SEALED alone must not establish current eligibility.

9. **High — gate synchronization**
   - Synchronize the operative gates in proposal §19.8, implementation plan A.2/A.5, and Stage 0A plan §§5–7.
   - Hard-block pair:open, controls, permits, and all downstream actions for 0.2–0.5 until every required owner decision and independent control is actually satisfied.
   - Clarify whether the artificial-data branch can be considered after 0.1 or must wait; until unambiguously decided by the existing owner decision, apply the stricter restriction.
   - Ensure T13/T14 are prerequisites where applicable and do not imply that either decision alone establishes the missing evidence.

10. **Medium — cleanup authority and reference selection**
    - Align proposal, implementation plan, and Stage 0A plan for each cleanup object, exact reference selection, responsible actor, separate owner approval, retry, and retained evidence.
    - Never reset a failed work disk using a different or merely available reference. Preserve evidence and deny ambiguous reference selection.

## Scope and constraints
- Documentary/static work only. Edit only the proposal, implementation plan, Stage 0A plan, changelog, register and checksum sidecar, plus create the report `r36.md`.
- Do not modify `README.md`, approved v0.3.10, source code, scripts, tests, K10/NK implementation, prior reports/prompts, backups, or unrelated files.
- Do not run builds, tests, scripts, CLI agents, WSL, systemd, bootstrap, K10, NK, or any environment/runtime action.
- Do not install/update/remove packages, create accounts/distributions, change ACLs, firewall, network, host settings, or permissions.
- Do not read secrets, credentials, tokens, `.env` files, or unrelated private data.
- No project transfer, local commit, push of project code, merge, or deployment. The only repository publication is the permitted documentary file changes and report on `main`.
- Do not perform owner decisions T13/T14, history-loss risk acceptance, R32 provenance resolution, or any other unresolved owner decision. Record them as open and preserve the stricter block.
- Do not claim runtime verification. Every mechanism remains NOT VERIFIED until separately authorized and tested.
- Minimize scope and token use: inspect only relevant sections and their direct dependencies; do not reread the entire repository unnecessarily.

## Consistency and evidence requirements
- Use one normative transition model; eliminate contradictory duplicates or explicitly identify precedence.
- Update every dependent document and gate affected by a correction. Keep revision numbers, changelog, register, and sidecar consistent.
- Preserve the active status: v0.3.10 remains approved/active; v0.3.11 remains an unapproved proposal; Stage 0A remains closed and unauthorized.
- Recompute SHA-256 over exact UTF-8 file bytes (including final newline) for every changed document and report; update register entries and sidecar accordingly. Distinguish content SHA-256 from Git blob SHA.
- Verify README and v0.3.10 are unchanged.
- Do not claim a finding is fixed if the design still depends on an unavailable owner decision or unverified capability. Mark it blocked/partially fixed and explain why.
- The report must map every R35 finding to: fixed in documents / partially fixed / blocked; exact sections; evidence; remaining owner decisions; runtime NOT VERIFIED items; and any new defects discovered.
- Report must state explicitly that this task authorizes no implementation, Stage 0A, environment change, test, transfer, project-code commit, merge, or deployment.

## Deliverables
1. Updated documents within the allowed scope.
2. A concise but complete `r36.md` report with verdict-style status for each R35 finding, hashes, register state, and precise residual blockers.
3. Publish the report and document updates to `main` only after all cross-document consistency and checksum checks pass.

In chat, reply only: `ГОТОВО — R36`.
If publication fails, do not claim completion; report only the concise publication error.
