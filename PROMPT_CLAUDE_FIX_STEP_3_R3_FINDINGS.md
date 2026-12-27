# PROMPT_CLAUDE_FIX_STEP_3_R3_FINDINGS.md

## Cycle authorization and task slot

The owner has explicitly started a **new correction/review cycle** after the final R3 review of R72.

This is **T1**, the first Claude task in this new cycle. The default cycle is:
T1 Claude → R1 Codex → T2 Claude → R2 Codex → T3 Claude → R3 Codex.
Maximum three actually issued Claude tasks and three launched Codex review attempts. Every issued task and launched review attempt consumes its slot, including interrupted, failed or unresolved attempts. Earlier acceptance may end the cycle. After the third task/review, stop and report to the owner; no T4/R4 without a new direct owner instruction.

## Canonical policy

Before work, read the current versions from `main`:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `prototype/README.md`

Current `main` policy takes precedence over stale feature-branch copies.

## Exact baseline and scope

Repository: `2255845/atm`  
Implementation branch: `prototype/step3-real-cli`  
Exact baseline: R72 implementation commit `1e75847636fbf858e6685c7711a4e40eb128182e`  
Final independent review: `review/step3-r3-final`, report `r3-final.md`.

R3 verdict: **CHANGES REQUIRED**. This task is narrowly scoped to the two High findings and the one Medium output-interpretation concern described below. Do not broaden into unrelated redesign.

## Required work

### H1 — fail closed when shared quota publication or observation fails (High)

R3 demonstrated that, with two processes active, a quota reporter could fail to publish both shared files and fail to change both shared Windows events, while another process retained AVAILABLE plus stale continuity proof. A separate injected WAIT_FAILED when reading the unrecorded-limit event was treated as if the event were unsignaled.

Inspect and correct the relevant paths in `prototype/atm_proto/process.py`, `real.py`, and tests.

Required properties:
- A process must not rely on stale continuity proof after it cannot establish that shared quota state is readable and current.
- Any Windows event wait/read result other than the exact documented signaled or timeout outcomes must be treated as an error/unknown state and fail closed. Never equate WAIT_FAILED or an unexpected return with “not signaled”.
- If publication of exhaustion/suspected exhaustion cannot be reliably made visible to all processes that may launch, the reporting path must not acknowledge successful publication or leave another process launch-eligible on stale AVAILABLE.
- A mutex wait or local journal write alone is not proof that another process observed the block.
- Preserve evidence and keep real launch disabled. Do not claim global durability unless the implementation actually provides it.
- Add deterministic cross-process tests for the combined two-file/two-event failure and failed event-read cases. Assert what the other already-running process observes and that admission is refused. Avoid sleep-only synchronization.
- Cover relevant recovery, process exit/restart, and separate-database behaviour. Keep the tests isolated and safe.

Do not attempt to solve this by weakening checks, introducing an unreviewed privilege mechanism, or adding a path that enables real execution. If a robust global guarantee cannot be achieved within the existing design, implement an explicit conservative fail-closed state and accurately document the limitation.

### Medium — ambiguous provider terminal/error combinations

R3 found a synthetic ERROR fixture with `is_error=true`, exit code 1 and no stop settling as FAILED with quota UNKNOWN. The actual provider contract is not established.

- Do not invent provider schema semantics or assume undocumented output combinations are authoritative.
- Until a version-specific provider contract is evidenced, classify ambiguous, contradictory or incomplete terminal combinations conservatively as interrupted/uncertain and preserve suspected quota state where execution may have occurred.
- Add tests for the R3 fixture and adjacent contradictory/error combinations.
- Document precisely which synthetic fixtures are supported and which genuine provider output remains unverified.

## Regression checks

Recheck relevant earlier findings R63/R65/R67/R69:
- quota block across DBs/processes/restarts and publication failure;
- stopped, malformed, truncated or contradictory output cannot erase quota evidence or produce false success;
- publication/final-handoff ordering;
- cancellation before process creation/resume and ticket expiry;
- strict physical record framing and full-stream validation;
- output/input limits, complete prompt writes, reader errors and cleanup;
- cross-process account coordination and event-history consistency;
- provider field validation and Python 3.11+ syntax.

Do not modify Step 1 core/schema/state machine or Step 2 GUI/controller semantics. Avoid unrelated refactors.

## Test and environment requirements

Use only the already approved Windows environment and installed Python versions. Run the full suite and relevant focused tests on available supported Windows interpreters (known versions: 3.14.11 and 3.15.3). Record exact commands, platform/build, interpreter versions, counts, warnings, skips, failures and errors, including first attempts. If Windows Python 3.11 is unavailable, state that explicitly; do not install anything.

No real CLI executable invocation at all—not even version/help/probe. Do not launch real Claude Code or Codex CLI, and do not launch a real task through ATM. Fake child processes for tests are allowed.

No package installations, system configuration changes, credentials, production projects or data. Keep `REAL_LAUNCHES_AVAILABLE = False`; Codex remains blocked. No GUI, environment, argument or public API path may enable real execution.

## Git and report discipline

- Work only on `prototype/step3-real-cli`, based on the exact R72 implementation baseline.
- Do not touch `main`, review branches, `claude/project-thread-ak3u56`, PRs, or unrelated branches.
- Commit implementation changes only if justified.
- Publish a separate English report-only file `r73.md` in a report-only commit after implementation.
- Report exact baseline and implementation/report SHAs; list each R3 finding disposition; identify any unresolved limitation; describe tests and exact evidence; confirm no real CLI or real task was launched and launch remains disabled.
- If no safe fix is possible, do not manufacture a code change. Report NOT READY with concrete evidence.

Stop after publishing `r73.md`. Do not perform Codex review, start T2, merge, deploy, enable real execution, or begin another stage.