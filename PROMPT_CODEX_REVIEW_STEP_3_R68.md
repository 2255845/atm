# Codex independent review — ATM Step 3, R68 implementation

**Review cycle:** This is the first independent review (R1) in the newly owner-authorized cycle. R68 is its first Claude task (T1). Apply the current owner-approved three-task / three-review rule.

## Exact review target

Repository: `2255845/atm`  
Review branch: `review/step3-r69`  
The review branch was created directly from the exact implementation commit below. Keep it based there; do not rebase it onto `main`.

- R68 implementation commit: `3cda61c722319878afdc7c6299bb143e8962a79d`
- R68 report: `prototype/step3-real-cli/r68.md` on `prototype/step3-real-cli`
- R67 reviewed implementation: `be00e8aedf33972d0187fbffb37653a51eed3394`
- Accepted Step 2 baseline: `7ec28ed5350355cc4b348606feaf2a50edb73ae6`

Review the exact R68 implementation commit, not a moving branch tip. Verify the report-only commit after R68 separately; it must not contain implementation changes.

## Authoritative owner decisions — read these from main

Before reviewing, read the current `main` versions of:

- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

The owner-decision document and synchronized instructions were merged to `main` after the R68 task branch was created. They are authoritative for review policy and resolve the earlier R66 instruction questions. Do not rely on stale copies of these policy documents in the R68 feature branch.

Key rules:
- Review status must be one of `APPROVED`, `APPROVED WITH NOTES`, `CHANGES REQUIRED`, or `REJECTED`. Historical `REJECT PENDING FIXES` maps to `CHANGES REQUIRED`.
- `UNRESOLVED` is an outcome, not a final review status, and consumes this review slot.
- Commit, push, PR, merge and deploy are separate permissions. This task authorizes only read-only review and publishing a report-only commit on the review branch.
- Do not create or modify any pull request. PR #2 is already **closed and unmerged**; its old description refers to a different candidate and stale test count. Do not reopen, edit or otherwise touch it.
- Do not start another Claude task or another Codex review after this report. Stop and report the result to the owner.

## Review scope

Independently inspect the complete Step 3 implementation and its changes from R67 to R68. Do not accept Claude's report or test counts as proof. Inspect source, tests, exact commit ancestry, and the actual diff. Review at least:

1. All five R67 findings and Claude's claimed dispositions:
   - H1: account-wide quota exhaustion block can disappear after publication failure.
   - H2: rejection evidence can be lost in malformed/escaped JSON or at the aggregate output cap.
   - H3: launch ticket and quota-observation expiry at the actual process handoff.
   - M1: Windows cross-process account mutex and its test.
   - M2: strict provider-output field validation.
2. Regression risk against the earlier R63/R65 findings, including quota persistence, cancellation, global event-history validation, launch races, process cleanup, stream errors, duplicate JSON keys, and fail-closed behavior.
3. Quota publication and recovery across multiple dispatchers, databases, restarts, cancellation, successful/failed/interrupted runs, failed account-file writes, failed journal writes, unavailable guard, and inaccessible/deleted temporary root.
4. Whether the named Windows event/latch actually provides the durability claimed. In particular, test or reason rigorously about the R68-admitted case: a limit is reported outside a run; no shared file can be written; all ATM processes exit; then a fresh process opens another database. Does the block still exist? If not, H1 is not fully fixed. Do not downgrade this solely because real launches are currently disabled: assess the implementation against the explicit R67 requirement and future enablement safety.
5. Whether a launch can slip through while a block is being published or while ticket/observation expiry, cancellation, program identity or sandbox identity changes. Inspect the exact lock scope through child resume.
6. Whether malformed, escaped, duplicate-key, contradictory, truncated, oversized or partially read provider output can ever become SUCCESS or clear a blocking state.
7. Whether the accepted provider field schema is evidence-based and deliberately conservative. Do not invent undocumented Claude/Codex fields or meanings. Assess whether the parser's refusal of unrecognized nested `usage`, `modelUsage` and `permission_denials` is safe and clearly documented as a limitation.
8. Process handling: aggregate stdout/stderr limits, short writes, reader exceptions, child startup/cleanup, cancellation, Windows Job Object handling, handle cleanup and warning-free execution.
9. Confirm `process.REAL_LAUNCHES_AVAILABLE` remains exactly `False`; there is no user-facing, environment, constructor, config, CLI, GUI or alternate route to enable real launches; Codex remains blocked; and no change weakened Step 1 or Step 2 semantics.
10. Review whether tests genuinely prove their claims. Check for weakened assertions, isolated fixtures that hide cross-test state, mocked Windows behavior presented as Windows evidence, missing failure injections, and test changes that merely reset state to make suites pass.

