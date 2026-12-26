# Claude T3 — Final Step 3 reliability and evidence pass (R70)

## Assignment status

This is **T3**, the third and final Claude task in the current owner-authorized review cycle:

- T1: R68
- R1: R69
- T2: R70
- R2: R71 — Codex refused to perform the review; no technical report or verdict was produced. The launched review attempt consumes the R2 slot under the owner-approved cycle policy.
- T3: this task
- R3: one final independent Codex review remains.

Read the current authoritative policy before work:
1. `README.md`
2. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
3. `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
4. `prototype/README.md`

Use the current versions from `main` for policy. Do not rely on stale copies in the feature branch.

## Exact implementation baseline

Review and modify only the Step 3 implementation based on:

- R70 implementation commit: `aff8a63ee4f4e4cbe8b0b2da07f1b41c71e58c18`
- Feature branch: `prototype/step3-real-cli`
- R69 findings: `https://github.com/2255845/atm/blob/review/step3-r69/r69.md`
- R70 implementation report: `https://github.com/2255845/atm/blob/prototype/step3-real-cli/r70.md`

Before editing, verify the checked-out branch and HEAD. Do not rewrite history or force-push. Keep this task's implementation changes limited to the Step 3 files necessary to resolve concrete defects or improve reproducibility/evidence.

## Goal

Deliver the final, narrowly scoped reliability pass for the Step 3 CLI-adapter architecture. The product must remain fail-closed and auditable. This is ordinary software correctness and test-evidence work; do not design, describe, or implement ways to bypass safeguards.

The real-launch gate must remain disabled. Do not connect accounts, execute real tasks, invoke either CLI executable (including for version/help/probe tests), or attempt to enable real execution.

## Required work

1. Re-read R69 and inspect the actual R70 source and tests. Do not assume R70 report claims prove the fixes.
2. Recheck each R69 finding against the exact R70 code:
   - H1: account-wide exhaustion / uncertain quota state must never silently become launch-eligible after process exit, across databases, or after persistence failures. If durable recovery cannot be guaranteed, retain a permanent fail-closed condition for the affected account/agent and clearly document that no automatic recovery/unblock exists. A fresh process or fresh database must not turn unresolved evidence into AVAILABLE.
   - H2: stopped, cancelled, truncated, malformed, or incomplete provider output must not erase exhaustion evidence or be treated as a clean terminal result. Preserve an unresolved/suspected block whenever the evidence is insufficient.
   - H3a: fallback publication and the final handoff decision must be correctly ordered. Revalidate the authoritative state at the actual handoff boundary; uncertain or conflicting state must block. Tests must use deterministic synchronization, not timing-only sleeps.
   - H4: enforce strict physical record framing and JSON validity. Invalid bytes/whitespace, duplicate or contradictory fields, and contradictory assistant terminal records must not produce SUCCESS/COMPLETED.
   - M3: keep source syntax compatible with the project's declared Python 3.11+ minimum. Do not raise the minimum version.
3. Recheck relevant earlier concerns from R63, R65, and R67 for regressions, especially cancellation before process creation, output/input bounds, process cleanup, cross-process account coordination, event-history consistency, and strict provider-output parsing.
4. Inspect the R70 event-latch design carefully. Verify every possible production launch path checks the fail-closed continuity state and that no production GUI, environment variable, command-line argument, public API, or ordinary application path can set or clear it. Test-only controls must remain test-only and inaccessible to production dispatch. If this cannot be demonstrated safely, leave real launches disabled and explicitly report the limitation; do not weaken the gate.
5. Define exactly what is and is not known about supported provider output. Do not invent undocumented provider semantics. Keep unknown or unsupported structures fail-closed and document the limitation. Do not add speculative permissive parsing.
6. Add or adjust focused regression tests only where needed. Keep tests deterministic and bounded. Verify tests genuinely cover process boundaries/restarts where claimed.
7. Update `prototype/README.md` only if required to accurately document the resulting behavior and limitations. Do not rewrite historical reports.

## Test and evidence requirements

- Use only already available, owner-approved environments and interpreters. Do not install packages or alter Windows/WSL/system configuration.
- Run the full suite and the focused Step 3 tests on available supported Windows Python versions, including 3.14.11 and 3.15.3 if available.
- If Python 3.11 is unavailable, state that explicitly; perform syntax compatibility checks only where meaningful, and do not claim a runtime test.
- Record exact interpreter versions, commands, test counts, failures, errors, skips, warnings, and first-attempt failures. Do not omit a failed attempt merely because a later retry passed.
- Separate Windows runtime evidence from Linux stand-in evidence. Never present a stand-in as Windows verification.
- Do not claim real CLI integration was exercised: no CLI executable may be invoked in this task.
- Report precisely which tests are deterministic and what boundary they establish.

## Scope and Git rules

- No schema or Step 1/Step 2 changes.
- No dependency additions, package installations, credentials, provider-account access, production data, or system configuration changes.
- Do not enable real execution; `REAL_LAUNCHES_AVAILABLE` must remain false.
- Do not invoke Claude Code or Codex CLI executables, even for version/help/probe tests.
- Do not create, update, close, or merge a pull request. Do not merge, deploy, or start Step 4.
- Commit implementation changes to `prototype/step3-real-cli` only if tests and review of the diff support them. Do not modify unrelated branches, including `claude/project-thread-ak3u56`.
- Publish an English report as `r72.md` in the same feature branch in a separate report-only commit after the implementation commit. The report must identify both exact SHAs and clearly distinguish implementation changes from the report-only commit.
- If no code change is justified, do not manufacture one: publish a report-only commit that explains the verification and any unresolved limitations.

## Required report structure (`r72.md`)

1. Verdict for this implementation pass: `READY FOR FINAL INDEPENDENT REVIEW` or `NOT READY` (this is not an approval of Step 3).
2. Exact baseline, implementation SHA (if any), and report-only SHA.
3. A finding-by-finding R69 matrix: fixed / not fixed / not applicable, with file and test references.
4. R63/R65/R67 regression checks and any remaining risks.
5. Real-launch gate status and proof that no real CLI was invoked.
6. Provider-output compatibility contract and unknowns.
7. Exact test evidence, including all failed first attempts and environment limitations.
8. Explicit statement that Step 3 is not approved, real execution remains disabled, and final independent R3 review is still required.
9. Any owner decision required. Do not silently decide or expand scope.

Stop after publishing `r72.md`. Do not prepare or perform R3 yourself.
