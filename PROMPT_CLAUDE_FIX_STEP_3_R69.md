# PROMPT — Claude T2: Fix R69 findings in ATM Step 3

## Assignment and authority

You are the implementation agent (Claude). This is **T2**, the second Claude task in the owner-authorized review cycle: R68 (T1) → R69 (R1) → this task (T2) → independent Codex review (R2).

Read the current canonical policy before acting:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

Use the current versions from `main`; do not rely on stale copies in the feature branch.

## Exact target

- Repository: `2255845/atm`
- Implementation to fix: `3cda61c722319878afdc7c6299bb143e8962a79d`
- Branch: `prototype/step3-real-cli`
- Independent review: `review/step3-r69/r69.md`
- R69 verdict: **CHANGES REQUIRED**
- Preserve Step 1 and Step 2 accepted behavior and all existing owner policy.

Do not modify `main`, merge, deploy, open/update/close a PR, or start Step 4. Do not invoke either real CLI executable (including help/version), do not launch a real task, do not access provider accounts or credentials, and do not change Windows/system settings or install packages. The existing authorized work session may be used to perform this assignment; do not spawn Claude/Codex CLI as a test subject. Keep `REAL_LAUNCHES_AVAILABLE = False` and Codex real execution blocked.

## Required fixes

Read R69 in full and address every finding below. Do not weaken fail-closed behavior or merely change tests/wording to hide a failure.

### H1 — durable account-wide exhaustion block is lost after all processes exit (HIGH)

R69 reproduced:
- With no active run, account-root writes denied, SQLite writable: process P records exhaustion in DB A; process Q on DB B sees a temporary suspected block while P is alive; after both exit, a new process opening B sees UNKNOWN.
- With journal insertion failure, both A and B can become UNKNOWN after all processes exit.
- The named event latch is volatile and exists only while a process handle survives. Per-dispatcher memory is also volatile.

Implement a genuine fail-closed continuity rule across databases and process restarts. A fresh process/database must never admit a launch when prior exhaustion may have been lost. If durable shared publication cannot be established, persist an independently verifiable blocking record before returning; if no durable mechanism can prove continuity, block admission as UNKNOWN/UNRESOLVED rather than treating absence as AVAILABLE/UNKNOWN-acceptable. Do not claim that a process-local event or one database's journal is account-wide durable.

Add regression tests that reproduce the exact sequence and check **database B first** in a fresh process after all handles close, both:
1. account-root shared-file publication denied, journal A writable;
2. shared-file publication denied and journal insertion fails/rolls back.
Also test a second database/process cannot bypass the block. Make the guarantee explicit and accurate in comments/docs.

### H2 — stopped/incomplete provider output can clear the block (HIGH)

R69 found that `interpret_stopped` bypasses normal stream sequence/consistency validation. Contradictory or incomplete stopped streams (e.g. timeout with multiple ANSWER records, error then ANSWER, empty stream, or rate-limit-only stream) can settle INTERRUPTED with quota UNKNOWN and remove the claim. Output truncation/loss already produces a block in one tested case.

Unify validation so stopped streams cannot be less restrictive than the same malformed/contradictory stream on normal exit. A stop must never award SUCCESS. Distinguish a proven pre-start refusal from a process that may have started and whose output is incomplete. When evidence may have been lost, retain a durable blocking unresolved/suspected state in both the current journal and account-wide mechanism. Test both journal and second-database outcomes.

### H3a — fallback exhaustion publication races final launch gate (HIGH)

R69 held account_guard and a store transaction while another dispatcher timed out acquiring the guard and published a fallback JSON file. That publication completed after the launcher's final quota read but before simulated resume; the final gate did not reread it.

Ensure every exhaustion publication path, including fallback after guard-acquisition failure, is ordered against the final admission/handoff gate. If ordering cannot be established, admission must remain blocked. Add a deterministic synchronization test for the interval between final quota read and simulated resume, covering ordinary and fallback publication. Do not use sleep-only probabilistic tests.

### H4 — invalid physical output record can complete a task (HIGH)

R69 demonstrated a valid ANSWER followed by a vertical-tab byte (0x0B) can be treated as SUCCESS because `bytes.strip()` removes it, although vertical tab is not valid JSON whitespace. Also reject unsupported contradictory event forms, including an assistant record with `is_error=true` followed by ANSWER, unless the approved provider contract explicitly permits them.

Strictly validate physical JSONL framing and each record. Reject invalid bytes/whitespace and unsupported event sequences as AMBIGUOUS/UNRESOLVED, never SUCCESS. Add a negative end-to-end settlement test proving no COMPLETED task is recorded for the vertical-tab case and test the assistant-error contradiction.

### M3 — Python 3.11 compatibility (MEDIUM)

The project policy retains Python 3.11+ minimum. R69 identified an f-string expression in `prototype/tests/test_real.py` (around line 857) containing a backslash in a bytes literal, which is invalid syntax before Python 3.12. Rewrite compatibly with Python 3.11 without raising the minimum. If Python 3.11 is installed in the approved environment, run the full suite there; otherwise state clearly that syntax compatibility was inspected but runtime testing was unavailable. Do not install Python.

## Regression scope

- Recheck R63, R65, R67 and R69 findings, including quota persistence, cancellation plus failed persistence, cross-database visibility, history ordering, ticket deadline at actual handoff, account mutex, short prompt writes, output cap and malformed provider records.
- Preserve all owner-approved quota semantics: no automatic reset, no inferred reset time, no fallback agent, unknown quota blocks absent explicit per-launch owner approval, and no one-agent mode without direct owner authorization.
- Preserve strict provider-output parsing. Do not invent undocumented Claude/Codex output semantics. Version-specific provider schema/fixtures remain a prerequisite before any real execution.
- Preserve Step 1/2 behavior, schema and accepted GUI gate unless a narrowly justified compatibility fix is necessary.
- Do not silently relax the Python 3.11+ minimum.

## Verification

Run the available Windows test suite on installed Python 3.14.11 and 3.15.3, using exact commands and recording interpreter versions:
```text
python -B -W error -m unittest discover -s tests -t .
python -B -W error -m unittest tests.test_real
python -B -W error -m unittest -v tests.test_gui.GuiTest.test_real_mode_is_shown_as_disabled_and_cannot_be_started
python -B -W error -m unittest -v tests.test_real.RunTest.test_account_guard_covers_other_processes
```
Run targeted new tests separately as useful. No package installation. Report every failure, error, skip and warning; do not omit failed first attempts. Tests must include deterministic cross-process/restart and handoff-race regressions, not only mocked single-process checks.

## Git and report

- Work only on `prototype/step3-real-cli`.
- Commit implementation changes and push the branch.
- Publish a complete English report as `r70.md` on the same branch in a separate report-only commit after the implementation commit.
- Report exact implementation SHA, parent, changed files, findings disposition, test commands/results per interpreter, Python 3.11 status, any limitations and safety confirmation.
- State explicitly that no real CLI was invoked and no real task was launched.
- Do not create or modify any PR. PR #2 is closed and unmerged; leave it untouched.
- Do not update historical reports.
- Stop after publishing `r70.md`. Do not begin another task or review.

## Completion response

Report that R70 is complete and provide the implementation SHA and report path. Do not claim acceptance; Codex must independently review it.