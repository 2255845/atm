# Claude task: Design options for AM5 independent repeats and WSL evidence

## Purpose
Prepare a narrow, source-grounded design-options memorandum that resolves the two most consequential uncertainties left by the AM1–AM5 feasibility analysis:
1. How can AM5 independent repeats be performed against the actual working ATM configuration without relying on a shared Windows account and without touching production data?
2. Which evidence/observation designs could independently establish the required facts inside WSL, and which checks remain unprovable under the current v0.3.10 model?

This is a DESIGN STUDY ONLY. Do not approve AM1–AM5, amend v0.3.10, or authorize Stage 0A.

## Baseline and required reading
- Work from this branch, based on feasibility analysis commit `d75d02f0a718f0d5b768ac0d866c5ff673d8bd87`.
- Read the complete current authoritative v0.3.10 and owner-decision documents from `main`, plus:
  - `V0310_AM1_AM5_TECHNICAL_FEASIBILITY_ANALYSIS.md` on this branch;
  - `V0310_AM1_AM5_AMENDMENT_REVISED.md` on `review/v0310-am1-am5-codex-fix`;
  - the Stage 0A plan and relevant source documents cited by those files.
- Root README is canonical. Do not access `_AI_TEAM`.
- Verify every cited clause/line against the exact source revision you cite. Distinguish current authoritative rules from draft proposals, historical observations, and assumptions.
- Do not treat the feasibility report's claims as established facts merely because they appear there.

## Workstream 1 — AM5 repeat designs
Analyze at least these options, and add alternatives only when materially different:
- E-1: preserve the actual working ATM distribution/account/configuration; achieve independence through separately authored implementations, fresh isolated test copies, independent observation, protected inputs/outputs, and an independent reviewer.
- E-2: move the working ATM distribution to a dedicated service account, then perform independent repeats there.
- E-3: duplicate the distribution under a second Windows account and establish equivalence to the actual working configuration.
- E-4: retain BLOCKED if none can satisfy the existing requirements.

For each option, specify:
- exact subject/account/process boundaries;
- what is identical to the actual working configuration and what differs;
- how the two parties cannot alter each other's code, inputs, baselines, observations, results, or process state;
- how fresh copies/snapshots are created and verified without production data;
- how Windows settings, WSL distribution identity, .wslconfig, filesystem/ACLs, environment, services, versions, and dependencies affect equivalence;
- what independent evidence proves each property;
- failure modes and fail-closed outcomes;
- exact v0.3.10 / AM5 clauses that permit, prohibit, or leave the option unresolved;
- whether the option needs owner decision, architecture amendment, or is incompatible with current rules.

Do not assume “different accounts”, “different directories”, “fresh copy”, or “same hash” alone proves independence/equivalence. Explicitly analyze shared kernel, host, SYSTEM/admin, service identity, inherited handles/tokens, profile-scoped WSL settings, and common-mode failures.

## Workstream 2 — WSL independent observation
Analyze at least these observation models:
- D-a: reviewer-run probes in an independently controlled copy, with evidence of image/source identity and execution exclusivity;
- D-b: preinstalled privileged/root observer inside the WSL image, with outbound evidence channel;
- D-c: external host-side observer (Windows/service) correlating WSL process, filesystem, network, cgroup/systemd and lifecycle evidence;
- D-d: external VM or other Linux environment as a comparison/control only, not a substitute for WSL;
- D-e: retain BLOCKED for facts that cannot be independently observed.

For every required check group in Stage 0A, map:
- the actual property being tested;
- candidate primary observation source;
- whether it is independent of the Executor/Checker and tested code;
- positive and negative controls;
- completeness/loss detection;
- replay/tampering/clock/reboot handling;
- what the observation cannot establish;
- verdict: potentially sufficient, partial, or no credible source.

Pay special attention to checks 0.1–0.14, 0.27–0.33 and the exact distinctions between Windows-observable and Linux-internal facts. Do not claim that Windows event logs prove Linux-internal events unless the causal link is demonstrated. Do not assume a root observer is trustworthy merely because it runs as root; analyze who can modify the image, its startup chain, its binaries, its channel, and its records.

## Workstream 3 — smallest decision package
Produce:
1. A side-by-side decision matrix for E-1/E-2/E-3/E-4 and D-a/D-b/D-c/D-d/D-e.
2. A proposed target architecture only if the evidence supports one; otherwise state precisely why no target can yet be selected.
3. The smallest set of owner decisions required to choose a path. Separate policy choices from technical proof obligations.
4. A clause-by-clause change list for AM1–AM5, but do not write a replacement amendment and do not edit the existing revised proposal.
5. A staged proof plan that uses synthetic data only and clearly separates desk review, later separately authorized lab validation, and any action that would require separate permission.
6. A list of facts that remain UNKNOWN until actual environment inspection or authorized testing. Do not infer this user's current Windows/WSL configuration.

## Evidence and source discipline
- Use primary authoritative documentation where possible (Microsoft documentation, kernel/systemd documentation, WSL documentation, and v0.3.10 itself).
- For each technical claim, provide a source URL, exact relevant passage/section, publication/version context where available, and explain what the source does and does not prove.
- If a source cannot be accessed or a claim cannot be verified, mark it UNKNOWN; do not rely on an agent's paraphrase as primary evidence.
- Distinguish: documented capability, design inference, untested hypothesis, and observed fact.
- No unsupported binary conclusions such as “impossible” or “fully isolated”.

## Required deliverable
Create exactly one new file:
`V0310_AM5_WSL_DESIGN_OPTIONS.md`

Write the report in Russian. Make it decision-ready but not falsely conclusive. Include:
- executive conclusion;
- assumptions and scope;
- option designs and diagrams (Mermaid is acceptable);
- comparison matrices;
- per-check evidence coverage matrix;
- clause references;
- owner decisions;
- proof plan;
- residual risks and UNKNOWNs;
- explicit statement that Stage 0A remains CLOSED/FROZEN and BLOCKED.

## Strict limits
- Read-only analysis of repository material and publicly available documentation only.
- No source-code, architecture, README, register, status, or existing report edits.
- No shell, Git, CLI, PowerShell, WSL, Python, test, security-probe, or environment commands of any kind.
- No local environment inspection, accounts, ACL changes, services, packages, installations, credentials, API keys, real agents, provider usage, production data, or spending.
- No Stage 0A preparation or execution.
- No PR, merge, deployment, or branch changes beyond adding the single report file.
- Do not use tools or subprocesses that violate these restrictions.
- If you cannot complete a section from permitted sources, mark it UNKNOWN and explain the evidence needed later.

At completion, publish the report directly on this branch. Do not wait for separate approval to publish this report file. Report publication permission does not authorize any other repository or environment changes.
