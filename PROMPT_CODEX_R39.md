# PROMPT_CODEX_R39.md

You are Codex acting as the independent, read-only reviewer for ATM. Review Claude Code's R38 documentary changes on `main` in repository `2255845/atm`.

## Objective

This is the final planned review of the current v0.3.11 documentary iteration. Do not turn this into another open-ended design cycle. Determine whether R38 materially resolves the R37 blockers, identify only genuine remaining blockers, and recommend one of:
- stop documentary iteration and proceed to a narrowly scoped feasibility assessment;
- make one specifically bounded documentary correction (only if essential to prevent a material safety/authority defect);
- stop/rethink v0.3.11 because a required property is not credibly achievable under the stated constraints.

Do not demand perfection or add speculative requirements. Distinguish safety-critical defects from desirable hardening and editorial issues.

## Read-only scope

Read the R38 report and current versions of:
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- `ATM_STAGE_0A_EXECUTION_PLAN.md`
- `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- `ATM_DOCUMENT_REGISTER.md`
- `ATM_DOCUMENT_REGISTER.sha256`
- relevant R37 report and prompt, and R38 prompt if available.

Check README and approved v0.3.10 only to confirm they remain unchanged. Do not modify any existing file. The sole permitted write is a new report `r39.md` at repository root on branch `main`.

Do not run code, tests, builds, scripts, CLI agents, WSL, systemd, bootstrap, K10/NK, or any environment/host/network/account/package/ACL/firewall operation. Do not inspect secrets or any `.env` file. Do not transfer project files, commit project code, merge, or deploy. Do not initiate Stage 0A or implementation.

## Review focus

1. **R38 report accuracy and provenance**
   - Check the claimed disposition of R37 findings 37-01 through 37-22.
   - Confirm T11/T12 are the only newly accepted owner decisions; T13/T14 remain OPEN; T15/T16 remain undecided.
   - Preserve the unresolved R32 provenance discrepancy; do not infer who authored it.
   - Verify register and sidecar consistency. Recompute exact UTF-8 SHA-256 where feasible; distinguish content SHA-256 from Git blob SHA. Mark anything not independently verified.

2. **Safety-critical documentary corrections**
   - PAIR pre-launch reservation vs append-only results; backward-only references and immutable evidence.
   - Proven-violation precedence: a proven violation must not be downgraded by unrelated malformed/foreign evidence.
   - Independent controls, UNK/AMBIGUOUS behavior, T13/T14 and hard blocks for 0.2–0.5.
   - VHDX/ext4 parsing profiles, unsupported/dirty/unknown structures and expected deltas.
   - Reboot handover and the point at which PART_OK or a subsequent pair can become eligible.
   - Observation continuity through marker k and CONFIRMED, including READY, export, later VOID and use.
   - Terminal/recovery transitions, HALT/START, repeated interruptions and outcome-specific durable boundaries.
   - Persistence of FAIL/STOP/VOID/project blocks across history loss. Be explicit that a manually maintained owner register cannot prove completeness and that an unrecorded prohibition may disappear.
   - Cleanup/reference authority and cross-document gate consistency.

3. **Practicality and proportionality**
   - Identify which remaining issues genuinely prevent any safe feasibility work, which prevent only particular tests (especially 0.2–0.5), and which are later-stage concerns.
   - Do not treat documentary completeness as evidence of runtime feasibility.
   - Assess whether the proposed trust model depends on unavailable or unapproved capabilities (for example, enforceable root confinement or a reliable independent event source).
   - Recommend the smallest safe next step that can produce new evidence, without authorizing it. If no bounded experiment is safe or meaningful, explain why.
   - State plainly whether continued document-only cycles are likely to produce meaningful progress or are now diminishing returns.

## Required report

Create only `r39.md`. Include:
- verdict: APPROVED / APPROVED WITH NOTES / CHANGES REQUIRED / REJECTED;
- a concise executive conclusion;
- a table of material findings with severity, exact file/section, evidence, practical consequence, and whether it blocks all feasibility work or only a specific later stage;
- R37 finding disposition;
- owner decision status T11–T16;
- a gate matrix for 0.1, 0.2–0.5, later checks, Stage 0A and implementation;
- what is and is not independently hash-verified;
- explicit runtime NOT VERIFIED status;
- a recommendation on whether to stop document iteration and move to bounded feasibility assessment, or whether one narrowly defined correction is essential.

A documentary correction is not a runtime verification. Do not claim that any security mechanism works unless it has actually been tested (which is outside this task).

## Authorization boundary

The review and report do not approve v0.3.11, authorize Stage 0A, implementation, tests, environment changes, account/ACL/network changes, transfer, commit of project code, merge, or deployment. v0.3.10 remains the active approved architecture unless the owner separately decides otherwise.

After publishing `r39.md`, reply in chat only:
`ГОТОВО — R39`

If publication fails, report the concise factual error.