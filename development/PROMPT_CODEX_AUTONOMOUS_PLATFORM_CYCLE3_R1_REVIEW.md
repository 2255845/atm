# OpenAI Codex — ATM Cycle 3 R1 Independent Review

## Assignment and authority

This is **Cycle 3, independent review R1**, following Claude's completed T1 implementation. Review only. Do not implement fixes.

The owner authorized Cycle 3 and the normal ATM workflow T1 → R1. Codex is the independent reviewer by default under the repository governance rules.

## Exact target

- Repository: `2255845/atm`
- Branch: `development/autonomous-atm-cycle3-t1`
- Implementation commit: `73406b2d81fae7aae478b33d3884ca44431ae998`
- Current branch HEAD at review assignment: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- Implementation report: `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md`
- Expected implementation parent: `1244b2b1457f0b0612eb329e4edf19f1770d077d`
- The implementation commit is the direct child of the expected baseline. The report is a subsequent commit and changes only the report.

Review the exact committed tree at the implementation commit, and verify that the report at branch HEAD accurately describes it. Do not silently follow a later branch head if it moves; record the exact SHA reviewed. If the branch HEAD changes during review, stop and ask which immutable commit is authoritative.

## Required governance reading

Read:
1. Root `README.md`.
2. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`.
3. `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE3_T1_IMPLEMENTATION.md`.
4. The Cycle 2 T3 plan, clarification, and clarification report.
5. The Cycle 2 R2 review report.
6. Cycle 3 T1 report.
7. All changed implementation and test files.

Do not read or use the prohibited `_AI_TEAM` directory.

## Review objective

Independently determine whether the implementation satisfies the authorized task, whether its claims are supported by code and reproducible evidence, and whether there are defects or data-integrity risks. Claude's report and test results are claims to verify, not proof.

Issue a clear verdict using the repository's required status vocabulary:
- APPROVED
- APPROVED WITH NOTES
- CHANGES REQUIRED
- REJECTED

Apply the canonical severity levels Critical / High / Medium / Low. Do not use APPROVED WITH NOTES while an owner-decision item remains unresolved. The four Windows NTFS symbolic-link cases are an explicit open gate and must remain NOT RUN unless they actually pass under an already-authorized Windows account.

## Review areas — mandatory

### 1. R2-01: transaction and operation lifecycle

Review every write path, phase transition, transaction boundary, COMMIT ambiguity, ROLLBACK failure, fence, restart reconciliation, retry, and duplicate-prevention behavior.

In particular:
- Verify whether an operation can be described as not saved while its COMMIT outcome is unknown.
- Verify that a start whose initial intent was not committed cannot leave a false outcome.
- Verify all error paths before and after each statement and COMMIT.
- Verify local state changes only after durable confirmation.
- Check what happens if ROLLBACK itself fails and whether the connection/window remains safely locked.
- Check concurrent windows and process termination at each boundary.

### 2. R2-02 / R2-03: Presenter, receipt, and GUI locking

Review `presenter.py`, the GUI Surface, Store integration, and all tests.

Verify:
- receipt is bound to the exact report and exact final operation identities;
- old receipts cannot be used after a later presentation;
- text mismatch, hidden window, failed rendering, partial rendering, or failed refresh cannot acknowledge results;
- Store independently validates persisted operation state and identity transactionally;
- local state is changed only after successful COMMIT;
- partial startup rendering leaves the UI locked and operations pending;
- a result is never acknowledged merely because a caller supplies tokens or text;
- the intended Presenter cannot accidentally be obtained/used through an unintended normal application path;
- any gaps between a receipt being issued and acknowledgement are safe.

Probe stale-receipt scenarios, including changed text then restored text, hide/show transitions, surface replacement, multiple reports, and exceptions at each rendering step. Distinguish application-misuse protection from a true security boundary; do not demand impossible proof that a human read the message.

### 3. R2-05: schema v3, persistent triggers, legacy writers

This is a critical focus. Verify the actual SQL schema and connection behavior rather than accepting the report's summary.

- Check every persistent trigger on projects, tasks, events, and operations.
- Verify that `atm_writer` and `atm_row` enforce the full row contract, including exact types, every column, row identity, missing/extra/duplicate rows, and correct operation token.
- Verify that a legacy connection opened before migration cannot write after migration, even if it bypasses its own version checks.
- Review all old build fixtures and verify they are byte-for-byte copies of the claimed historical source.
- Test each legacy process independently, including C2-T2 with a connection held open across migration.
- Verify INSERT, UPDATE, DELETE, INSERT OR REPLACE, retries, and concurrent current-version writes for every relevant table.
- Examine SQLite trigger behavior carefully: REPLACE delete-trigger behavior, recursive_triggers, trigger order, missing user-defined functions, trusted_schema, and any path that can bypass the contract.
- Verify that no legacy connection can modify the DB before the new connection-local functions are registered.
- Check that the eight AFTER INSERT/UPDATE triggers and existing BEFORE DELETE / no-replace protections jointly close the required paths.

If the implementation relies on SQLite semantics, cite the precise version-tested behavior and reproduce it in isolated synthetic DB tests. Do not infer safety from a passing happy path.

### 4. R2-06: migration and data preservation

Review both v2→v3 and v1→v3 paths:
- explicit consent with default No;
- verified backup before the first change;
- unique backup naming and no overwrite;
- original file never replaced;
- SUCCESS / FAILED / UNKNOWN derived from fresh evidence, not merely exception type;
- correct handling of COMMIT, ROLLBACK, close, Ctrl+C, backup loss/change, neighbours, and process termination;
- exact backup path retained in all post-backup outcomes;
- no automatic restore, retry, downgrade, deletion, rename, or overwrite after UNKNOWN;
- old rows and operation records preserved.

Pay special attention to `check_migrated`: it intentionally permits some mutable fields to change if a new ATM window writes immediately after migration. Determine whether the comparison is sufficiently strict to prove migration integrity while correctly allowing legitimate post-migration writes. Examine project/task/event/operation rows and baseline boundaries.

Verify version-2 databases without a baseline are refused before consent and remain byte-for-byte unchanged. No repair, conversion, recovery, downgrade, or export is allowed.

### 5. R2-07: invalid UTF-8 and diagnostics

Check every text-reading path, including migration validation, GUI, SQLite errors, chained exceptions, and logging. Verify malformed bytes are reported with record/field context without leaking payload bytes through dialogs, stderr, tracebacks, or logs.

### 6. R2-09: documentation and scope

Check `app/README.md` against actual behavior. Root governance files and historical reports must remain unchanged.

Verify no new dependencies, subprocess integration, provider/network calls, credentials, billing, scheduler, in-app Git/GitHub, or deployment behavior was added.

### 7. Test quality and evidence

Independently inspect tests, fixtures, and recorded commands. Do not count skips as passes.

Report must distinguish:
- full suite vs partial reruns;
- Windows vs Linux;
- real Tkinter widget interaction vs stand-in tests;
- manual visual inspection (none was reported);
- each of the four Windows NTFS symlink cases;
- deliberate defect testing and any missed defects;
- first-run failures and later reruns.

The T1 report states:
- Windows 11 Pro 26H2 build 26300, Python 3.14.11 / SQLite 3.50.4: 272 tests, 264 pass, 8 skipped.
- Same Windows environment, Python 3.15.3 / SQLite 3.53.4: 272 tests, 264 pass, 8 skipped.
- Linux ext4, Python 3.11.18 / SQLite 3.45.1: 206 tests, 200 pass, 6 skipped.
- Linux Python 3.12.3 / SQLite 3.45.1: same counts.
- Linux Python 3.13.18 / SQLite 3.55.0: same counts.
- After changing the Linux child-process helper, only test_operations was repeated (46 tests, 42 pass, 4 skipped); full Linux suite was not repeated.
- All four NTFS symlink cases on both Windows Python versions were NOT RUN due WinError 1314.
- The junction test `test_replaced_folder_is_noticed_before_any_text_is_written` failed in the first Windows runs with the default `AppData\\Local\\Temp` location, and the report says this failure remained with the default temp path; reruns passed after setting TEMP/TMP to a D: NTFS folder. Independently determine whether this reveals a real environment-sensitive defect, a test defect, or a known limitation. Do not dismiss it solely because the previous build reportedly behaves the same way.

If a suitable environment is available, run tests only with existing permissions. Do not elevate, enable Developer Mode, change ACLs, change system settings, or use permission workarounds. Never use real user databases or data.

### 8. Scope and changed files

Verify the implementation diff from baseline contains only authorized files:
- `app/atm_app/model.py`
- `app/atm_app/store.py`
- `app/atm_app/gui.py`
- `app/atm_app/presenter.py`
- `app/tests/**` including legacy fixtures
- `app/README.md`

The report is a separate subsequent commit. Root `README.md`, owner decisions, old reports, and unrelated files must not have changed.

## Output and publication

Create:
`development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md`

The report must include:
1. exact reviewed implementation SHA and report SHA;
2. verdict and severity summary;
3. each finding with file/line references, reproducible evidence, and impact;
4. assessment of every mandatory review area above;
5. exact tests run, commands, environment versions, pass/fail/error/skip counts;
6. which claims could not be independently verified;
7. explicit status of each Windows NTFS link test;
8. whether the default-TEMP junction failure is a defect, limitation, or test issue;
9. unresolved risks and release gates;
10. whether Claude's report is accurate and complete.

If you find a defect, provide a minimal reproduction and explain the impact. Do not modify source code or tests. Do not fix findings. Do not alter the T1 report.

Codex may commit and push **only the review report** to `development/autonomous-atm-cycle3-t1`, provided the branch still has the exact expected head or is advanced only by an ordinary fast-forward. Do not rewrite history. The owner has authorized git/gh and automatic add/commit/push within the review task's scope. If the branch moved unexpectedly, stop and report.

Do not create a PR, merge, release, deploy, edit any code, or start T2. After publishing the review report, stop.

## Final response

Reply only:
`ГОТОВО`
and a direct GitHub link to the review report.

If blocked, reply only with the concrete blocker and why it prevents completion.
