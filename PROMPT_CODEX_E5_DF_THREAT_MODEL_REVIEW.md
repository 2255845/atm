# Codex Independent Review — E-5 / D-f Threat Model Design

## Assignment

Independently review Claude's report:

`V0310_E5_DF_THREAT_MODEL_DESIGN.md`

on branch `analysis/v0310-e5-df-threat-model`.

Review the report against:
- approved ATM v0.3.10 baseline on `main`, commit `90727fdbfe733ed104773ba6713a6b16731696b6`;
- canonical root `README.md`;
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`;
- the frozen Stage 0A plan only where exact check semantics are needed;
- Claude's report and its cited primary sources.

Do not access `_AI_TEAM`.

The owner has selected **ВР-1 = Б**: the independent repeat must detect intentional interference by a process under the same Windows account, including root inside the checked WSL distribution. Do not weaken this threat model.

## Main review question

Is Claude's conclusion that D-f is rejected for standard WSL technically justified by the evidence actually established, or does the report overstate a plausible attack path as a proven capability?

This distinction is critical. In particular:
- The report shows distro launch paths using `CLONE_NEWNS | CLONE_NEWPID | CLONE_NEWUTS` (and related flags), without `CLONE_NEWUSER` in the cited call sites.
- It infers that distro root therefore has the relevant capabilities in the initial user namespace and can load a kernel module / alter the shared kernel.
- The report itself admits that relevant initialization/privilege-dropping source was not read completely and that full effective/bounding capabilities are UNKNOWN.
- Kernel config at tag `linux-msft-wsl-6.18.58.1` has `CONFIG_MODULES=y`, `CONFIG_MODULE_SIG` unset, `CONFIG_SECURITY_LOCKDOWN_LSM` unset, and `CONFIG_KEXEC_FILE=y`.
- Those kernel build options alone do not prove that the distro's root process can successfully exercise the required capability in the running WSL environment.
- Microsoft's WSL security model says distributions are not security boundaries from the Windows host or other distributions for the same user, but assess carefully what that statement does and does not prove about an observer in the VM root namespace.
- Determine whether there are documented or source-established restrictions on distro root capabilities, module loading, kexec, BPF, tracing, access to the initial user namespace, or shared VM resources that materially affect the report's conclusion.

Do not execute any attack or probe. Documentary reasoning only.

## Required review dimensions

1. **Threat model fidelity**
   - Is ВР-1 = Б applied consistently?
   - Are same-user process, distro root, another distro, another Windows user, admin, SYSTEM, Windows kernel, WSL service and plugin signer correctly separated?

2. **Core D-f claim**
   - Reconstruct the complete launch and privilege setup from the pinned WSL 3.0.5 source, not just two clone call sites.
   - Follow the process from VM init through distro init, including UID/GID, capabilities, capability bounding set, securebits, namespaces, seccomp, LSM, cgroups, chroot, system distro and any privilege drops.
   - Pin exact files, commit/tag and line ranges.
   - Establish which operations distro root can actually perform in the initial user namespace.
   - Distinguish:
     a. Microsoft says WSL distro is not a security boundary;
     b. same-user Windows host access;
     c. cross-distro influence;
     d. ability to modify the shared kernel or tamper with a VM-root observer.
   - If the key capability is not established, classify it UNKNOWN. Do not treat absence of `CLONE_NEWUSER` in one call site as proof of all effective capabilities.

3. **Kernel configuration and runtime**
   - Independently verify all cited config options at the exact pinned tag/commit.
   - Correctly interpret module signature, lockdown, kexec and BPF settings.
   - Distinguish build-time configuration from runtime policy and actual privilege.
   - Check if WSL kernel source has relevant restrictions/patches.

4. **Plugin model**
   - Verify plugin registration, signature validation, signer pinning, load context, event callbacks, ExecuteBinary and failure behavior against pinned WSL source.
   - Separate what the API guarantees from what a proposed custom observer would need to implement.
   - Identify any claims based on partial source reads.

5. **Bootstrap, coverage and evidence**
   - Is the observer startup ordering argument accurate?
   - Is every required Stage 0A check mapped to actual observable events and outcomes?
   - Are “no event” and “denied” correctly distinguished?
   - Are loss detection, evidence sealing, run identity and registrar independence realistic?
   - Check the 20-row count and categories against the exact frozen plan; report any numbering or mapping errors.

6. **Alternative architectures and owner decisions**
   - Does D-c really cover only Windows-visible facts?
   - Is separately managed VM the only documented alternative, or are other viable boundaries omitted?
   - Are owner decisions РВ-1/РВ-2 the smallest necessary set?
   - Does the report inadvertently propose changes outside the scope of AM1–AM5/v0.3.10?

7. **Source quality**
   - Every decisive statement must be traceable to a primary source with exact revision and line/section.
   - Identify outdated, contradictory, wrong-version, weak, or secondary citations.
   - Verify the report's date/version assertions, including WSL 3.0.5 and kernel 6.18.58.1.
   - Specifically check the report's note that the config file header still names 6.18.52.3.

8. **Task compliance**
   - Report says a shell command `true` was accidentally run despite the prohibition on shell/CLI commands. Record this as a confirmed task-scope deviation, not a harmless non-event.
   - Determine whether any other prohibited action is evidenced.
   - Distinguish the explicitly permitted Git publication commands from prohibited inspection/probe commands.

## Required verdict

Use exactly one:
- `APPROVED`
- `APPROVED WITH NOTES`
- `CHANGES REQUIRED`
- `REJECTED`

A report that concludes D-f is impossible/rejected while the decisive privilege path remains UNKNOWN should not receive APPROVED. Likewise, do not demand a live exploit or environment test where the task explicitly prohibited it; instead require a correctly bounded documentary conclusion and exact proof obligations.

## Deliverable

Create exactly one new Russian-language Markdown report:

`CODEX_E5_DF_THREAT_MODEL_INDEPENDENT_REVIEW.md`

It must include:
- verdict and concise executive summary;
- independently verified facts vs inferences vs UNKNOWN;
- detailed assessment of the root/capability/kernel-modification claim;
- corrections to any overclaims or factual errors;
- review of the Stage 0A matrix;
- source-by-source verification and exact revision/line references;
- task-compliance findings;
- required changes, if any;
- explicit statement that Stage 0A remains CLOSED/FROZEN and BLOCKED.

Do not edit Claude's report. Do not edit any other existing file. Do not implement anything. Do not select or approve a target architecture on behalf of the owner.

## Strict boundaries

- Documentary read-only review only.
- No shell, CLI, PowerShell, WSL, Python, tests, probes or commands against any machine.
- No accounts, ACLs, registry, services, distributions, packages, keys, plugins, binaries or environment changes.
- No credentials, provider accounts, production data or spending.
- No ATM agent launch or real Claude/Codex CLI invocation.
- No Stage 0A activity, PR, merge, deployment, architecture or policy edits.
- The only permitted repository change is the single new review report on this branch. Git commands may be used solely to publish that report and verify publication. If any broader action is needed, stop and document the blocker.

## Compliance

State exactly what sources were fully read, partially read or not read. Do not claim a complete source audit if it was not performed. Distinguish evidence found from evidence merely not found.
