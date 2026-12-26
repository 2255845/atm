# PROMPT_CODEX_R35.md

## Role
You are Codex, the independent read-only reviewer. Review Claude Code's R34 documentary changes. Do not implement or edit project documents.

## Repository and baseline
- Repository: `2255845/atm`
- Branch: `main`
- Review the current files on `main`, not stale local copies.
- R34 report: `r34.md`
- R34 task: `PROMPT_CLAUDE_R34.md`
- Main proposal: `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- Implementation plan: `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- Stage 0A plan: `ATM_STAGE_0A_EXECUTION_PLAN.md`
- Changelog: `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- Register and checksum: `ATM_DOCUMENT_REGISTER.md`, `ATM_DOCUMENT_REGISTER.sha256`
- Historical context: `r33.md`, `PROMPT_CODEX_R33.md`, `r30.md`, `r31.md`, `r32.md`, `PROMPT_CLAUDE_R32.md`
- Normative baseline: `README.md`, approved architecture v0.3.10 and its applicable decisions.
- R34 explicitly reports that v0.3.10 remains active, v0.3.11 is unapproved, Stage 0A is closed, and no runtime tests were performed.

## Mission
Produce an independent, evidence-based verdict on whether R34 actually resolves the R33 findings at the documentary/design level, whether the proposal and dependent plans are internally consistent, and whether any new or residual blockers remain. Do not accept R34's self-assessment without checking the underlying text.

Review at minimum:

1. **R33 H1 — pair integrity**
   - Is the complete ordered pair manifest sealed and bound before any pre-control, disk replacement, or launch?
   - Are launch slots, pair identity, evidence, controls, case keys, phase, neighbor state, and predecessor seals unambiguously bound?
   - Are substitution, duplication, retry, missing slot, cross-pair references, and partial outcomes rejected fail-closed?
   - Check the actual state transitions and journal rules, not only descriptive prose.

2. **R33 H2 — independent-control coverage**
   - Is there a complete, auditable case-by-case matrix for every required property, source, subject, object, method, neighbor state, and phase?
   - Are controls genuinely independent and capable of proving the stated property?
   - Are impossible or unavailable controls explicitly UNK/AMBIGUOUS and do they block PASS and downstream stages?
   - Check the R34 admission that 0.2–0.5 remain closed and identify whether this is safely represented throughout all documents.

3. **R33 H3 — untrusted disk parsing and change attribution**
   - Are supported VHDX/ext4 structures precisely bounded, with unsupported, malformed, ambiguous, or unexplained metadata failing closed?
   - Are exact expected deltas specified and independently verifiable?
   - Does the design avoid claiming that snapshots prove behavior between snapshots?

4. **R33 H4 — observation continuity and reboot**
   - Is the 0.1 reboot handover evidence-bound and tied to the same attempt, pair, epoch, reference, and environment?
   - Is the observation interval continuous through the final durable seal?
   - Are missing, delayed, unreadable, reordered, or post-boundary events handled safely?
   - Is there a real specified source capable of providing the required Windows event evidence, or is 0.1 correctly blocked pending one?

5. **R33 H5 — terminal ordering and races**
   - Check CANCEL, QUIET/SAFE, STOP evidence, PERMIT_CLOSED, SEALED, crash/restart and concurrent operations.
   - Determine whether there is a single unambiguous linearization/order rule and whether late events invalidate the result.

6. **R33 H6 and R30 recovery defects**
   - Check admissible recovery prefixes, including a crash before the first REF, missing/incomplete/invalid references, administrative and executor actions, journal tails, epochs, seals, and cross-store state.
   - Verify that an unknown tail or missing reference cannot silently erase a prior FAIL, STOP, or project block.
   - Assess R34's explicit admission that old FAIL/stop may disappear after a history break. Decide whether this is a High blocker, and whether the proposed re-check policy actually preserves the prohibition and prevents unsafe continuation.

7. **R30 defects 1–3**
   - Comparison subjects cannot modify the disks being compared.
   - QUIET-to-SEALED boundary is complete and late events invalidate.
   - Recovery before the first REF and other prefixes fails closed.

8. **T11 / T13 / T14**
   - Verify T11 remains exactly within the owner's approved narrow scope.
   - Determine whether root confinement is technically enforceable or merely dependent on policy, review, or operator discipline.
   - Check whether R18 remains unavailable until T13 is resolved and separately authorized.
   - Check all T14-dependent properties remain UNK and all relevant tests/stages stay blocked.
   - Do not invent a solution or convert an unresolved owner decision into approval.

9. **T12**
   - Verify exact paths, operations, role boundaries, and deny-by-default behavior.
   - Ensure the qualification for other roles to access only task-required files is not accidentally broadened or removed in a way that changes approved decisions.

10. **Stage 0A and implementation-plan synchronization**
    - Verify all gates, prerequisites, owner approvals, R17/R18, T13/T14, test order, reboot, recovery, stop/seal rules, and closed tests match the proposal.
    - Confirm that Stage 0A remains unauthorized and no wording implies authorization.
    - Identify stale references, contradictory statuses, impossible prerequisites, or a route around a blocker.

11. **Provenance and document integrity**
    - Verify the R32 provenance discrepancy is recorded accurately and without speculation. The task file assigns Claude Code; R32 report/register attribute the work to Codex. R32 must not be represented as independently reviewed.
    - Verify register entries, document versions, changelog, and sidecar consistency.
    - Independently recompute SHA-256 for every R34-modified/new registered file where the available environment permits. Distinguish content SHA-256 from Git blob SHA. Report exact method and any inability to verify.
    - Confirm README and approved v0.3.10 were not modified by R34.

## Review method
- Read the relevant source sections and cross-check references across all dependent documents.
- Use exact file paths and section/table identifiers for each finding.
- Separate: (a) corrected in text, (b) still a design blocker, (c) requires an owner decision, and (d) NOT VERIFIED because no implementation/runtime test exists.
- Do not infer successful behavior from a design description or from R34's report.
- Do not downgrade a finding merely because the plan labels a stage blocked; verify that every dependency and downstream gate actually enforces the block.
- Review against the approved v0.3.10 and README hierarchy. Do not silently change owner decisions.
- If an issue is genuinely ambiguous, state the competing interpretations and the safer required state.

## Strict scope and safety
This is a read-only documentary review only.
- Do not edit, create, or delete architecture, plans, source code, tests, scripts, reports other than the single new review report.
- Do not run code, scripts, builds, tests, CLI agents, WSL, systemd, bootstrap, K10, NK, or any Stage 0A action.
- Do not install packages, create accounts/distributions, change ACLs, firewall, network, host settings, or permissions.
- Do not inspect secrets, credentials, `.env` files, tokens, or passwords.
- Do not commit project code, merge, transfer changes, or deploy.
- Do not claim runtime verification.
- Do not modify README or approved v0.3.10.
- Do not create a follow-up prompt or perform corrective work.

## Deliverable
Create and publish only `r35.md` in `2255845/atm`, branch `main`. Do not modify any other file.

The report must include:
- Overall verdict: APPROVED, APPROVED WITH NOTES, CHANGES REQUIRED, or REJECTED, using the repository's review rules.
- Executive conclusion: whether v0.3.11 is ready for owner approval; whether Stage 0A remains blocked.
- A finding-by-finding table for every item above, with severity, status, exact file/section references, evidence, and required action.
- New findings not covered by R33/R34.
- A clear list of unresolved owner decisions (especially T13 and T14), without deciding them for the owner.
- A separate NOT VERIFIED section listing every material property that still needs implementation/runtime evidence.
- Cross-document consistency and register/hash verification results, including exact hashes or explicit limitations.
- Explicit statement that this is a documentary review only and does not authorize implementation, Stage 0A, environment changes, transfer, commit, push, merge, or deployment.

Publish the report to GitHub. In chat, reply only:
`ГОТОВО — R35`

If publication fails, do not claim completion; report the concise error.
