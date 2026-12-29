# ATM autonomous platform, cycle 3, T1: implementation report

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE3_T1_IMPLEMENTATION.md` (on `main`). Date: 2026-12-29.
Plan: `AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md` (`ac2c63c`) as amended by `AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md` (`1244b2b`). Review: Codex R2 of cycle 2 (`ae72524`).

**Status: implemented and tested by its author. NOT release-ready.** The Windows link gate (C2R1-05, D-2) is still open: 4 of 4 cases NOT RUN.
**These are the implementer's own tests. They are not an independent Codex review, and no such review of this code has been made.**

| Finding | Disposition |
|---|---|
| R2-01, how far an operation has come | Fixed |
| R2-02, acknowledgement without display | Fixed |
| R2-03, window unlocked before the results are shown | Fixed |
| R2-05, writes are compared incompletely; older windows | Fixed, with format version 3 (D-4) |
| R2-06, result of a migration | Fixed |
| R2-07, text that is not UTF-8, strange characters | Fixed |
| R2-08, version 2 without a baseline | Refused unchanged, as decided in D-1 |
| R2-09, README | Rewritten to what is implemented |
| C2R1-05, Windows links | Tests separated. **Gate open: NOT RUN** |

## 1. Baseline and commits

- Source: `1244b2b1457f0b0612eb329e4edf19f1770d077d`, clean tree. New branch `development/autonomous-atm-cycle3-t1` from exactly that commit.
- Implementation: [`73406b2d81fae7aae478b33d3884ca44431ae998`](https://github.com/2255845/atm/commit/73406b2d81fae7aae478b33d3884ca44431ae998), pushed without force.
- This report is the next commit and changes only this file. A commit cannot contain its own SHA.

## 2. Implementation by finding

- **R2-01.** `Operation.phase` replaces `sent`: requested, recorded, started, committing, undone. It moves to *started* before the first statement of the change. If undoing that cannot be proved, the message is «НЕ ПОДТВЕРЖДЕНО: изменение начато, но его отмену проверить не удалось» and the window stays locked. A start that was never recorded takes its outcome with it, so no false result can be told.
- **R2-02, R2-03.** See 6. Order of a refresh: settle, read, compose, draw, show and read back, enable, check, unlock, acknowledge. A failure before the unlocking leaves the window locked.
- **R2-05.** Eight persistent `AFTER INSERT/UPDATE` triggers on `projects`, `tasks`, `events` and `operations` pass every column to `atm_row`, a function of the connection. The store announces each row completely, with its id and types, and also checks that no row is missing or additional.
- **Design verification asked for in the task: DELETE and INSERT OR REPLACE.** The eight triggers do not see a DELETE. The existing `*_no_delete` and baseline triggers refuse it for everybody. INSERT OR REPLACE from an older connection fails because any INSERT needs `atm_row`. SQLite runs delete triggers for a REPLACE only with `recursive_triggers`, so new connections switch that on. No further protection was necessary. The matrix in 5 includes both statements for every table and build.
- **R2-06.** See 4.
- **R2-07.** Values that are not UTF-8 are reported with table, record and field. Characters that a field cannot show faithfully are written as escapes, so reading back works.
- **R2-08.** Checked before any question. See 4.

## 3. Changed files

| File | Reason |
|---|---|
| `app/atm_app/model.py` | `Phase` in place of `Operation.sent` |
| `app/atm_app/store.py` | Phases, complete comparison of rows, version 3, migration outcomes, UTF-8, `presenter()`; no public acknowledgement |
| `app/atm_app/presenter.py` (new) | Report, receipt, presenter, safe characters |
| `app/atm_app/gui.py` | Screen as the surface, order of the refresh, keyboard scrolling, migration texts |
| `app/README.md` | Behaviour as implemented (in Russian, like the interface) |
| `app/tests/test_contract.py` (new) | R2-01 and R2-05 |
| `app/tests/test_migration.py` (new) | R2-06 and R2-08 |
| `app/tests/test_core.py`, `test_findings.py`, `test_gui.py`, `test_legacy.py`, `test_operations.py` | New cases, and the changes in 7.3 |
| `app/tests/legacy/c2t2/` (new) | The whole `atm_app` of `f90fd66`, byte for byte |
| `app/tests/legacy/c2t1/` (new) | `__init__`, `model`, `store` of `38c6ed6`, byte for byte: makes real databases without a baseline |

`service.py` did not need a change.

## 4. Migration

- **Consent.** Version 1 and 2 are never opened for work without a yes. Default is No, and a No changes no byte. The question names copies of earlier migrations found next to the database.
- **Backup first.** A new file `<name>-v1-backup-…db` or `…-v2-backup-…db`, never over an existing one. It is opened, checked completely and compared with the database before the first change. Without that, no migration.
- **Change.** One transaction in the original file; it is never replaced. 2 → 3 adds eight triggers and the version and writes no record. 1 → 3 also adds the operations table and the baseline. Old records are compared before and after.
- **Results.** SUCCESS: opened again as version 3 and checked. FAILED: proved byte for byte unchanged. UNKNOWN: anything else, including a copy that was lost or changed. Every result names the path of the copy, whether it was verified, and its present state. Nothing is restored, retried, deleted, renamed or overwritten automatically.
- **Without a baseline (version 2 of C2-T1, or damaged).** Refused with an explanation and without a question. The database and the files next to it stay unchanged. No repair, conversion or export.

## 5. Older builds

Each build ran with its unchanged code in its own process, open before the migration, on synthetic databases. In every situation it tried its own operations and 24 raw statements, including DELETE and INSERT OR REPLACE on every table. After each round the file was byte for byte the same.

| Build | Before the migration | Open across it, own checks on | Same, own checks off | Opens version 3 | Window |
|---|---|---|---|---|---|
| C1-T1 `8a35c37` | writes | all refused | has no checks | refused | not tested |
| C1-T2 `2d67915` | writes | all refused | has no checks | refused | not tested |
| C1-T3 `dd4ad9c` | writes | all refused | all refused | refused | not tested |
| C2-T1 `38c6ed6` | not applicable: its files are never migrated | not applicable | not applicable | refused | not tested |
| C2-T2 `f90fd66` | writes | all refused | all refused | refused | real window tested: shows an error, writes nothing |

Situations: just migrated, idle, open intent of a task and of a project, open outcome, while a change is applied, after it, after a restart, after about 100 transactions. For C2-T2 also: stopped in the middle of its own operation while the migration runs. Results were the same on Windows (3.14, 3.15) and Linux (3.11 to 3.13); the window row on Windows only.

## 6. Presenter

- **Protects against** mistakes in ATM's own code: acknowledging too early, the wrong report, or from a place that shows nothing.
- **Does not protect against** code in the same process that wants to get around it, or a program that writes to the file. `_mark_seen` is internal by convention only; a test fails if anything but `presenter.py` uses it.
- **Semantics.** A receipt means: the program wrote exactly this text to the field, read the same text back, and the window was not hidden. It does **not** mean that a person has seen, read or understood it. The window may be covered.
- `Store` has no public acknowledgement. `Store.presenter(surface)` works once. Only the last issued receipt is accepted, and only while the field still holds its text. One bad entry refuses all. Open operations are never acknowledged.

## 7. Tests

### 7.1 Results

Command, in `app/`: `python -B -X utf8 -m unittest discover -s tests -t . -v`

| System | Python / SQLite | Result |
|---|---|---|
| Windows 11 Pro 26H2, build 26300, NTFS, normal account | 3.14.11 / 3.50.4 | 272 tests, **264 passed, 8 skipped**, 0 failed, 188 s |
| the same | 3.15.3 / 3.53.4 | 272 tests, **264 passed, 8 skipped**, 0 failed, 171 s |
| Linux, ext4, root, no Tkinter | 3.11.18 / 3.45.1 | 206 tests, 200 passed, 6 skipped, 0 failed |
| the same | 3.12.3 / 3.45.1 | 206 tests, 200 passed, 6 skipped, 0 failed |
| the same | 3.13.18 / 3.55.0 | 206 tests, 200 passed, 6 skipped, 0 failed |

No `ResourceWarning`. The Windows runs used exactly the committed files (SHA-256 compared). On Linux the full runs came before the change of the test helper `child()` (7.3); after it only `test_operations` was repeated: 46 tests, 42 passed, 4 skipped, on all three versions. The full Linux suite was not repeated.

A skipped test is NOT RUN, not passed. Skipped on Linux: `test_gui` (no Tkinter there), `test_windows_handle` and the four Windows link cases. Skipped on Windows: the four link cases, three Linux-only cases (folder permissions, folder sync, file size limits), and `test_folder_without_permission`, which would have to change permissions.

**The first Windows run failed, and the reasons matter:**

1. `test_change_that_comes_after_the_fence_is_refused`, five subtests, 3.14 only. A defect of the test: its child process wrote Russian text in the Windows code page. Fixed in the helper.
2. `test_replaced_folder_is_noticed_before_any_text_is_written`, both versions. **Not fixed, it depends on the place.** With the temporary folder in `AppData\Local\Temp`, Windows answered every creation of a file through a junction with error 80, "file exists", although the target was empty. ATM then says that all names are taken instead of "the folder was replaced". It wrote nothing. The unchanged C2-T2 code fails there in the same way, so this is not a regression. The test session ran inside the Claude desktop application, which may redirect `AppData`; that is a guess and was not checked from an ordinary terminal.

The results in the table are from runs with `TEMP` and `TMP` set, for the test processes only, to a folder on `D:` (NTFS). **With the default temporary folder this one test still fails in that environment.**

### 7.2 Deliberate defects

54 defects were put into the code one at a time (43 store and presenter, 11 window), on Linux. Four were missed at first; assertions were added and all 54 are now found. The 11 window defects ran against a stand-in for Tkinter, not a real window.

### 7.3 Changes to existing tests

| Change | Why coverage stays |
|---|---|
| `acknowledge(tokens)` → presenter with a test surface, or `_mark_seen` for the database rules | The public method is gone. Every refusal is still tested |
| `sent` → `phase` | Same cases, finer states |
| Unsupported version 3 → 4; crash helpers use version 3 and register `atm_row` | 3 is now the supported version |
| `Migrated`, `UnknownMigration`, `ValueError` → `Migration` outcomes | Same faults, plus state of the copy |
| `test_only_the_text_on_the_screen_counts` expects a locked window | Stricter |
| Missing result is checked at the store and at the database | One check more |
| `AuthorizationTest` lets `atm_row` accept everything | Tests `atm_writer` alone; `ContractTest` tests `atm_row` |
| Windows links moved from `NoticeTest` to `WindowsLinkTest` | Four separate results instead of one |
| Legacy test divided into B1 to B9 | More builds and situations |
| Baseline case of `IdentityTest` uses version 2 | That is where such files exist |
| Expected messages contain the operation number | Stricter |
| `child()` starts Python with `-X utf8` and reads UTF-8 | Only the encoding of the output; the assertions are unchanged |

## 8. Window tests

Automated tests of real Tkinter widgets on Windows: they press buttons, send keys and read fields. **Nobody has looked at the window.** Layout, readability, contrast, high DPI and screen readers are not covered.

## 9. Windows links on NTFS

| Case (`WindowsLinkTest`) | 3.14.11 | 3.15.3 |
|---|---|---|
| `test_link_to_an_ordinary_file` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_valid_database` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_folder` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_missing_target` | **NOT RUN** | **NOT RUN** |

Exact error in all eight: `[WinError 1314] Клиент не обладает требуемыми правами` (a required privilege is not held by the client), raised by `os.symlink`. The line "OK (skipped=4)" of a separate run proves nothing about links.

Junctions need no such right and are tested in `NoticeTest`. No elevation, Developer Mode or change of rights was attempted.

## 10. Open points

- **D-2, release gate:** where the four link cases may run. Until they pass, R3-03b and C-4 stay open and ATM is not release-ready.
- **Independent review** of this code: not made.
- **Accepted, Option A of cycle 1:** the short race in which the database folder is replaced remains. It is neither eliminated nor larger.
- Local triggers and functions stop mistakes and older versions, not a program that evades them on purpose. Nothing is claimed about power loss.
- C2-T1 can still write to its own databases. ATM does not touch those.
- There is no way back from version 3. The backup holds only the state before the migration.
- Older windows other than C2-T2 were tested by their stores only.
- The junction test fails with the default temporary folder in the environment described in 7.1. Worth one run from an ordinary terminal during the review.
- No known unresolved defect of the implementation.

## 11. Independence

All results here come from the author of the code. They are a self-test and **not** an independent Codex review. No PR, merge, release or deployment was made, and no Codex or Claude Code program was started from ATM.
