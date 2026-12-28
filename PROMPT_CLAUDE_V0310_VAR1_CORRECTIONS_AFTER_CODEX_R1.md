# Claude T2 — Correct the VAR-1 physical Linux architecture study after Codex R1

## Authorization and scope

The owner explicitly authorized this T2 documentary correction after reviewing Codex R1. This authorization covers only:
1. reading the existing VAR-1 study and the Codex R1 review;
2. making a corrected version of the VAR-1 study;
3. publishing exactly one corrected Russian report on this branch.

It does NOT authorize implementation, environment inspection, tests, probes, installations, account creation, Windows/WSL/Linux changes, real CLI or agent launches, provider credentials, production data, spending, PRs, merges, deployment, or changes to architecture/plan/README/owner decisions/register/status documents.

Base this branch on the existing Claude T1 branch `design/v0310-var1-independent-architecture`. Preserve its source baseline. Do not modify the original T1 report or any other existing file.

## Mandatory restrictions

- Do not use shell, terminal, PowerShell, Git CLI, command-line tools, scripts, browser JavaScript, console, developer tools, automation, tests, probes, or environment checks.
- Use only supported GitHub web/API capabilities for repository reading and publication.
- Do not claim a prohibited action was not performed unless you can support that claim. If action evidence is unavailable, state compliance as UNKNOWN.
- Do not invent technical facts, file paths, source versions, test results, infrastructure, or owner decisions.
- If a provider quota is confirmed exhausted, stop safely and preserve partial state; do not continue or claim completion. If quota data is unavailable, state UNAVAILABLE and do not estimate a reset time. The owner has explicitly authorized this T2 launch, but that is not permission to bypass a confirmed exhausted quota.
- If blocked, publish a concise partial report only if possible without violating these restrictions; clearly mark it incomplete and do not imply successful completion.

## Inputs to inspect

1. Claude T1 report:
   `design/v0310-var1-independent-architecture/V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY.md`
2. Codex R1 report:
   `review/v0310-var1-independent-architecture-r1/CODEX_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_R1_REVIEW.md`
3. The authoritative v0.3.10 architecture, Stage 0A execution plan, root README, and owner decisions document on the approved baseline. Do not read `_AI_TEAM`.
4. The already reviewed AM1–AM5 draft/revised proposal only where needed to understand role/evidence boundaries. Do not treat it as approved architecture.

## Required corrections and analysis

Address every Codex R1 finding explicitly, with a traceability table mapping each finding to the exact corrected section and disposition.

### H1 — Checks 0.13 and 0.14
Correct the object of both checks:
- 0.13 concerns project-code isolation from protected data/resources, including the required denial of access to the relevant databases, HOME, Claude data, and runner channel; a post-run snapshot alone does not prove no temporary access occurred.
- 0.14 concerns resource limits and the specified failure behavior, including CPU, RAM, process count, filesystem memory/accounting, file size, output and time limits; the expected result is the specified “Сбой проверки”, while ATM and Windows remain responsive. External node load is not proof that each limit was independently exercised.
Map required primary facts, independent observers, limitations and BLOCKED status. Do not claim PASS.

### H2 — T0/T1 and trust anchors
Resolve the ambiguity about the source of truth for T0/T1 snapshots and the reference baseline:
- Identify who creates, protects, stores and independently verifies each baseline/reference.
- Explain how the owner/Reviewer can detect a manipulated baseline if the working Windows account can alter local Git, files, trust journal, control file, database or decision component.
- Separate a local snapshot from an independently anchored reference.
- State precisely what is and is not proven by a matching hash.
- If the trust chain cannot be demonstrated from documentary evidence, mark UNKNOWN/BLOCKED rather than inventing a mechanism.

