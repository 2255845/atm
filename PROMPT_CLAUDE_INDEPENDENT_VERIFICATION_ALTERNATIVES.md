# Claude Task — Alternative Independent Verification Architecture for ATM v0.3.10

## Objective

Develop a technically grounded alternative architecture for independent verification of ATM's working environment, without relying on an observer inside the same shared WSL utility VM or on trust between processes running under the same Windows account.

The owner has selected threat model **B**: independent repetition must detect not only ordinary technical errors but also intentional interference by a process running under the same Windows account, including root in a checked WSL distribution.

The immediate question is whether a viable architecture exists that can satisfy the relevant v0.3.10 trust and evidence requirements while preserving the intended working ATM environment—or whether the requirements are mutually incompatible without changing that environment or the architecture.

## Binding project constraints

1. The approved architecture remains **v0.3.10**. The AM1–AM5 materials, Claude/Codex analyses, and all proposed alternatives are drafts, not approved amendments.
2. **Stage 0A remains CLOSED/FROZEN and BLOCKED.** Do not prepare, reopen, execute, or imply admission to Stage 0A.
3. This is documentary design work only. Do not inspect or access the owner's computer, Windows, WSL, files, accounts, credentials, networks, provider accounts, or production data.
4. Do not run shell commands, CLI commands, scripts, probes, tests, builds, installers, or environment checks. This includes harmless commands such as `true`. Do not delegate prohibited activity to helper agents.
5. Do not install software, create accounts, change Windows/WSL/hypervisor settings, provision infrastructure, or launch real Claude/Codex agents.
6. Do not modify source code, v0.3.10, the Stage 0A plan, README, owner decisions, architecture documents, status/register documents, or any prior report. Do not create a PR, merge, deploy, or change any branch other than publishing this task's single report.
7. You may use browser/documentation research and read-only GitHub repository browsing. Cite exact sources, versions, sections, and source lines where possible. Clearly distinguish documented facts, source-code observations, inferences, assumptions, and UNKNOWN.
8. You are authorized to publish the final report automatically on this task branch without asking for another instruction. This authorization covers only the report file.

## Required starting context

Read and respect:
- Root README and OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md on main.
- AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md and the Stage 0A plan as needed to identify exact trust, isolation, independent-repeat, evidence, and equivalence requirements.
- Latest independent review: `review/v0310-e5-df-threat-model-r1/CODEX_E5_DF_THREAT_MODEL_INDEPENDENT_REVIEW.md`.
- Claude source analysis: `analysis/v0310-e5-df-threat-model/V0310_E5_DF_THREAT_MODEL_DESIGN.md`.
- Prior alternatives analysis: `analysis/v0310-am5-wsl-design-options/V0310_AM5_WSL_DESIGN_OPTIONS.md`.
- Revised AM1–AM5 draft only as a non-authoritative aid; do not treat it as approved policy.

Codex's latest key conclusion: retaining BLOCKED is justified; D-f does not meet admission because independence is unproven, but technical impossibility of all D-f variants is not established. In particular, capability-chain claims about distro root and the shared kernel must not be overstated. Preserve that distinction.

## Scope of the design study

Develop and compare concrete architecture families that put the independent observer and/or independent repeat outside the checked process's same-account/shared-WSL trust domain. At minimum assess:

A. **Separate physical machine** — independent observer/reviewer and evidence store on another physical host, including communication and evidence-authentication boundaries.

B. **Independently administered hypervisor / VM boundary** — observer outside the guest being tested; consider both (i) moving the working ATM runtime into a dedicated VM and (ii) retaining WSL as the working runtime while observing it externally. Do not assume a hypervisor observer can see guest-internal events merely because it is outside the guest.

C. **Separate Windows security principal / host context** — determine what this does and does not protect against under threat model B. Do not equate a different account with a separate security boundary if shared administrators, services, files, credentials, or host control remain.

D. **External immutable or append-only evidence service** — assess whether remote evidence capture, signed event streams, trusted timestamps, independent acknowledgements, and loss detection can protect the required observations. Explain why signatures alone do not prove truth or completeness.

E. **A redesigned execution environment** — replace shared WSL with a dedicated, independently controlled VM or other runtime, with the observer outside that runtime. Evaluate whether this can preserve the required working ATM semantics and whether it is the cleanest route.

F. **Other materially different designs** — include only if supported by credible documentation and explain their trust boundary.

