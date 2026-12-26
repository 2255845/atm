# PROMPT_CODEX_REVIEW_R54_STEP_2.md

You are Codex acting as the independent reviewer of ATM prototype Step 2 after Claude's R54 remediation. Review only; do not fix code.

## Exact target

Repository: `2255845/atm`
Implementation branch: `prototype/step2-r53-fixes`
Exact implementation commit: `61d4543b7cac6537b61f02f77f74c719c42095f9`
R54 report-only commit: `4e58715d89d4d927ac2750c119981be094ed9101`
Exact review baseline: `f321b15d054e0031cd987733e3c16abbe748ba7e`
Step 1 accepted source baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`

The implementation commit is the sole parent of the report-only commit. Review the exact implementation commit above, not a moving branch name. Read `r52.md`, `r53.md` (on its review branch if needed), and `r54.md` for context, but verify all claims against source and tests.

## Scope

Independently review the complete Step 2 implementation against its original requirements and all R53 findings. In particular verify:

1. **53-01 — safe database switching**
   - Candidate DB validation completes before the current Store/Orchestrator/quota state is discarded.
   - Required tables, schema and append-only event protection are validated; task records and complete histories are readable and internally consistent.
   - Failed validation closes only the candidate and preserves the current database path, tasks and quota observations.
   - Existing files are never repaired, migrated, initialized, overwritten or modified during validation.
   - A later history-read failure leaves details empty/read-only and action buttons disabled; error is surfaced.
   - Assess edge cases beyond the added tests, including malformed/corrupt SQLite data and validation transaction cleanup.

2. **53-02 — fractional reset time**
   - Expiry is evaluated at full datetime precision before presentation rounding.
   - A future reset never displays zero remaining; an elapsed reset does not imply quota availability or unblock dispatch.
   - Dispatch still requires a fresh explicit quota observation and explicit requeue.
   - Check timezone-aware handling and deterministic boundary tests.

3. **53-03 — cancellation target**
   - The selected task ID is captured exactly once before confirmation and the same ID is used after confirmation.
   - Dialog identifies the exact task (title and ID), default is No, and No changes nothing.
   - Selection changes while the dialog is open cannot redirect cancellation.

4. Recheck all original Step 2 safety and behavior requirements: Tkinter + Python standard library only; emulator-only simulation banner; no real agents, provider APIs, credentials, subprocess/network integration, automatic fallback, or quota persistence; unknown quota blocks; simulated quota becomes unknown after restart/database switch; reset alone never authorizes dispatch; no concurrency; Step 1 core semantics and schema unchanged.

5. Review code quality, test quality, exception paths, UI state consistency, and whether the tests would detect regressions. Do not treat Claude's report as proof.

## Independent execution

Use a disposable checkout of the exact implementation commit `61d4543b7cac6537b61f02f77f74c719c42095f9`. Do not modify the source branch.

- Run the full standard-library test suite on already-installed Python 3.14 and 3.15, if available.
- Run focused tests for the three R53 findings.
- Report exact interpreter versions, commands, test counts and results. Distinguish tests actually run from executor-reported results.
- If a visible Tkinter smoke test is possible without changing the environment, perform it and describe exactly what was exercised. Otherwise say it was not independently performed; hidden-window tests do not count as a visible GUI smoke test.
- No package installation, pip, external services, provider accounts, or network calls.

## Boundaries

- Read-only review. Do not edit source, tests, README, reports, branches or tags.
- Do not merge, create a PR, alter GitHub refs, or start Step 3.
- Do not access production projects/data, Stage 0A, `_AI_TEAM`, sibling directories, Windows/WSL settings, credentials or provider APIs.
- Preserve the exact target SHA and report any inability to verify it.

## Report

Publish an English report `r55.md` at the repository root on a new branch `review/step2-r55` created from current `main`. If that branch already exists, stop; do not reuse or overwrite it.

The report must include:
- Exact implementation SHA and baseline reviewed.
- Verdict: ACCEPT / ACCEPT WITH CONDITIONS / REJECT PENDING FIXES.
- Each finding with severity, evidence (file and line), impact, and minimum correction.
- Explicit disposition of R53-01, R53-02 and R53-03.
- Independent runtime results for Python 3.14/3.15 and visible GUI smoke status.
- Confirmation that no source changes were made and Step 3 was not started.

Commit and push only the new review branch. Stop after publishing the report.