### H3 — Stop, restart and recovery
Specify the required evidence and sequence for:
- cancellation acceptance;
- actual process-tree termination;
- absence of residual processes, descendants, queued or delayed work;
- prevention of early/automatic restart;
- recovery after node/power/network interruption;
- distinction between delivery retry and re-execution;
- handling of ambiguous outcomes.
A node shutdown or power observation alone does not prove orderly task cancellation. Preserve fail-closed behavior: unknown outcome or missing interval means BLOCKED; no automatic retry/fallback/resumption.

### H4 — Independent repeat and common-mode risks
Clarify what a second physical node (ОБ-3) can independently establish and what it cannot:
- separate the repeated execution from the first node;
- identify shared source code, build pipeline, configuration, administrator, operator, keys, evidence service, time source, update channel, network path and recovery credentials;
- explain how correlated defects or intentional interference across shared control paths are detected;
- do not equate different hardware or different hostnames with independence;
- do not claim that a two-node or three-party arrangement is minimal or sufficient without proof.
Keep the distinction between ОБ-1 (original WSL environment), ОБ-2 (replacement physical Linux runtime), and ОБ-3 (independent repeat node). Testing ОБ-2/ОБ-3 does not establish equivalence to ОБ-1.

### H5 — Quota and completion protocol
The T1 report stated Claude quota data was unavailable. Preserve this as author-reported historical information; do not turn it into confirmed exhaustion or invent a reset. Record current quota only if directly available. The owner has now explicitly authorized T2 despite that historical report. If current quota is unavailable, report UNAVAILABLE. If confirmed exhausted, stop and preserve state.

## Additional required review points

- Reconcile the 20 Stage0A checks against the authoritative plan and architecture. Codex noted 20 unique check numbers but 21 principal launch cases because 0.1 has two parts. Preserve this distinction and ensure no check is silently omitted.
- Correct the classification of evidence: REPORTED, independently observed, independently repeated, PASS, UNKNOWN and BLOCKED must not be conflated. A second run being technically repeatable does not itself make its result independent.
- Preserve the 0.5 required-file list for `/opt/atm` and `/etc/atm` as UNKNOWN, including completeness. Do not invent or infer the list. All dependent admissions remain BLOCKED.
- Reconcile the 0.27 T0-view/T0-full wording and the requirement for fingerprints where the authoritative documents differ. Identify the discrepancy rather than silently choosing a new rule.
- Keep the Stage 0A status CLOSED/FROZEN and BLOCKED. No check has been executed.
- Review technical-source claims and date/version pinning. Distinguish documented capability from proof that the capability is active or suitable in the proposed ATM environment.
- Explain network-transport incompatibility with the current v0.3.10 network restrictions and identify the precise architecture decisions/amendments required; do not silently amend v0.3.10.
- Keep all unproven infrastructure, equipment, staffing, key custody, independent administration and equivalence assumptions UNKNOWN.

## Deliverable

Create exactly one new Russian Markdown report:

`V0310_VAR1_SEPARATE_PHYSICAL_LINUX_ARCHITECTURE_STUDY_CORRECTED.md`

The report must:
1. state status clearly: BLOCKED unless documentary evidence genuinely resolves all blockers;
2. include an executive conclusion and a concise list of unresolved blockers;
3. include a finding-by-finding Codex R1 correction matrix (H1–H5 and every medium/low finding in the review);
4. retain a complete 20-check traceability matrix with applicability, decisive facts, evidence source, observer independence, repeatability, limits and current status;
5. include evidence lifecycle, trust-boundary, continuity, rollback/split-history, interruption and recovery analysis;
6. include a clear change log and source list with exact versions/sections/dates where verifiable;
7. explicitly state that this is a documentary design study, not implementation, approval, equivalence proof or authorization to open Stage 0A.

Do not modify architecture, execution plan, owner decisions, README, register, status, prototype, source code, tests or any other file. No PR, merge, deployment or follow-up task.

## Final self-check

Before publication, use only permitted GitHub web/API reading to confirm the branch diff contains exactly:
- this T2 prompt; and
- the single corrected report.

No other changed files are allowed. If this check cannot be completed without prohibited means, state that scope verification is UNKNOWN; do not claim it was verified.

