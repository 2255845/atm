# PROMPT_CLAUDE_READINESS_AUDIT_STEP_3.md

## Purpose

Perform a **read-only readiness audit** for the first real CLI execution through ATM after Step 3 received R1 status APPROVED WITH NOTES.

This is an audit only. Do not modify source, documentation, tests, branches, settings or system configuration. Do not launch any CLI executable or any task. The goal is to identify concrete blockers and define the smallest safe next step—not to keep extending the prototype or to authorize execution.

## Canonical policy

Read the current versions from `main` before starting:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `AI_TEAM_MANAGER_SECTION_STATUS.md`
- `ATM_DOCUMENT_REGISTER.md`
- `prototype/README.md`

Current `main` policy is authoritative. Do not rely on stale branch copies.

## Exact source baseline

Repository: `2255845/atm`  
Step 3 implementation reviewed: `6532a63d2fad6949a9c72a468ace27b983c3467a`  
Claude implementation branch: `prototype/step3-real-cli`  
Independent R1 report: `review/step3-r1/r1.md`  
R1 verdict: **APPROVED WITH NOTES**.

Inspect actual source at the exact implementation SHA, not only reports. Verify current branch heads before making claims. Do not modify any branch.

## Required audit areas

Produce a prioritized readiness assessment covering:

### 1. Owner authorization and launch trust boundary
- What currently authorizes a real launch, where that authority is created, validated, consumed and persisted.
- Whether the owner identity/approval is genuinely authenticated or merely represented by a constructible object/ticket.
- Whether a GUI, API, test helper, constructor, environment variable, command-line argument or direct Python call can create or bypass authorization.
- What minimum owner-controlled approval mechanism is missing before real launch could ever be enabled.
- Do not design or implement a bypass. Explain trust boundaries and required properties only.

### 2. Quota integrity and cross-process safety
- Assess R73 announcement/token protocol, event lifetime, fail-closed behaviour, journal/account persistence, independent databases, restarts and error handling.
- Distinguish what R1 actually tested from untested assumptions.
- Explain the limits of Windows named events/mutexes and local files/SQLite for account-wide coordination.
- Identify any remaining scenario where a process could launch using stale or unknown quota state.
- Treat quota exhaustion, suspected exhaustion and unavailable quota data as distinct states. Unknown must not be silently treated as available.

### 3. Process isolation and lifecycle
- Assess sandbox boundary, executable identity/pinning, workspace ownership, process tree/job handling, cancellation, timeout, cleanup, crash recovery, concurrency and account locking.
- Identify guarantees actually enforced by code versus documentation or test doubles.
- Identify OS/API assumptions and unsupported failure modes. Do not attempt to induce system failures.

### 4. Provider/CLI contract
- Review adapter parsers and supported output assumptions for Claude Code and Codex.
- Determine whether genuine version-specific provider output fixtures/contracts are present and evidenced.
- Do not invoke either CLI, including version/help/probe. Do not infer undocumented provider semantics.
- Identify the minimum safe contract/fixtures required before any adapter can be considered production-ready.

### 5. Test and platform evidence
- Verify test commands/results available in reports and the exact implementation.
- Distinguish independent Windows execution from Linux stand-ins, mocks, synthetic output and injected faults.
- State Windows/Python versions actually tested and gaps, including Python 3.11 minimum compatibility.
- Identify missing tests that materially block a first real launch. Do not run real agents.

### 6. Step 3 R1 Low notes
- Check whether README's description of the GUI trigger is still inaccurate.
- Check whether the fault-injection test's stated coverage matches what it actually injects.
- Treat these as documentation/test-evidence notes; do not fix them in this audit.

## Required output

Create a concise but technically specific English report with:

1. **Overall status**, using one of:
   - NOT READY
   - CONDITIONALLY READY FOR A SEPARATE CONTROLLED PILOT DECISION
   - READY FOR OWNER DECISION
   Do not use READY to imply permission to launch.

2. A table of readiness areas with status: PASS / PARTIAL / BLOCKED / NOT VERIFIED.

3. Findings ordered by severity:
   - Critical blockers
   - High risks
   - Medium gaps
   - Low notes

4. For each finding:
   - precise source path/function and line references at the exact SHA;
   - evidence and reproduction/verification method;
   - actual demonstrated consequence vs plausible but unproven risk;
   - minimum required remediation or decision;
   - whether it can be addressed in code, policy, environment or provider evidence.

5. **Smallest safe next step**: recommend one narrowly scoped next action, not a broad roadmap. State whether more code is justified or whether a separate owner decision is the real blocker.

6. **Explicit launch boundary**: confirm real execution remains disabled, no real CLI was invoked, no real task was launched, and this audit grants no permission to enable or use real agents.

## Git/report discipline

- Read-only with respect to source and all existing branches.
- Publish one separate English report-only file named `step3-readiness-audit.md` on a new branch `audit/step3-readiness` created from exact SHA `6532a63d2fad6949a9c72a468ace27b983c3467a`.
- Do not change `main`, implementation/review branches, PRs or any existing report.
- The audit branch must contain exactly one commit ahead of the specified SHA and exactly one changed file: `step3-readiness-audit.md`.
- Do not modify source, README, tests or policy documents.
- If the report cannot be completed without running a CLI or changing the environment, stop and document the limitation.

## Prohibited actions

- No Claude Code or Codex CLI executable invocation, even version/help/probe.
- No real task execution through ATM.
- Do not enable or modify `REAL_LAUNCHES_AVAILABLE`.
- No package/Python installation, system configuration changes, credentials, production projects or data.
- No merge, PR, deployment or new implementation cycle.
- Do not prepare follow-up implementation tasks automatically.

Stop after publishing the report and provide its link.