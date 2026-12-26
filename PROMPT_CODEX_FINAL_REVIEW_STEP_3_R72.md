# PROMPT_CODEX_FINAL_REVIEW_STEP_3_R72.md

## Role and review slot

You are Codex, performing **R3: the third and final independent review attempt** in the owner-authorized cycle:
T1 R68 → R1 R69 → T2 R70 → R2 R71 (refused; consumed the slot) → T3 R72 → **R3 now**.

This is a read-only review. Do not implement fixes, edit source files, weaken controls, or suggest ways around restrictions. Assess software correctness, reliability, evidence quality, and whether the current implementation is safe to keep disabled pending owner decisions.

Read the current canonical policy from `main` before reviewing:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

The owner policy on `main` takes precedence over stale copies on the feature branch.

## Exact review target

- Repository: `2255845/atm`
- Implementation branch: `prototype/step3-real-cli`
- Exact implementation commit: `1e75847636fbf858e6685c7711a4e40eb128182e`
- R72 report: `r72.md` on `prototype/step3-real-cli`
- R70 baseline: `aff8a63ee4f4e4cbe8b0b2da07f1b41c71e58c18`
- Your review branch is based directly on the exact R72 implementation commit. Do not review a moving branch head as the implementation baseline.

Inspect the actual source and tests. The report is evidence to verify, not proof.

## Review scope

Give an independent verdict on whether R72 is ready to be considered for owner review. Focus on these concrete questions:

1. **R69 H1 — quota evidence across processes and restarts.**
   - Verify the account-wide record, fallback files, process-local latch, named Windows events, journal recovery, and behaviour after all ATM processes exit.
   - Pay special attention to the reported residual case: if both shared-event operations fail (resetting the continuity event and setting the unrecorded-limit event), can another already-running ATM process retain a stale continuity proof and proceed as though no limit was lost?
   - Establish exactly what other databases/processes can observe in that failure case. Distinguish a demonstrated defect from a theoretical concern.
   - Check whether the implementation's stated fail-closed guarantee is accurate under file-write, read-back, mutex, and Windows API failures.

2. **R69 H2 — incomplete or stopped provider output.**
   - Verify that timeout, cancellation, output truncation, malformed records, contradictory records, reader errors, and ATM-initiated termination cannot produce a clean successful result or erase quota evidence.
   - Check both the parser and the path from process result through settlement, journal, and account-wide state.

3. **R69 H3a — publication versus final handoff.**
   - Inspect the account guard, fallback publication, both launch gates, and synchronization tests.
   - Verify whether a newly published block is either observed before the process can run or is not reported as durable until the in-flight handoff has completed.
   - Check error paths where lock acquisition or event/file operations fail.

4. **R69 H4 — physical output framing and contradictory JSON.**
   - Verify invalid bytes, invalid JSON whitespace, duplicate keys, malformed trailing records, and contradictory terminal events cannot yield SUCCESS/COMPLETED.
   - Check that the full output is validated, not just a successful prefix.

5. **Earlier regressions.**
   - Recheck the relevant R63/R65/R67 issues: cancellation before process creation, output/input bounds, complete prompt writes, process and pipe cleanup, sandbox cleanup, account-wide coordination, event-history consistency, quota evidence preservation, strict provider field validation, ticket expiry at handoff, and Python 3.11+ syntax compatibility.
   - Check that R72 did not introduce regressions in Step 1 or Step 2.

6. **Launch gate and scope.**
   - Verify `REAL_LAUNCHES_AVAILABLE = False` remains unconditional in production code and there is no production GUI, environment, CLI argument, or public API path that enables real execution.
   - Verify Codex remains blocked.
   - Confirm no real CLI executable or real task is invoked by the test evidence.
   - The tests may use fake child processes. Do not launch a real Claude Code or Codex CLI, including version/help probes.

7. **Provider compatibility and evidence.**
   - Verify the report clearly distinguishes known provider formats from unverified assumptions.
   - Do not invent provider schema semantics. If genuine provider output is not evidenced, say so and assess whether conservative rejection is correct.
   - Assess the reported Windows test commands/results and deterministic synchronization claims. State which evidence you independently reran and which you only inspected.
   - Python 3.11 is the declared minimum. If Windows Python 3.11 is unavailable, state that explicitly; do not install anything.

## Boundaries

- Read-only review. No source changes, fixes, PR, merge, deploy, package installation, system configuration changes, credential access, or real CLI launch.
- Do not alter other branches.
- Do not treat an implementation report or passing test count as proof without source-level inspection.
- Do not propose disabling, weakening, or bypassing existing controls. Identify correctness gaps and explain their observable impact.
- No extra review cycle or follow-up fix is authorized. This is the final R3 attempt under the current owner-approved cycle.

## Required report

Publish an English report-only file named `r3.md` on your assigned review branch, with a separate report-only commit. Do not modify the implementation commit or any source file.

Include:
1. Exact implementation SHA reviewed.
2. Verdict using only the canonical statuses: `APPROVED`, `APPROVED WITH NOTES`, `CHANGES REQUIRED`, or `REJECTED`. Use `UNRESOLVED` only to describe an incomplete review attempt, not as a final status.
3. A finding matrix for H1, H2, H3a, H4, and earlier regressions. Each finding must include severity, reproducible scenario or evidence, affected code paths, and impact. If no issue is found, explain the checks supporting that conclusion.
4. A separate assessment of the double-event-failure scenario and the precise limits of the fail-closed guarantee.
5. Launch-gate status and confirmation that no real CLI was invoked.
6. Exact test commands, Python versions, platform, results, warnings, skips, failures and errors; distinguish independently rerun evidence from report-only evidence.
7. Remaining risks and owner decisions still required.
8. Explicit statement: this is the final R3 review attempt; no additional fix/review cycle, real execution, merge, or deployment is authorized by this task.

Stop after publishing the report. Do not start another review or request a new cycle.