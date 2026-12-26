# PROMPT — CLAUDE R38
## Targeted documentary correction after Codex R37

You are Claude Code, the implementation/documentation executor for this task. ChatGPT is the technical lead; the owner alone makes owner decisions. Follow the repository README and team instructions. Do not weaken them.

### 1. Objective

Make one tightly scoped documentary correction pass addressing the unresolved findings in `r37.md`. Do not redesign v0.3.11 or reopen issues R37 marked CLOSED unless a direct contradiction makes that necessary.

R37 is the controlling review input. Read the relevant R37 findings and only the normative sections they cite, plus the corresponding implementation-plan and Stage 0A gates. Avoid rereading unrelated history.

### 2. Required corrections

Resolve these R37 findings in the proposal and synchronize all affected downstream documents:

1. **PAIR pre-launch immutability (R37 37-02).** Separate a sealed pre-launch reservation/inputs record from append-only post-run results. The pre-launch record must contain only values knowable before launch. Define exact schemas, hashes, ordering, and links. No later mutation of a sealed record; no circular or forward references.
2. **Violation precedence (37-03).** Define deterministic classification when independently valid evidence of a controlled violation coexists with unrelated malformed, duplicate, or foreign evidence. A proven violation must not be downgraded to AMBIGUOUS merely because another submitted item is invalid. Add a precise test oracle.
3. **Independent controls and gates (37-04–37-07).** Preserve UNK/AMBIGUOUS where equivalence or independent coverage is not proven. Do not claim trial-account tests prove equivalence in the actual pair. Keep 0.2–0.5 closed wherever T13/T14 or control evidence is outstanding. Keep T11 controls unavailable and R18 blocked until actual enforceable confinement is separately approved and verified. Do not treat policy text, hashes, or QUIET as enforcement. Do not invent or decide T13/T14.
4. **Parser profiles and expected deltas (37-08).** Define supported VHDX/ext4 profiles precisely, including internal journal/reserved inode treatment, allocation/reachability rules, and expected versus optional system changes. Unknown, dirty, unsupported, or unexplained layouts must fail closed as UNK/AMBIGUOUS. Do not imply snapshots prove transient behavior.
5. **Reboot handover (37-10).** Make handover provisional until every required post-reboot control, event interval, inventory, BOUND and closing evidence is complete. Ensure PART_OK cannot authorize pair B before all required evidence is complete. Defer any control that inherently belongs to the final verdict until that verdict; no future evidence may be presumed.
6. **Observation boundary (37-11).** Reconcile BOUND, marker k, READY, handover, export and use. No consumer may treat an operation as READY, transferable, exportable as current, or usable until complete delivery through k is evidenced and bound to the same observation and BOUND. Missing/late delivery blocks; late executor event or loss invalidates dependents. Align every transition table and implementation step.
7. **Terminal/recovery grammar (37-12–37-14).** Specify exact record sequences and deterministic precedence for HALT/CANCEL before and after START, GO/SENDING, expiry, SAFE/LOST, CLOSED, SEALED, BOUND, VOID and repeated interruption. Distinguish NOT_STARTED from LOST only when START status is provable. Define outcome-specific seal fields. Resolve overlapping recovery branches and ensure prior prohibitions dominate any apparent success. Non-success outcomes must have a durable terminal boundary without falsely requiring success-only BOUND.
8. **Prohibition persistence (37-15).** Do not represent the manually maintained owner register as a guarantee of completeness. Preserve the explicit limitation. On any interval where completeness cannot be proven, retain BLOCKED_UNKNOWN and prohibit run/pair/control/permit/verdict/cleanup paths as specified. Do not design away or accept this risk without an explicit owner decision. Do not infer that a new successful check clears an earlier prohibition.
9. **Cleanup and reference selection.** Where affected by the above, define exact object/reference authority and deterministic selection; ambiguous, stale, cross-attempt or mismatched references must block. Preserve evidence and require the existing owner approvals.
10. **Cross-document synchronization.** Synchronize proposal, implementation plan, Stage 0A plan, changelog, register and checksum sidecar. Every gate must agree on prerequisites, closed stages, T13–T16 status, and what is merely documentary versus authorized. Stage 0A remains closed.

### 3. Owner-decision integrity — mandatory

The owner has accepted T11 and T12 only. T13 and T14 remain OPEN. T15 and T16 are proposed owner questions and remain UNDECIDED. Do not mark any of T13–T16 approved, accepted, closed, or resolved. Do not make a decision on the owner's behalf. Do not treat R37's recommendations as owner authorization.

Keep v0.3.10 as the active approved architecture. v0.3.11 remains a proposal and must not be labelled approved.

### 4. Scope and prohibitions

Permitted document changes only:
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md`
- `ATM_V0.3.11_IMPLEMENTATION_PLAN.md`
- `ATM_STAGE_0A_EXECUTION_PLAN.md`
- `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`
- `ATM_DOCUMENT_REGISTER.md`
- `ATM_DOCUMENT_REGISTER.sha256`
- one new report: `r38.md`

Do not modify README, approved v0.3.10 documents, earlier reports/prompts, source code, scripts, tests, backups, or unrelated files.

No runtime/build/test execution; no Claude/Codex CLI invocation; no WSL/systemd/bootstrap/K10/NK activity; no package, account, distribution, ACL, firewall, network, or host changes; no secrets or `.env` access. Do not execute Stage 0A or any implementation. No project transfer, local commit of project code, merge, or deployment. The only permitted GitHub publication is the scoped documentary changes and report after validation.

### 5. Validation and reporting

- Check every edited section against R37 and the affected cross-document gates.
- Add or update only tests/specifications needed to make the corrected rules unambiguous; do not run them.
- Recompute SHA-256 over exact UTF-8 file bytes for every changed document, update register and sidecar, and distinguish content SHA-256 from Git blob SHA.
- Verify README and all approved v0.3.10 files are unchanged.
- Preserve the R32 provenance discrepancy as unresolved; do not speculate about authorship.
- Explicitly list all remaining OPEN/PARTIAL High findings and any new contradictions. Do not relabel an unresolved issue CLOSED.
- State clearly that runtime enforcement, isolation, event continuity, parser behavior, and all proposed tests are NOT VERIFIED.
- State current status: v0.3.10 approved and active; v0.3.11 unapproved; Stage 0A closed and unauthorized.
- Report exactly what changed, hashes checked, files touched, and what remains blocked.
- If the scope cannot be completed safely, stop and report the blocker; do not broaden scope.

### 6. Deliverable and chat response

Publish exactly one new report, `r38.md`, alongside the permitted document updates on repository `2255845/atm`, branch `main`. Do not create any other files.

The report must include:
- a concise disposition table for every R37 finding 37-01 through 37-17;
- exact file/section references and rationale for each status;
- T11–T16 owner-decision status exactly as specified above;
- synchronized gate matrix for 0.1, 0.2–0.5, 0.32/0.33 and downstream stages;
- content hashes and register/sidecar verification;
- unchanged-file verification for README and v0.3.10;
- explicit NOT VERIFIED runtime properties and current authorization boundary.

After successful publication, reply in chat only:
`ГОТОВО — R38`

If publication fails, reply only with a concise factual error. Do not paste the report into chat.
