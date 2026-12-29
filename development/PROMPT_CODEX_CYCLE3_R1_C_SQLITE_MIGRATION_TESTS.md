# Cycle 3 R1-C — SQLite schema, migration, and test evidence review

This is stage C and final technical stage of one independent Codex review (R1). Follow the master assignment in `PROMPT_CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md` first. Review only; do not edit source code or tests.

## Immutable target
- Repository: `2255845/atm`
- Implementation commit: `73406b2d81fae7aae478b33d3884ca44431ae998`
- Expected baseline: `1244b2b1457f0b0612eb329e4edf19f1770d077d`
- T1 report commit: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- Review the exact implementation tree. If branch ancestry changes unexpectedly, stop.

## Scope 1 — R2-05 schema v3 and legacy writers
Inspect the actual SQL schema and connection setup. Verify every persistent trigger on projects, tasks, events, and operations. Inspect `atm_writer` and `atm_row` contracts: exact types, every column, row identity, missing/extra/duplicate rows, and operation token.

Determine whether a legacy connection opened before migration can mutate the database after migration, including when bypassing its own version checks. Examine:
- INSERT, UPDATE, DELETE, INSERT OR REPLACE;
- all tables and relevant write paths;
- legacy C2-T1/C2-T2 fixtures, including a connection held open across migration;
- `recursive_triggers`, REPLACE delete-trigger semantics, trigger order, missing user-defined functions, `trusted_schema`, and connection-local functions;
- whether any old connection can write before current-version functions are registered;
- interactions between AFTER INSERT/UPDATE triggers and existing BEFORE DELETE/no-replace protections.

Reproduce SQLite-dependent claims only in isolated synthetic DBs. Record exact SQLite versions and commands. Do not infer safety from a happy path.

## Scope 2 — R2-06 migration and preservation
Review v2→v3 and v1→v3:
- explicit consent with default No;
- verified backup before first mutation;
- unique backup naming and no overwrite;
- original DB never replaced;
- SUCCESS/FAILED/UNKNOWN determined from fresh verification;
- COMMIT/ROLLBACK/close/process termination and backup integrity;
- exact backup path retained after backup creation;
- no automatic restore, retry, downgrade, deletion, rename, or overwrite after UNKNOWN;
- old rows and operation records preserved.

Examine `check_migrated` closely. It compares immutable task columns while allowing legitimate mutable fields to change if a new ATM window writes immediately after migration. Decide whether this is strict enough to prove migration integrity while allowing legitimate post-migration writes. Examine project/task/event/operation rows and baseline boundaries.

Verify schema-v2 databases without a trustworthy baseline are refused before consent and remain byte-for-byte unchanged. No repair, conversion, recovery, downgrade, or export.

## Scope 3 — R2-07, R2-09, scope and tests
- Invalid UTF-8: inspect every text-reading path, migration validation, GUI, SQLite errors, chained exceptions, and logging. Check record/field context and ensure payload bytes are not leaked through dialogs, stderr, tracebacks, or logs.
- Documentation: compare `app/README.md` to actual behavior.
- Scope: verify no new dependencies, subprocess/provider/network calls, credentials, billing, scheduler, in-app Git/GitHub, or deployment behavior.
- Diff: only authorized implementation areas should change; root governance and historical reports remain unchanged.

Independently assess reported test evidence. Distinguish full suite from partial reruns, Windows from Linux, real Tkinter widget interactions from stand-ins, manual visual review (not reported), and skips from passes.

Specifically verify and report:
- Windows 11 Pro 26H2 build 26300, Python 3.14.11 / SQLite 3.50.4: claimed 272 tests, 264 pass, 8 skipped.
- Windows same OS, Python 3.15.3 / SQLite 3.53.4: claimed 272 tests, 264 pass, 8 skipped.
- Linux ext4, Python 3.11.18 / SQLite 3.45.1: claimed 206 tests, 200 pass, 6 skipped.
- Linux Python 3.12.3 / SQLite 3.45.1: same counts.
- Linux Python 3.13.18 / SQLite 3.55.0: same counts.
- After Linux child-process helper change, only `test_operations` was repeated (46 tests, 42 pass, 4 skipped); full Linux suite was not repeated.
- Four Windows NTFS symbolic-link cases were NOT RUN due WinError 1314.
- `test_replaced_folder_is_noticed_before_any_text_is_written` failed with default `AppData\\Local\\Temp` in initial Windows runs and reportedly remained failing with default TEMP/TMP; reruns passed after moving TEMP/TMP to a D: NTFS folder. Classify as product defect, test defect, or environment limitation with evidence. Do not dismiss because an older build reportedly behaved similarly.

Use only existing permissions. Do not elevate, enable Developer Mode, change ACLs, change system settings, or use permission workarounds. Never use real user DBs or personal files.

## Final R1 report
After stages A, B, and C, create exactly one consolidated report:
`development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md`

Include:
1. exact reviewed implementation SHA and report SHA;
2. one overall verdict: APPROVED / APPROVED WITH NOTES / CHANGES REQUIRED / REJECTED;
3. severity summary (Critical/High/Medium/Low);
4. findings with file/line references, reproducible evidence, impact, and minimal reproductions;
5. assessment of every R1-A/B/C requirement;
6. exact tests and commands, environment versions, pass/fail/error/skip counts;
7. claims not independently verified;
8. explicit status of all four NTFS symlink cases;
9. classification of default-TEMP junction failure;
10. unresolved risks/release gates;
11. whether Claude's T1 report is accurate and complete.

Do not modify source code, tests, T1 report, or any other file. Publish only the consolidated review report to `development/autonomous-atm-cycle3-t1` if branch ancestry still satisfies the master assignment's safety rule. No PR, merge, release, deploy, or T2. Then stop.