### H1 acceptance threshold

R68 explicitly admits that if no file can be written outside a run and every ATM process then exits, only the reporting database retains the block; if its journal also cannot be written, nothing survives the process. This appears to leave the core R67 H1 requirement unresolved.

Determine whether the code nevertheless guarantees that all future real launches remain impossible under every such failure. If it does not, classify H1 as unresolved/not fixed and explain the exact reproducible sequence. A process-local latch is not durable after its final handle closes. Do not accept a promise that real launches are currently disabled as a substitute for the required fail-closed account-wide design.

## Windows verification

R68 reports Windows 11 build 26300.10251 and Python 3.14.11 / 3.15.3, with 151 full-suite tests, 82 Step 3 tests, one GUI gate test and one standalone mutex test per interpreter.

Independently rerun, if the approved Windows environment and these already-installed interpreters are available, from `prototype/`:

```text
python -B -W error -m unittest discover -s tests -t .
python -B -W error -m unittest tests.test_real
python -B -W error -m unittest -v tests.test_gui.GuiTest.test_real_mode_is_shown_as_disabled_and_cannot_be_started
python -B -W error -m unittest -v tests.test_real.RunTest.test_account_guard_covers_other_processes
```

Record exact interpreter versions, commands, counts, failures, errors, skips and warnings. Do not install or update anything. If Windows or an interpreter is unavailable, state that precisely; Linux or mocked Windows tests are not substitutes for Windows evidence.

The existing Claude Code Remote Control session used to perform this assigned review or run permitted Python tests is the work environment, not a request to spawn the `claude` executable as a test subject. Do not launch the `claude` or `codex` CLI executable, including for version/help, and do not test a real agent invocation. Use only fake programs and synthetic data.

## R68 report questions — disposition

Address these explicitly in the review report:

1. **PR #2:** Verify its current state. It is expected to be closed and unmerged. Do not change it.
2. **Provider output schema:** State whether the current conservative parser is safe for the disabled prototype, what exact uncertainty remains, and what documentation/fixtures are required before any future real use. Do not infer undocumented provider semantics.
3. **Remote Control wording:** Distinguish the existing agent session used to perform the assigned work from launching a CLI child process under test or from ATM. Note any ambiguity in the R68 prohibition wording; do not launch a CLI.
4. **R66 instruction questions:** Verify that the current owner-decision document on `main` resolves them. Identify any remaining contradiction, if one actually remains; do not repeat already-answered questions as open.

## Hard boundaries

- Read-only review of source and tests. Do not modify implementation, tests, README, or any file other than the review report.
- No real CLI invocation or real task launch.
- No packages, network/API calls, credential/profile inspection, OS/WSL/PATH/settings changes, production/customer data, `_AI_TEAM`, sibling projects or main-project data.
- No PR, merge, deployment, release, Step 4, or enabling real execution.
- Do not change Step 1 schema, Step 2 behavior or the R68 feature branch.
- Do not claim that a process-local event, a test double, or a passing test proves a security or durability boundary without evidence.

## Delivery

1. Review exact commit `3cda61c722319878afdc7c6299bb143e8962a79d`.
2. Commit only a new English report `r69.md` on `review/step3-r69`. The branch must remain based on the exact R68 implementation commit and contain no source/test changes.
3. The report must include:
   - final status using the owner-approved vocabulary;
   - exact reviewed commit SHA and baseline;
   - findings with severity, precise file/line references, reproducible sequence or evidence, and required correction;
   - disposition of every R67 finding and regression checks against R63/R65;
   - independent test evidence and environment limitations;
   - answers to all four R68 report questions;
   - confirmation that no real CLI was invoked, no real task was launched, and launch remains disabled;
   - confirmation that no PR, merge or deployment was performed.
4. Publish the report in a separate report-only commit. Stop immediately afterwards.

Be independent and evidence-led. Passing tests do not override a reproducible correctness or durability defect.
