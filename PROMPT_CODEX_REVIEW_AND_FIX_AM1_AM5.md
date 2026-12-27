# Codex Task — Independent Review and Corrected AM1–AM5 Draft

## Role
Act as an independent architecture reviewer and document editor. Review the existing Claude-produced AM1–AM5 amendment draft against the authoritative v0.3.10 architecture and owner decisions. Then correct the draft yourself where justified.

## Repository and scope
- Repository: `2255845/atm`
- Source branch: `design/v0310-am1-am5-amendment`
- Source draft: `V0310_AM1_AM5_AMENDMENT_DRAFT.md`
- Original design context: `design/step0a-trusted-launch-v0310/V0310_TRUSTED_STAGE_0A_LAUNCH_ARCHITECTURE_PROPOSAL.md`
- Authoritative baseline: current `main`, especially `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, root `README.md`, and relevant status/register documents.
- Work on this task branch only: `review/v0310-am1-am5-codex-fix`.
- Do not modify the source branch or `main`.

## Objective
Perform a genuinely independent review, not a rubber stamp. First record findings against the unmodified Claude draft. Then produce a corrected, self-contained Russian-language amendment draft covering only AM1–AM5.

The owner has authorized automatic publication of task reports to GitHub. Publish the completed review and corrected draft to this task branch without asking for another publication approval.

## Mandatory review focus
At minimum, investigate and resolve or explicitly retain as blocking/owner decisions:

1. Conflicting assignment of launch authority among Executor, Checker, and Recorder (including AM2 and AM4).
2. Recorder trust, journal integrity, independent evidence verification, and who independently recalculates the verdict.
3. AM5 proposal allowing Executor and Checker to run under one Windows account, which may destroy the independence required by AM4.
4. Trust bootstrap and full chain from installer/image acquisition and verification to first execution; a hash alone is not proof of safe provenance or execution identity.
5. Windows D: and other owner-accessible data exposure, actual OS account/ACL boundaries, inherited access, shared locations, and whether the proposed accounts truly confine access.
6. Independent reviewer identity, privileges, visibility, separation from Executor/Checker, and ability to verify raw evidence without trusting their claims.
7. Every proposed normative clause's compatibility with the actual v0.3.10 text, including §§3, 4, 4.5, 16, 17 and any affected cross-references.
8. Correct treatment of the frozen/closed Stage 0A: this is a draft proposal only; it must not imply authorization to execute Stage 0A.
9. Preserve already-settled owner decisions. Manual command entry is not an acceptable Stage 0A operating model and must not be reopened.

## Required method
- Read the complete relevant source documents and the complete original Claude draft, not excerpts alone.
- Verify every cited section, paragraph, table, clause number, and insertion/replacement location against the exact current baseline.
- Distinguish: (a) definite contradiction, (b) technical gap, (c) unresolved design choice, (d) residual risk. Do not silently convert assumptions into facts.
- Do not claim that separate accounts, processes, folders, WSL distributions, services, VMs, hashes, signatures, or append-only logs establish a security boundary without explaining and evidencing the actual boundary.
- Do not invent Windows/WSL/systemd guarantees. Mark claims requiring practical proof as unverified and define what evidence would establish them.
- Do not weaken existing v0.3.10 safeguards merely to make the proposal pass.
- Where a requirement cannot be made sound within AM1–AM5, mark the proposal BLOCKED at that point rather than inventing a convenient mechanism.
- Keep scope strictly limited to AM1–AM5. Do not redesign 0.7, 0.10/0.10A, T14, decision Б, C5, Stage 0B, Stage 1, Trust Ledger generally, or v0.3.11. Identify dependencies without drafting those unrelated changes.

## Deliverables
Publish exactly these two new files on this task branch:

1. `CODEX_AM1_AM5_INDEPENDENT_REVIEW_AND_FINDINGS.md`
   - Review verdict: `APPROVED`, `APPROVED WITH NOTES`, `CHANGES REQUIRED`, or `REJECTED`.
   - Executive conclusion and scope/baseline SHA.
   - Findings table with severity, exact source clause, issue, consequence, and required resolution.
   - Explicit disposition of all six mandatory issues above.
   - Traceability to relevant owner decisions and v0.3.10 requirements.
   - Residual risks and unresolved owner decisions.
   - Clear statement whether the corrected proposal is technically coherent enough for owner consideration, and what remains blocking.

2. `V0310_AM1_AM5_AMENDMENT_REVISED.md`
   - Complete corrected Russian-language draft, not a patch fragment.
   - Normative text for AM1–AM5, exact insertion/replacement locations verified against baseline, definitions, role/account matrix, authorization and launch lifecycle, evidence/verdict criteria, interruption/recovery, threat model, residual risks, and owner decision checklist.
   - Preserve all valid content from the Claude draft, but correct or remove unsound provisions.
   - Mark every unverified technical claim and every condition requiring later proof.
   - Explicitly label the document as an unapproved proposal; Stage 0A remains CLOSED/FROZEN.

## Restrictions
- Do not modify any existing file.
- Do not modify source code, tests, configuration, architecture, README, register, status, or owner-decision documents.
- Do not create commits containing anything except the two deliverable files.
- Do not create a PR, merge, deploy, install software, create accounts, change Windows/WSL settings, run tests, invoke any CLI, launch real agents, access provider credentials, or use production data.
- Do not use shell, Git, or CLI commands, including read-only probes. Use repository/document inspection capabilities only.
- Do not claim runtime verification or security proof.
- No Stage 0A execution or permission is granted by this task.

## Completion
Publish both deliverables automatically to `review/v0310-am1-am5-codex-fix`. Ensure the branch contains only these two added files relative to its source branch. Final status in the review must be one of the four review verdicts above, with unresolved blockers clearly stated.
