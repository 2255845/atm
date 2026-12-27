# Codex Task — Independent Review of Alternative Verification Architectures

## Objective
Independently review Claude's report:
`V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`

The report compares independent verification architectures for ATM v0.3.10 under the owner's binding threat model **B**: an independent repeat must detect intentional interference by a process running under the same Windows account, including root in a checked WSL distribution.

Your review must determine whether the report's technical conclusions, requirement mapping, architecture ranking, evidence claims, and recommendation are sound, complete, and internally consistent. Do not merely summarize or accept Claude's conclusions.

## Binding project constraints
1. Approved architecture remains v0.3.10. AM1–AM5 and all alternatives remain unapproved proposals.
2. Stage 0A remains **CLOSED/FROZEN and BLOCKED**. Do not prepare, reopen, execute, or imply admission to it.
3. Documentary review only. Do not access the owner's computer, Windows, WSL, accounts, credentials, networks, provider accounts, or production data.
4. Do not run shell/CLI commands, scripts, probes, tests, builds, installers, or environment checks. This includes harmless commands such as `true`. Do not delegate prohibited activity.
5. Do not install software, create accounts, change settings, provision infrastructure, or launch real Claude/Codex agents through ATM.
6. Do not modify source code, v0.3.10, Stage 0A plan, README, owner decisions, architecture/status/register documents, or Claude's report. Do not create a PR, merge, or deploy.
7. You may use browser/documentation research and read-only GitHub browsing. Cite exact sources, versions, dates, sections, and line references where possible. Distinguish documented fact, source observation, inference, assumption, and UNKNOWN.
8. You are authorized to publish only your independent review report automatically on this task branch.

## Required inputs
Read fully:
- `design/v0310-independent-observer-alternatives/V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`
- The task prompt `PROMPT_CLAUDE_INDEPENDENT_VERIFICATION_ALTERNATIVES.md`
- Root README and `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` on main.
- Relevant v0.3.10 architecture sections and exact Stage 0A checks referenced by Claude.
- Latest Codex review `review/v0310-e5-df-threat-model-r1/CODEX_E5_DF_THREAT_MODEL_INDEPENDENT_REVIEW.md`.
- Relevant source reports cited by Claude where needed.

Do not open `_AI_TEAM`.

## Mandatory review questions

### 1. Scope and compliance
- Compare the report against the task prompt: all required architecture families, traceability, threat model, independence chain, equivalence, practicality, proof obligations, sources, limitations.
- Confirm branch changes contain only the authorized task prompt and Claude's single report; no source or unrelated document changes.
- Examine Claude's admission in section 14 that Git was used for publication despite the explicit prohibition on shell/CLI commands. Treat this as a confirmed task-compliance deviation. Determine whether publication authorization excused the method (do not assume it did).
- Distinguish a compliance deviation from technical correctness. Do not claim prohibited environment actions occurred unless evidence supports that.

### 2. Requirement traceability
- Verify that all relevant Stage 0A checks are covered, not merely listed.
- Check the 20-check count, identifiers, exact source line ranges, dependencies, and the P1/P2 labels.
- Determine whether each table's PASS/partial/unknown/fail classification follows from the stated evidence.
- Check especially whether 0.1–0.14 and 0.27–0.33 are complete and whether 0.9/0.10/0.10A naming or exclusions are explained.
- Verify all cited v0.3.10 lines and Stage 0A plan lines against the referenced revisions.
- Identify any mismatch between the actual architecture requirements and the report's proposed evidence sources.

### 3. Threat model and trust boundaries
- Confirm threat model B remains binding throughout.
- Check whether the report correctly distinguishes same-account processes, distro root, shared WSL utility VM/kernel, Windows administrator/SYSTEM, hypervisor administrator, observer, recorder, decision component, evidence store, reviewer, network, cloud provider, signing-key holder, and physical operator.
- Determine whether K1 actually prevents the checked guest/root from modifying or suppressing its internal observer. If not, explain precisely what remains unproven.
- Check whether K1's external host observation can establish every required guest-internal event or merely VM lifecycle/disk/network state.
- Examine whether trust is simply transferred to a hypervisor administrator, image builder, firmware, physical operator, or remote service without adequate independent controls.
- Check K2 carefully: does putting Windows+WSL inside a VM actually solve P2 when the checked Windows identity controls the WSL guest inside that VM?
- Check K3/K4 classifications.

### 4. Architecture feasibility and equivalence
- Evaluate whether K1 is genuinely the strongest candidate, including its Windows-side ATM components, Git/trust journal, owner UI, Windows identity, startup/stop semantics, and Linux runtime replacement.
- Determine whether K1 can preserve the required v0.3.10 behavior or necessarily requires a formal architecture amendment.
- Evaluate K2 nested WSL support, operational constraints, remote console, administrator boundary, and equivalence.
- Distinguish exact identity from functional equivalence; check whether proposed tolerances are sufficient and owner-approved or merely placeholders.
- Check if a design outside WSL can still claim to independently repeat the actual working ATM configuration.
- Identify missing candidates or credible alternatives only where supported by authoritative evidence.

### 5. Evidence architecture
- Verify the treatment of signatures, RFC 5848, RFC 3161, RFC 9162, WORM/Object Lock, trusted timestamps, TPM measurements, reproducible builds, and remote attestation.
- Check whether the report correctly separates authenticity, integrity, ordering, completeness, truth, and freshness.
- Determine whether the proposed external evidence flow can detect source suppression, observer shutdown, loss, replay, clock manipulation, and inconsistent histories.
- Identify common-mode failures and single points of trust.

### 6. Sources and factual accuracy
- Independently validate decisive Microsoft, WSL, Hyper-V, QEMU, LibVMI, kernel, RFC, AWS, systemd, and reproducible-build claims.
- Verify source versions and dates; flag stale, mutable, partial, or mismatched sources.
- Do not accept Claude's statement that a source was read as proof of the claim.
- Explicitly state which source chains you did not fully validate.

### 7. Verdict
Use exactly one review status:
- `APPROVED`
- `APPROVED WITH NOTES`
- `CHANGES REQUIRED`
- `REJECTED`

Give a severity-ranked findings table with exact report sections and concrete corrections. Distinguish:
- Critical issues that invalidate the recommendation or traceability;
- High issues that materially weaken a candidate;
- Medium/Low issues that can be corrected without changing the core conclusion.

Conclude whether:
- the report is reliable enough for an owner decision to authorize another **documentary** design step;
- K1 is a defensible candidate for further study, not implementation;
- Stage 0A must remain CLOSED/FROZEN and BLOCKED;
- any implementation, environment change, purchase, installation, test, real-agent launch, account/key use, production data access, or spending is authorized (the answer must be no).

Do not decide or approve an architecture on the owner's behalf.

## Deliverable
Publish one Russian-language report:
`CODEX_INDEPENDENT_VERIFICATION_ALTERNATIVES_REVIEW.md`

Include:
- verdict and concise executive summary;
- branch/base revisions and exact files inspected;
- compliance assessment;
- severity-ranked findings with evidence;
- traceability and architecture assessment;
- source-validation notes and limitations;
- explicit statement that no environment actions, commands, tests, installs, real agent launches, or production-data access were performed.

Do not create a corrected version of Claude's report or any other deliverable. Only your review report may be added to this branch.

## Quality rule
If evidence is insufficient, mark UNKNOWN rather than infer success or impossibility. Keep Stage 0A BLOCKED.