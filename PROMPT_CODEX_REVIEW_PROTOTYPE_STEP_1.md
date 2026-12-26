# Codex Task — Independent Review of ATM Prototype Step 1

## Objective

Perform an independent, read-only technical review of the ATM prototype Step 1 implementation at the exact GitHub revision:

- Repository: `2255845/atm`
- Branch: `main`
- Review target commit: `cda14016cce3864569b22f2703d738eccf94aaa7`

Review the implementation against the original Step 1 task, not against an imagined future architecture. The prototype is an experimental educational project outside the approved v0.3.10 implementation stages. This review does not authorize Step 2, Stage 0A, real-agent integration, or any production use.

## Authority and boundaries

**Allowed**
- Read the target commit and its files from GitHub using available read-only access.
- Inspect the original task prompt `PROMPT_CLAUDE_PROTOTYPE_STEP_1.md`, the implementation under `prototype/`, and its tests and documentation.
- Run tests only if the exact target revision is already available in a disposable review copy outside `D:\gh\projects\`; use an already installed Python interpreter and the documented standard-library test command.
- Publish one concise English review report as `r47.md` in the repository root, following the owner's standing instruction that numbered reports are published to GitHub.

**Not allowed**
- Do not edit, format, refactor, fix, or commit any implementation or test files.
- Do not modify `D:\gh\projects\ATM`; its local checkout is known to be behind the review target. Do not fetch, pull, checkout, reset, merge, or otherwise synchronize that checkout.
- Do not modify `D:\gh\projects\_AI_TEAM` or any other path under `D:\gh\projects\`.
- Do not install/update packages, create a virtual environment, use package managers, or change Windows, PowerShell, WSL, PATH, registry, services, security settings, or environment variables.
- Do not run real Claude Code or Codex agents, inspect credentials, call provider APIs, or access real projects/data.
- Do not execute Stage 0A or connect any real-agent adapter.
- Do not start Step 2 or make implementation changes based on findings.
- Do not claim that tests passed unless you personally ran them against the exact target commit.
- If the exact target revision cannot be inspected safely, stop and report the limitation; do not substitute a different revision.

## Review scope

Review the complete Step 1 implementation, including every file under `prototype/`, not only the report. Assess at least:

1. **Task lifecycle and invariants**
   - Are all allowed and forbidden transitions enforced?
   - Can any code path mark unfinished, blocked, interrupted, or failed work as completed?
   - Are task fields and terminal states internally consistent?

2. **SQLite persistence and event journal**
   - Are task mutations and corresponding events truly atomic?
   - Is event history append-only through the supported API and database constraints/triggers?
   - What happens on transaction failure, database reopen, invalid database files, and interrupted operations?
   - Are there integrity or recovery gaps that matter even for this deliberately small prototype?

3. **Quota safety**
   - Are available, confirmed exhausted, suspected exhaustion, and unknown states kept distinct?
   - Do all blocked states fail closed, preserve unfinished work, and record the reason and observation?
   - Is reset/countdown information shown only when a reliable reset timestamp was explicitly supplied?
   - Can an expired reset accidentally be treated as proof that the agent is available?
   - Are observations and limitations documented honestly?

4. **Orchestration and emulators**
   - Is dispatch restricted to the assigned emulator, with no automatic fallback?
   - Can emulator exceptions or invalid outcomes corrupt task state?
   - Do the emulators remain ordinary in-process test doubles without process, filesystem, or network access?

5. **Isolation and safety claims**
   - Check the actual implementation and tests, not just the report's claims.
   - Distinguish a test that detects selected Python-level operations from a genuine security boundary or OS-level sandbox.
   - Identify any misleading assurance or untested assumption.

6. **Tests and documentation**
   - Do tests cover the original acceptance criteria and meaningful failure cases?
   - Are there missing edge cases, weak assertions, or tests that pass without proving the stated invariant?
   - Do README and Step 1 report accurately describe the code and its limitations?

7. **Scope compliance**
   - Compare the repository changes associated with Step 1 against its original prompt.
   - Note the already-known root-level `r43.md` report as a scope deviation under the owner's standing reporting instruction; do not treat this report-only exception as permission for other unrelated changes.
   - Do not review or modify unrelated documents as part of this task.

## Important owner decision for future real-agent work

The owner has since decided that, for a **real agent**, unavailable/unknown quota telemetry must produce a warning and require a separate explicit owner approval for **each individual launch**. Without that approval, launch is blocked. No automatic fallback is allowed. This decision does not add real-agent functionality to Step 1: the current emulator-only prototype should remain fail-closed for unknown quota unless the owner explicitly directs otherwise. Assess whether the documentation records this later decision as a prerequisite for Step 2; do not implement it.

## Review method and severity

- Review the exact commit above. State the actual revision inspected.
- Prefer concrete, reproducible findings with file paths, line numbers, impact, and a minimal scenario.
- Classify findings as **Critical**, **High**, **Medium**, **Low**, or **Informational**.
- Separate confirmed defects from risks, design limitations, and recommendations.
- Do not invent findings to fill a category. If no finding exists in a category, say so.
- If tests cannot be run against the exact revision without changing the protected local checkout or installing anything, perform the static review and clearly mark runtime verification as not performed.
- Give an overall verdict: **Accept**, **Accept with conditions**, or **Reject pending fixes**. Explain the decision briefly.
- State explicitly whether Step 1 meets its original acceptance criteria and list any blockers before Step 2.

## Report

Publish `r47.md` in the repository root, in English. Include:

1. Review date, reviewer, exact commit SHA, and scope.
2. Overall verdict and concise executive summary.
3. Findings table: ID, severity, file/line, evidence, impact, recommended action.
4. Lifecycle, persistence, quota, orchestration, isolation, tests, and documentation assessment.
5. Tests personally run, exact command/interpreter/results, or a clear statement that runtime tests were not run.
6. Confirmed scope deviations and unresolved risks.
7. Whether Step 1 should be accepted and the specific conditions, if any, before Step 2.
8. Confirmation that no implementation files, local project directories, system settings, packages, real agents, real projects, or Stage 0A were changed or accessed.

Do not change code, do not start Step 2, and stop after publishing the report. Wait for the owner's decision.
