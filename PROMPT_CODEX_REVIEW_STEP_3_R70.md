# PROMPT — Codex R2: Independent review of ATM Step 3 R70

## Assignment and authority

You are the independent reviewer (Codex). This is **R2**, the second Codex review in the owner-authorized cycle:
- T1: Claude R68
- R1: Codex R69
- T2: Claude R70
- **R2: this review**
- If changes are required, one final Claude task T3 and one final Codex review R3 remain in this cycle. Do not start either.

Read the current canonical policy from `main` before reviewing:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

Use current `main` policy documents, not stale copies in the feature branch.

## Exact review target

- Repository: `2255845/atm`
- Implementation SHA: `aff8a63ee4f4e4cbe8b0b2da07f1b41c71e58c18`
- Implementation branch: `prototype/step3-real-cli`
- Claude report: `r70.md` on `prototype/step3-real-cli`
- R70 claims to fix R69 findings H1, H2, H3a, H4 and M3.
- Review branch: `review/step3-r71`, created directly from exact implementation SHA above.
- R70 is T2; this is R2 in the current owner-authorized review cycle.

Review the exact implementation SHA, not a moving branch head. The review branch must remain based on that SHA and must contain only one new report file, `r71.md`. Do not cherry-pick or modify implementation code.

## Independent review requirements

Independently inspect the actual source, commit ancestry, changed-file scope, tests and report. Do not accept Claude's report or test totals as proof. Verify that the implementation SHA is the one reported and that the report is a separate report-only commit. R70 states its implementation parent is `31ff4034270ec9d60d03a992386067dfffc7e3d7`; reconcile that ancestry against the reviewed R69 base and explain any branch/staging deviation. R70 says it temporarily pushed the same implementation commit to `claude/project-thread-ak3u56` before pushing the feature branch; verify the observable facts if possible, but do not modify that branch, PR #2, or any other ref.

### R69 H1 — continuity / lost quota across process restart (HIGH)

R69 reproduced a lost block after all processes exit when account-root publication and/or journal insertion fails.

R70's chosen fix is deliberately fail-closed rather than claiming a durable store:
- A fresh named Windows continuity event is initially clear.
- A real launch requires that event to be set and no unrecorded-limit latch to be set.
- Nothing in production ATM sets the continuity event; only tests set it.
- After all processes exit, the event disappears; a new process recreates it clear, so launch remains blocked.
- `REAL_LAUNCHES_AVAILABLE` remains False.

Independently verify:
1. Every launch path checks continuity, including initial check, claim, and both actual handoff gates.
2. Missing event, Windows API error, event recreation after process exit, failed shared-file publication, failed fallback publication, failed journal insertion, corrupt/unreadable account record, and latch failures all fail closed.
3. No production function, GUI, environment setting, CLI argument, or owner-facing workflow can set continuity or enable real launches.
4. The regression test reproduces the precise two-database scenario: P reports a limit in A, account file publication denied, optionally journal failure; all handles/processes exit; fresh process opens B first; B and another database remain blocked. Check that the test really crosses process boundaries and closes all relevant handles.
5. The fix does not merely test the same process-local latch or set continuity in the production fixture in a way that masks the restart behavior.
6. Assess whether permanent blocking is an acceptable resolution under the task's explicit fail-closed fallback. Do not demand a durable account store if the implementation genuinely makes every uncertain launch impossible. State clearly that Step 3 cannot be used for real execution and no recovery/unblock mechanism is available.

### R69 H2 — stopped or incomplete output

Verify stopped streams use the same strict provider parsing and quota-evidence scan as normal completion, never SUCCESS/FAILURE, and retain an account-wide suspected block whenever output is incomplete, contradictory, truncated, lost, or otherwise cannot prove a complete consistent answer after the program may have started. Check the distinction between definitely-not-started and possibly-started process setup failures. Inspect settlement ordering when the task was cancelled or journal persistence fails. Test empty output, one limit event only, multiple answers, error-before-answer, timeout, cancellation, output loss and malformed records.

### R69 H3a — fallback publication vs final handoff

Inspect the account guard, fallback per-limit file publication, `wait_for_handoff`, `changed()`, and the final gate around process resume. Determine whether ordinary and fallback publication are truly ordered against the final admission/handoff gate across processes. Check mutex ownership, timeout handling, lock acquisition failures, deadlocks, indefinite waits, and error paths. A file written after the last quota read must not be silently treated as having blocked an already-admitted launch unless the gate serialization establishes a clear ordering. Verify deterministic synchronization tests for both ordinary and fallback paths; do not accept sleep-only race tests.