You may combine components, but identify the minimum viable architecture and the assumptions it depends on. Do not simply list products or technologies.

## Mandatory analysis

### 1. Requirements traceability
Create a table mapping every relevant v0.3.10 requirement/check to:
- what must be independently observed or repeated;
- which actor or component can interfere under threat model B;
- the proposed independent source of truth;
- what prevents or detects tampering, suppression, replay, omission, or false reporting;
- what evidence is retained and who controls it;
- what remains UNKNOWN;
- whether the design satisfies, partially satisfies, or fails the requirement.

Cover the relevant Stage 0A checks and the AM5 independent-repeat/equivalence concern. Do not silently narrow the scope to a subset.

### 2. Trust and threat model
Explicitly distinguish:
- checked process and its OS identity;
- checked guest/WSL distribution;
- shared WSL utility VM and kernel;
- Windows user token and same-account processes;
- Windows administrator and SYSTEM;
- hypervisor/host administrator;
- observer, recorder, decision component, evidence store, and reviewer;
- network, cloud provider, signing-key holder, and physical operator.

State which adversaries are in scope, out of scope, and why. Threat model B is binding; do not weaken it.

### 3. Independence proof
For each candidate, show the full chain:
- initial trust/bootstrap and software acquisition;
- who installs and verifies the observer;
- identity and privilege boundaries;
- how the observer obtains primary observations;
- how it detects missing events, observer shutdown, tampering, clock manipulation, replay, and channel interruption;
- how evidence is sealed and acknowledged independently;
- how the reviewer independently derives the verdict;
- how the checked process is prevented from influencing the observer or evidence;
- how recovery and unresolved outcomes work.

A second report, account, VM, or machine is not automatically independent. State exactly what makes it independent and what common-mode failures remain.

### 4. Working-environment equivalence
For every design, assess whether the independent repeat actually tests the same relevant configuration as the working ATM:
- OS and runtime;
- WSL version/kernel/distribution, if retained;
- identity, permissions, environment variables, configuration, mounts, networking, services, and startup path;
- executable and dependency identity;
- task inputs and initial state;
- provider/agent interface behavior, where relevant.

Separate strict identity from justified functional equivalence. Identify which facts can be compared mechanically and which require owner-defined tolerances. If independent repetition requires changing the working runtime, state that plainly.

### 5. Practicality and failure modes
Compare complexity, cost categories (no invented prices), operational burden, availability/offline behavior, recovery, single points of failure, new attack surfaces, and risks introduced by the observer itself. Do not recommend a design that merely moves the trust problem to an unexamined administrator or vendor.

### 6. Recommendation
Provide:
- ranked candidate architectures;
- the strongest viable candidate and why;
- a minimal conceptual architecture diagram (Mermaid is acceptable);
- decisive proof obligations and acceptance criteria;
- conditions under which every candidate must remain BLOCKED;
- whether v0.3.10 can be implemented unchanged, requires a formal amendment, or is presently unachievable on the documented evidence.

Do not choose or approve an architecture on the owner's behalf. Do not claim technical impossibility unless supported by evidence that excludes credible alternatives.

## Deliverable

Publish one Russian-language report:
`V0310_INDEPENDENT_VERIFICATION_ALTERNATIVE_ARCHITECTURES.md`

Use concise executive conclusions followed by detailed technical analysis. Include:
- status: `DESIGN OPTIONS — OWNER DECISION REQUIRED` or `NO VIABLE OPTION PROVEN — BLOCKED`;
- exact baseline and source revisions;
- requirement traceability matrix;
- architecture comparison;
- trust-boundary and evidence-flow diagrams;
- source register with URLs, versions, dates, and relevant line/section references;
- uncertainties and limitations;
- explicit statement that no environment actions, commands, tests, installs, real agent launches, or production-data access were performed.

Do not create a separate prompt copy, checklist, implementation plan, or other deliverable. The only new file should be this report.

## Quality and compliance

- Do not infer permissions from the owner's direction to move toward v0.3.10.
- No environment or real-agent activity is authorized by this task.
- No changes to v0.3.10 or any policy are authorized.
- If source evidence is incomplete, mark the claim UNKNOWN and explain the missing evidence; do not fill gaps with assumptions.
- If the task cannot be completed within these constraints, publish a report that states exactly what is unresolved and stop.
