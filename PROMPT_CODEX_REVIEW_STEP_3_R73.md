# PROMPT_CODEX_REVIEW_STEP_3_R73.md

## Review slot and authority

The owner explicitly started a new Step 3 correction/review cycle. This is **R1**, the first Codex review attempt in that cycle, reviewing Claude T1 (R73).

The cycle is T1 Claude → R1 Codex → T2 Claude → R2 Codex → T3 Claude → R3 Codex. Every launched review attempt consumes its slot, including refusal, interruption, tool failure or UNRESOLVED. Do not start another review or correction task. After this review, report only.

Before reviewing, read current policy from `main`:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

Current `main` policy takes precedence over stale branch copies.

## Exact revision

Repository: `2255845/atm`  
Review branch: `review/step3-r1`  
Exact implementation commit: `6532a63d2fad6949a9c72a468ace27b983c3467a`  
Implementation branch: `prototype/step3-real-cli`  
Claude report: `r73.md` on the implementation branch.

The review branch was created directly from the exact implementation SHA above. Do not update it from the implementation branch. Do not change source code.

## Review objective

Perform an independent, evidence-based review of the R73 implementation against R3 findings and the R73 task. This is a software correctness and reliability review. Do not propose or test ways to bypass safeguards.

Inspect the actual source, full relevant diff from R72 implementation `1e75847636fbf858e6685c7711a4e40eb128182e`, test code, and R73 report. Do not treat passing tests or Claude's conclusions as proof.

### Priority 1 — R3 H1: process-wide quota block visibility

Independently verify the new process announcement/token protocol in `prototype/atm_proto/process.py`:
- Exact Windows event creation parameters, especially manual-reset vs auto-reset and initial state.
- Whether exactly one first process consumes the token; all later processes reliably set and verify the shared `several` event.
- Whether a second process can ever become capable of reporting a limit before the first process has withdrawn its continuity proof.
- Whether event handles remain valid for the required lifetime, and what happens on process exit/restart.
- Whether every event wait result other than documented signaled/timeout is fail-closed; mutex WAIT_ABANDONED handling must remain distinct and correct.
- Whether event creation, SetEvent/ResetEvent, readback and handle failures all fail closed.
- Whether any already-running dispatcher can retain stale AVAILABLE/continuity after a reporter cannot write either shared file and cannot change either event.
- Whether a launch already between final check and resume is properly serialized with a quota report.
- Whether any constructor, GUI inspection, recovery, or other path can use/report quota without successfully announcing itself.

Review the new cross-process tests for real Windows named-object behaviour, deterministic synchronization, independent databases, failure injection, reporter lifetime and post-restart outcomes. Identify any missing race or test that could still permit stale admission. Distinguish injected failures from actual Windows subsystem failures.

### Priority 2 — R3 H1: failed event reads

Verify `is_set`, `latch`, `continuous`, `account_guard`, and `wait_for_handoff`:
- WAIT_OBJECT_0 and WAIT_TIMEOUT are the only valid event-wait outcomes.
- WAIT_FAILED and all unexpected values must never mean “not set”.
- Mutex WAIT_ABANDONED may be accepted only as a mutex outcome and must be handled correctly.
- A failed read of continuity, several, or unrecorded state must deny launch.
- No infinite retry on a permanent error. A bounded retry policy is not required if the implementation instead returns a fail-closed error.

### Priority 3 — Medium: ambiguous provider errors

Verify that any error or contradictory/incomplete terminal result cannot settle as FAILED or SUCCESS and that, after a process may have run, ambiguity preserves suspected quota state in the account and journal. Inspect Claude and Codex adapter paths and the R3 synthetic fixtures. Do not infer genuine provider semantics. Confirm the report clearly labels provider output as unverified.

### Regression scope

Check only relevant regressions from R63/R65/R67/R69:
- stop/truncation/malformed output cannot erase quota evidence or produce false success;
- publication/final-handoff ordering;
- cancellation before resume and ticket expiry;
- strict physical record framing and complete stream validation;
- output limits, short writes, reader errors and cleanup;
- event-history consistency and cross-process account guard;
- strict provider field validation and Python 3.11+ syntax.

Confirm Step 1 core/schema/state machine and Step 2 GUI/controller semantics were not modified.

## Test evidence

Independently inspect R73's exact Windows test commands/results and test implementation. If the current approved Windows environment is available, rerun the full suite and focused tests on installed interpreters only. Do not install Python or packages. If rerunning is not possible, say so plainly and assess the report evidence without claiming independent execution.

Python 3.11 Windows availability must be stated accurately. Do not treat Linux stand-ins as Windows evidence.

## Safety boundary

- Do not invoke Claude Code or Codex CLI executables, including version/help/probe.
- Do not launch any real task through ATM.
- Do not enable or modify `REAL_LAUNCHES_AVAILABLE`.
- Do not install packages, change system settings, access credentials or production projects/data.
- Use source inspection, synthetic fixtures and safe tests only.
- Do not modify source files, implementation branch, `main`, PRs or any other branch.

## Verdict and report

Use the current canonical review statuses:
- `APPROVED`
- `APPROVED WITH NOTES`
- `CHANGES REQUIRED`
- `REJECTED`

If evidence is insufficient, use `CHANGES REQUIRED` or clearly explain unresolved status; do not imply acceptance.

Publish a separate English report-only file named `r1.md` on `review/step3-r1`. Include:
- exact implementation SHA reviewed;
- verdict;
- findings with severity, precise file/function/line references, reproducible scenario and impact;
- disposition of each R3 finding;
- test commands, environment, counts and limitations;
- explicit distinction between reproduced injected failures and actual Windows failures;
- confirmation that no real CLI or real task was launched and real execution remains disabled.

Commit only the report file. The review branch must end one report-only commit ahead of the exact implementation SHA, with no source changes.

Stop after publishing `r1.md`. Do not prepare T2, launch another review, modify code, merge, deploy or enable real execution.