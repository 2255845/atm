# Claude Task — E-5 / D-f threat model and documentary architecture design

## Objective

Produce one rigorous, implementation-independent design report for the ATM v0.3.10 project, focused on E-5 (the actual working Windows account plus an observer outside the checked WSL distribution) and D-f (a WSL plugin launching an observer in the VM's root namespace).

The owner has explicitly selected policy **ВР-1 = Б**:

> An independent repeat must detect not only common technical errors but also intentional interference by a process running under the same Windows account as the working ATM. This includes a process with root inside the checked WSL distribution. Do not weaken this threat model or reinterpret it as protection only against accidental/common-mode errors.

The purpose is to determine whether E-5/D-f can meet that policy, what exact trust boundaries and evidence mechanisms would be required, and what would falsify the design. This is a DOCUMENTARY DESIGN STUDY ONLY.

## Authoritative baseline and context

- Root README is canonical. Do not access `_AI_TEAM`.
- Approved architecture: v0.3.10 on `main`, baseline commit `90727fdbfe733ed104773ba6713a6b16731696b6`.
- Owner decisions: `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` on `main`.
- Prior design-options report: `V0310_AM5_WSL_DESIGN_OPTIONS.md` on branch `analysis/v0310-am5-wsl-design-options`.
- Revised AM1–AM5 draft: `V0310_AM1_AM5_AMENDMENT_REVISED.md` on branch `review/v0310-am1-am5-codex-fix` (unapproved draft).
- Prior feasibility analysis: `V0310_AM1_AM5_TECHNICAL_FEASIBILITY_ANALYSIS.md` on branch `analysis/v0310-am1-am5-feasibility`.
- Stage 0A plan is frozen/closed. Read only the relevant exact clauses as needed.
- The previous design report is analysis, not an authority. Recheck every important claim against primary sources and exact architecture/owner-decision clauses.
- Do not infer approval of AM1–AM5 or any v0.3.10 amendment.

## Mandatory threat model

Assume a malicious or compromised process running as the same Windows user as the working ATM may:
- modify files, profiles, per-user WSL registration/configuration, environment variables, scheduled tasks and user-level services;
- launch, stop, race, attach to, signal, inspect or interfere with other processes available to that user;
- obtain root inside the user's WSL distribution where the platform permits it;
- alter test copies before/during/after checks, replay or suppress messages, tamper with user-writable logs, create misleading processes, and exploit shared user-level state;
- exploit timing, restart, shutdown, event loss, partial writes and recovery windows.

Do not assume it can defeat a properly established Windows security boundary that is outside its token/ACL authority. Separately analyze what a local administrator, SYSTEM, Windows kernel compromise, WSL service compromise, and malicious/compromised signed plugin could do. State explicitly which threats are out of scope and why.

The owner has NOT accepted protection against local administrators/SYSTEM or a compromised Windows kernel as achievable on the same host. Do not claim such protection. However, the design must not silently rely on trust in the same-user process it is meant to detect.

## Workstream A — formalize security properties

Define, in testable terms:
1. Integrity of observer executable and configuration.
2. Observer startup before any covered action; coverage of early boot, distro startup, process creation and shutdown.
3. Completeness of required event observation, including successful and denied operations.
4. Integrity, ordering, freshness and run-binding of evidence.
5. Loss detection, fail-closed behavior, monotonic sequence/epoch handling and reboot/restart semantics.
6. Resistance to same-user and distro-root interference.
7. Independence of Executor, Checker, Registrar and Reviewer, including Windows identities, tokens, handles, services, ACLs and trust roots.
8. Configuration equivalence: how a fresh test copy can represent the real working ATM without copying production data or changing the tested security properties.
9. Observer non-interference: how the observer's presence does not invalidate the property being measured.

For each property identify attacker capability, security invariant, primary observation source, evidence artifact, positive control, negative/adversarial control, failure condition and residual uncertainty.

## Workstream B — examine D-f as an actual technical design

Use the current documented WSL plugin mechanism and the relevant WSL source/API. Do not stop at “plugin can start a process in the VM root namespace”. Determine, from primary documentation/source, what the plugin actually receives and can do, what it cannot observe directly, and what additional kernel instrumentation or custom code would be necessary.

Specifically analyze:
- plugin registration, signature verification, trust/bootstrap chain, update/revocation and version pinning;
- who can register, replace, remove or load a plugin; exact Windows privilege boundary;
- WSL service identity and plugin execution identity;
- VM root namespace versus distro namespaces, shared kernel, memory, devices, network and common VM failure;
- whether distro root can signal/kill/ptrace/alter the observer, interfere with its IPC, namespace, cgroups, kernel tracing, event buffers or evidence path;
- WSL debug shell and other routes to VM root namespace;
- event sources for process, exec, file, mount, descriptor, network, namespace, cgroup, systemd and resource-limit facts;
- success and denial semantics, including events that never reach Windows;
- tracepoint/eBPF/audit availability and exact version/kernel configuration constraints;
- buffer sizing, backpressure, loss counters, overflow, crash, service restart, VM shutdown and evidence flush;
- stable identity correlation across Windows SID, distro ID, VM lifecycle, boot epoch, PID namespaces, PID reuse and process ancestry;
- secure IPC from observer to Registrar, including authentication, replay prevention, message framing, queue limits and crash recovery;
- what the observer can prove about its own health without trusting self-reported health;
- effect of plugin installation and observer presence on the WSL service and the measured configuration.

Do not assume any capability merely because a Linux kernel feature exists upstream. Establish whether the relevant WSL kernel exposes/supports it, at what version, and whether the plugin's execution context can use it. If a point cannot be established from documentation/source, mark UNKNOWN and define the exact proof needed.

## Workstream C — alternatives and architecture comparison

Compare at least:
- D-f: WSL plugin + VM-root-namespace observer.
- D-c plus a separate trusted Windows-side collector, with a precise statement of which Linux-internal properties remain unobservable.
- A separately isolated observer VM or machine as a control only, not a substitute for testing the actual WSL configuration.
- A purpose-built external hypervisor/host observer, only if compatible with v0.3.10's actual environment and backed by primary evidence; otherwise reject as out of scope.
- D-e: remain BLOCKED.

For each, assess whether it can meet threat model B. Do not award PASS based on hashes, different authors, separate folders, separate distros, different Windows users, a successful plugin load, or a clean log alone.

## Workstream D — exact Stage 0A coverage

Use the frozen Stage 0A check groups and the 20-row matrix in the prior report (0.1–0.14 and 0.27–0.33). For every individual check, map:
- exact property;
- required event(s), including denial/failure;
- primary observer/source;
- whether that source is outside the same-user attacker's control;
- completeness/loss-detection method;
- evidence artifact and Registrar path;
- adversarial test that attempts to suppress/forge/reorder the evidence;
- verdict: potentially sufficient after proof / partial / no adequate source / BLOCKED.

Do not convert “no event observed” into “operation denied” without a positive observation of the attempted operation and its result. Distinguish Linux-internal attempts from Windows-visible effects.

## Workstream E — trust bootstrap and operational lifecycle

Provide a complete trust chain from clean host baseline to first WSL launch and every later update:
- source acquisition and authenticity;
- plugin binary identity and signature;
- installation/registration authority;
- observer executable and configuration pinning;
- Registrar trust and append-only evidence;
- independent Reviewer access and verification;
- update/revocation and rollback;
- startup ordering and fail-closed admission;
- shutdown, crash, interrupted run, reboot and recovery;
- how the system detects a same-user process that attempts to disable or bypass the observer.

Identify every bootstrap step where the observer is not yet active. If any covered check can occur before observation begins, define the required gate or conclude the design cannot cover that check.

## Workstream F — exact decisions and amendment delta

Provide:
1. A clear conclusion: E-5/D-f viable in principle, viable only with named prerequisites, or not demonstrated / BLOCKED.
2. A threat coverage matrix: same-user process, distro root, another distro, another Windows user, admin, SYSTEM, kernel, WSL service, plugin signer/maintainer.
3. The smallest owner decisions still required beyond the already-selected ВР-1 = Б.
4. Clause-by-clause proposed change list for AM1–AM5 and v0.3.10, with exact section/line references and rationale. This is a change map only; do not write replacement normative clauses.
5. A staged synthetic-data proof plan with objective pass/fail criteria. No tests are to be run now.
6. Explicit kill criteria: what finding means abandon D-f and remain BLOCKED rather than keep adding complexity.

## Evidence and source requirements

Use primary sources first:
- Microsoft Learn WSL Plugins documentation and WSL plugin API/header/source at a pinned commit/tag if possible.
- Microsoft WSL source and WSL2 kernel source/config at exact pinned revisions.
- Microsoft documentation for Windows service identities, code signing, registry ACLs, security boundaries, process access and event auditing.
- Linux kernel documentation/source for namespaces, ptrace, capabilities, eBPF, audit, tracepoints, cgroups and perf buffers/ring buffers.
- systemd documentation only where relevant to actual Stage 0A checks.

For every important technical claim:
- cite the exact URL and relevant symbol/section/line or source revision;
- separate documented fact [D], source-code observation [S], engineering inference [I], hypothesis [H], and UNKNOWN;
- distinguish current documentation from behavior that must be verified against a pinned WSL/kernel build;
- do not use secondary summaries when primary source exists;
- do not fabricate versions, APIs, symbols, event coverage or guarantees.

A claim that “distro root cannot interfere with VM-root observer” requires direct evidence or must remain UNKNOWN. A claim that “the plugin can observe all required events” requires an explicit event-to-source mapping and loss analysis, not an inference from the plugin launch API.

## Deliverable

Create exactly one new Russian-language Markdown report:

`V0310_E5_DF_THREAT_MODEL_DESIGN.md`

The report must be decision-grade, detailed, internally consistent, and include:
- executive conclusion;
- threat model and assumptions;
- trust-boundary diagrams;
- property/invariant table;
- D-f technical design and limitations;
- comparison with alternatives;
- full Stage 0A check coverage matrix;
- bootstrap/lifecycle design;
- threat coverage matrix;
- exact owner decisions;
- clause-by-clause amendment delta;
- staged proof plan and kill criteria;
- source register with pinned revisions and citations;
- execution/compliance statement.

Write in Russian. Do not create a replacement AM1–AM5 amendment and do not edit the existing report.

## Strict boundaries

This is a documentary, read-only research/design task.

PROHIBITED:
- any source-code or existing-document changes;
- any implementation, prototype, scripts, plugins, drivers or binaries;
- shell, CLI, PowerShell, WSL, Python, tests, security probes or commands to inspect the owner's computer or environment;
- creating/modifying Windows accounts, ACLs, services, registry entries, WSL distributions or configuration;
- installing packages, signing keys, certificates, plugins or tools;
- accessing credentials, API keys, provider accounts or production data;
- launching Claude/Codex through ATM or any real agent/provider integration;
- Stage 0A execution or admission;
- PR, merge, deployment or changes to architecture, README, register, status or owner decisions.

The only permitted repository change is the single new report file on this task branch. A separate prompt file already exists on the branch. Git commands may be used solely to publish this one report file and verify that publication; do not use shell/Git to inspect source, run probes, tests or alter anything else. If publication requires broader actions, stop and report the blocker.

## Required output/status

- Report status must be one of: `DESIGN COMPLETE — READY FOR INDEPENDENT REVIEW`, `DESIGN INCOMPLETE — BLOCKED`, or `DESIGN REJECTED — BLOCKED`.
- Do not call a design “ready” if a critical trust boundary, event coverage, evidence integrity or bootstrap step remains UNKNOWN.
- End with a concise list of what is proven, what is not proven, and what decision or proof is next.
- State clearly: Stage 0A remains CLOSED/FROZEN and BLOCKED; this task authorizes no environment action or execution.