### R69 H4 — physical output framing and contradictory records

Verify LF-only framing, valid JSON whitespace, UTF-8 decoding, duplicate keys at every depth, malformed bytes, vertical-tab and other invalid whitespace, unknown records/fields, and contradictory assistant/system/result sequences. Confirm a valid answer followed by a vertical-tab byte cannot complete a task end-to-end. Confirm an assistant error followed by an answer cannot become SUCCESS. Check that damaged output containing quota evidence still blocks as suspected rather than losing the evidence.

### R69 M3 — Python 3.11

Inspect all changed source and test syntax for Python 3.11 compatibility, especially the prior f-string backslash issue. The supported minimum remains Python 3.11+. Do not accept a silent minimum-version increase. Distinguish syntax inspection from runtime evidence: R70 says Windows Python 3.11 was unavailable and Linux tests were not a clean Windows verification.

## Regression and safety scope

Recheck unresolved risks from R63, R65, R67 and R69:
- quota publication and persistence, cancellation plus failed persistence, cross-database visibility, history ordering;
- ticket deadline and quota age at actual handoff;
- cross-process account mutex, abandoned mutex and timeout behavior;
- executable/workspace pinning and TOCTOU;
- cancellation between prompt preparation and process start;
- complete prompt writes, output cap, stderr accounting, stream reader errors, cleanup;
- strict Claude/Codex event order, duplicate JSON keys, malformed/unknown fields and provider schema uncertainty;
- Windows Job Object/process cleanup and the disabled GUI gate;
- no change to Step 1/2 accepted behavior, state machine or schema.

Do not invent undocumented provider output semantics. Version-pinned provider fixtures remain a prerequisite before any real execution.

No real CLI executable may be spawned as a test subject (including help/version), no real task may be launched, no provider account or credential may be accessed, no packages installed, no Windows/system settings changed, and no production data accessed. The existing authorized Codex work session is the reviewer doing this task; do not start a separate Claude/Codex CLI process. Do not enable `REAL_LAUNCHES_AVAILABLE`; it must remain False. Codex adapter must remain blocked.

## Verification

If the approved Windows environment and installed Python versions are available, independently run on Python 3.14.11 and 3.15.3:
```text
python -B -W error -m unittest discover -s tests -t .
python -B -W error -m unittest tests.test_real
python -B -W error -m unittest -v tests.test_gui.GuiTest.test_real_mode_is_shown_as_disabled_and_cannot_be_started
python -B -W error -m unittest -v tests.test_real.RunTest.test_account_guard_covers_other_processes
python -B -W error -m unittest -v tests.test_real.RunTest.test_lost_limit_blocks_a_fresh_process_that_opens_another_database tests.test_real.RunTest.test_block_written_without_the_guard_is_ordered_with_the_start tests.test_real.RunTest.test_continuity_is_checked_at_every_step tests.test_real.RunTest.test_invalid_white_space_never_completes_a_task
```
Run targeted tests individually where needed to understand what they actually cover. Record exact interpreter versions, commands, results, and every failure/error/skip/warning, including failed first attempts. Do not install Python or packages. If Python 3.11 is unavailable, state that runtime verification was unavailable.

## Required report

Publish a complete English report as `r71.md` on `review/step3-r71`, in one report-only commit after the review. Include:
- final status: `APPROVED`, `APPROVED WITH NOTES`, `CHANGES REQUIRED`, or `REJECTED`;
- exact implementation SHA and verified branch ancestry;
- every finding with severity, precise file/line references, reproducible scenario and impact;
- disposition of every R69 finding and all regressions checked;
- independent test evidence per Python version and any environment limitation;
- answer to R70's branch/staging question and README divergence question, without modifying refs;
- explicit safety confirmation: no real CLI invoked, no real task launched, no credentials/accounts/system changes/packages/production data accessed;
- clear statement that the report is independent and whether Step 3 is accepted.

Do not modify code, tests, README, other reports, main, the feature branch, PR #2 or any other branch/ref. Do not create/update/close a PR, merge, deploy, or start Step 4. Stop after publishing `r71.md`.

## Completion response

Report that R71 is complete, give the report link and exact reviewed SHA. Do not make fixes or begin another task.