# ATM autonomous platform, cycle 3, T2: correction report

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE3_T2_IMPLEMENTATION.md` (`127cebe`, on `main`). Date: 2026-12-29.
Review answered: Codex R1 of cycle 3, `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md` (`4315c1b`).

**Status: corrections for R1-01 to R1-06 implemented and tested by their author. NOT release-ready.** The Windows link gate is still open: 4 of 4 cases NOT RUN.
**These are the implementer's own tests, not an independent Codex review. Whether the R1 findings are resolved is for such a review to decide.**

| Finding | What was done |
|---|---|
| R1-01, migration certifies changed data | Corrected |
| R1-02, editing enabled over an incomplete report | Corrected |
| R1-03, receipt can change its binding | Corrected |
| R1-04, receipt reusable after a failed check | Corrected |
| R1-05, path of the backup can disappear | Corrected; one narrow gap in section 6 |
| R1-06, recovery offered without a baseline | Corrected |
| R1-07 (Low), reads after a failed rollback | Corrected, small change |
| R1-08 (Low), two statements in the T1 report | Corrected here, section 12 |

## 1. Baseline and commits

- Source: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`, clean tree. New branch `development/autonomous-atm-cycle3-t2` from exactly that commit.
- The task asked to stop if the T1 branch was elsewhere. It was at `4315c1b`, one commit further, which only adds the R1 review file. The owner was asked and decided to start from `3704c16`. So the review file is not on this branch.
- Implementation: [`d5f25e05604e51684553a93a2e6e7059082fbcf8`](https://github.com/2255845/atm/commit/d5f25e05604e51684553a93a2e6e7059082fbcf8), pushed without force.
- This report is the next commit and changes only this file. A commit cannot contain its own SHA.

## 2. Corrections

- **R1-01.** Before COMMIT every column of every old row, with its type, is compared with the copy, in all tables of the old version. Rows may be neither missing nor additional. Any difference is rolled back: FAILED. After COMMIT the same comparison is made in one read transaction, on a database that has passed the full check. Other windows can write by then, so only these differences are allowed:
  - a task went on through valid states, and a later event exists for each step. Assignee, result and error may be set only by the step that brings them, and only if they were empty. A finished task is final;
  - an open operation ended. Its old links stay, and an empty link may only lead to a record made later;
  - `acknowledged` went from 0 to 1 on a final operation;
  - new records with higher numbers.

  Projects, events and the baseline must be equal. Anything else is UNKNOWN, with table, record and field in the message.
- **R1-02.** The last step before unlocking is a new check of the screen, after the buttons were set and still under the lock. Text, visibility, reading errors and window errors all end in the locked state with disabled buttons. Only an error of the database after a complete display is treated apart: the window can be used and the results are shown again later. If that error leaves the change open (B4), the window locks at once. A hidden window stays locked until its report has been on the visible screen.
- **R1-03.** The receipt is a frozen object. The presenter keeps its own record of the report, the operations, the text, the surface and the number of the showing. It never takes them from the receipt.
- **R1-04.** Any failed check, any exception and Ctrl+C make the receipt worthless for good. The report has to be shown again.
- **R1-05.** The path is remembered before the copy gets its name. See 6.
- **R1-06.** A version 2 database with neighbouring files is recovered in a private temporary folder first, and its baseline is checked there. Only then can there be a question. See 7.
- **R1-07.** After a failed ROLLBACK `task`, `projects`, `tasks` and `events` refuse, like `snapshot` before.

## 3. Regression tests and results

Commands are in 9. Every test below passed on each system where it ran. Window tests ran on Windows only.

| Finding | Tests |
|---|---|
| R1-01 | `test_preservation.RowsTest` (6): each column of each old row, missing, additional, duplicated and exchanged rows, all allowed and forbidden steps. `PreservationTest` (10): the same through `migrate_database`, before and after COMMIT, and the positive controls |
| R1-02 | `test_shown.ShownTest`: `test_report_that_is_lost_before_the_end_of_the_start`, `…_after_each_action`, `test_report_without_results_is_checked_as_well`, `test_interruption_leaves_the_window_locked`, `test_marking_that_cannot_be_undone_locks_at_once`, `test_locked_window_is_not_unlocked_by_being_shown_again`; `test_gui`: hidden start, broken field on appearing |
| R1-03 | `test_findings.PresenterTest.test_receipt_cannot_be_bound_to_another_operation`, `test_receipts_that_were_not_issued` |
| R1-04 | `test_findings.PresenterTest`: `test_failed_check_is_final`, `test_interruption_between_two_attempts_is_noticed`, `test_error_while_checking_is_final`; `test_shown.ShownTest`: `test_only_an_undisturbed_receipt_is_good`, `test_real_window_is_hidden_and_shown_again` |
| R1-05 | `test_preservation.PublicationTest` (6); `test_shown.StartTest`: `test_path_of_the_copy_survives_an_interrupted_message`, `test_unsure_copy_is_told_as_unsure`, `test_text_says_what_is_known_about_the_copy` |
| R1-06 | `test_preservation.NoBaselineTest` (5); `test_shown.StartTest`: `test_no_question_without_a_good_baseline`, `test_question_with_a_good_baseline` |
| R1-07 | `test_contract.PhaseTest.test_error_at_every_statement_that_cannot_be_rolled_back` |

The R1-02 window tests wrap `App.enable` as probe B3 did, with twelve disturbances: partial text, one letter missing, text changed and restored, window hidden, hidden and shown, reading fails or is empty, window reported invisible, visibility or change counter fails, field replaced, error in a Tk callback. Each is tried after each of the six actions. The tests check the lock, every button, that no way of writing changes a byte, the flags in the file, and the recovery by «Обновить».

**Deliberate defects.** 50 defects were put into the corrected code one at a time, on Linux. Three were not found at first: two led to a new test, `test_value_that_was_there_is_never_replaced`; the third is found by an existing window test that was missing from the selection. All 50 are found now. Those in the window code ran against a stand-in for Tkinter, not a real window.

## 4. Migration: rows and bytes before and after

The probe C1 of the review, run on the code of `3704c16` and on the corrected code. The change is made right after COMMIT.

| Old version, change | `3704c16` | Now |
|---|---|---|
| 1, `tasks` #1 `result` + suffix | SUCCESS | UNKNOWN: «запись #1, поле result» |
| 2, `tasks` #5 `result` + suffix | SUCCESS | UNKNOWN: «запись #5, поле result» |
| 1, `tasks` #2 `error` | SUCCESS | UNKNOWN: «запись #2, поле error» |
| 2, `tasks` #8 `assignee` | SUCCESS | UNKNOWN: «запись #8, поле assignee» |
| 2, `operations` #1 `acknowledged` 1 → 0 | SUCCESS | UNKNOWN: «запись #1, поле acknowledged» |
| 1 and 2, nothing changed | SUCCESS | SUCCESS |

In every line exactly the named row differed from the old one, or none in the last line. The backup was byte for byte the original file (for version 1 SHA-256 begins `5fcbb62c41e9a2f2`), its state EQUAL, and the check itself did not change the database file.

- **After COMMIT**, each column of each table changed alone, versions 1 and 2: never SUCCESS, backup equal to the original.
- **Before COMMIT**, a wrong change of each column that the structure allows: FAILED, and the database is byte for byte the original.
- **Positive controls**, both versions, by a second `Store` after COMMIT: assign, complete, fail, interrupt, create. For version 2 also: mark all as seen, settle an open operation of a task and of a project, apply an open one. All SUCCESS. The tests compare whole rows: old projects, events and all other tasks are identical, and in the changed task only the expected fields differ.

**Limit.** The history does not say who was assigned. If an unassigned task is assigned between COMMIT and the check, ATM accepts any name for that first assignment.

## 5. Receipt

- **Immutable:** `Receipt` is a frozen dataclass. Only the object that was issued counts, not an equal one.
- **Binding:** the presenter's own record holds report, results with their full tokens, text, surface and number. A receipt with another report is refused, also with the same text and the same first eight characters.
- **Showing number:** every `show` counts up and ends the earlier receipt first. The surface counts changes of the text and hiding of the window, also if both are back to normal when the receipt is tried.
- **Invalidation:** changed text, hidden window, other surface, error while reading, asking for visibility or counting, database error while marking, Ctrl+C. Trying a foreign receipt changes nothing.
- **Limits:** only what Tk reports can be counted. Hiding and showing the window without any event being processed in between is not noticed. A receipt says what the program has displayed, not that a person has read it. Code in the same process can get around it.

## 6. Backup: publication and verification

| Publication | When | Message |
|---|---|---|
| none | certain: the name was taken by another file, or nothing has the name | an ordinary error, no copy is claimed |
| CONFIRMED | `publish` returned, or it was interrupted and the file is equal to the original | path, checked or not, present state |
| UNCERTAIN | interrupted, and the file is different, unreadable, gone again, or could not be looked up | «могла быть создана», the path, and the present state |

- `verified` and `Copy` (EQUAL, DIFFERENT, MISSING, UNREADABLE) are independent of this. An unverified copy is never called verified.
- If the result dialog fails or is interrupted, the program ends, but the full text with the path goes to stderr and to an error dialog. If that fails too, it goes to a new `atm-notice-….txt` next to the database.
- **Remaining gap:** an interruption in the few Python steps between the return of the migration and the dialog code is not caught. If the process is killed, nothing can be told. In both cases the next start shows the version of the database and, if it asks about a migration, names the copies.

## 7. Version 2 without a baseline: no questions

`NoBaselineTest` and `StartTest` used an unreleased C2-T1 database made by its real code, and version 2 databases with a missing or malformed baseline. Each was combined with: no neighbour, empty and zeroed `-journal`, interrupted write, foreign `-journal`, empty and foreign `-wal`, commit only in `-wal`, WAL mode without files, foreign `-shm`, a folder, several files, and a file that cannot be read.

- Whole program: **0 questions, 1 error message**, and every file in the folder has the same name and bytes as before. The database is never given to SQLite.
- If the neighbour cannot be assessed, the refusal is the same even for a good database: «базу версии 2 нельзя безопасно проверить».
- Control: with a valid baseline and an empty journal, an interrupted write, a commit in `-wal`, or WAL mode, there is exactly one question. "No" changes nothing. "Yes" adds one new file and leaves the old ones.

## 8. Changed files

| File | Reason |
|---|---|
| `app/atm_app/store.py` | R1-01, R1-05, R1-06, R1-07 |
| `app/atm_app/presenter.py` | R1-03, R1-04 |
| `app/atm_app/gui.py` | R1-02, counting of changes for R1-04, texts and last channel for R1-05 |
| `app/README.md` | Behaviour as implemented (in Russian, like the interface) |
| `app/tests/test_preservation.py` (new) | R1-01, R1-05, R1-06 |
| `app/tests/test_shown.py` (new) | R1-02, R1-04, R1-05, R1-06 in the real window |
| `app/tests/test_findings.py` | R1-03, R1-04; existing cases show the report again after a failed check |
| `app/tests/test_gui.py` | A hidden window is now expected to be locked; the receipt is taken from the presenter |
| `app/tests/test_operations.py` | The test surface counts changes |
| `app/tests/test_contract.py` | R1-07 |

`model.py` and `service.py` did not need a change. No test was removed or weakened. The old test in which a repeated acknowledgement followed a failed one now shows the report again, because R1-04 requires it.

## 9. Environments and results

Command in `app/`: `python -B -X utf8 -m unittest discover -s tests -t . -v`. On Windows the same modules were started in groups to save time, with `-m unittest -v` and the names of the modules: the store tests side by side, the window tests one after another.

| System | Python / SQLite / Tk | Result |
|---|---|---|
| Windows 11 Pro 26H2, build 26300.10253, NTFS, normal account | 3.14.11 / 3.50.4 / 9.0.5 | 317 tests, **309 passed, 8 skipped**, 0 failed |
| the same | 3.15.3 / 3.53.4 / 9.0.5 | 317 tests, **309 passed, 8 skipped**, 0 failed |
| Linux, ext4, root, no Tkinter | 3.11.18 / 3.45.1 | 236 tests, 231 passed, 5 skipped, 0 failed |
| the same | 3.12.3 / 3.45.1 | 236 tests, 231 passed, 5 skipped, 0 failed |
| the same | 3.13.18 / 3.55.0 | 236 tests, 231 passed, 5 skipped, 0 failed |

| Module | Tests on Windows |
|---|---|
| `test_core` / `test_operations` / `test_findings` | 68 / 46 / 50 |
| `test_contract` / `test_legacy` / `test_migration` | 17 / 12 / 16 |
| `test_preservation` | 27 |
| `test_gui` / `test_shown` | 67 / 14 |

- The full Linux suite ran on exactly the committed files, on all three versions. That also closes the gap named in the review of T1.
- On Linux `discover` prints "238 tests, 7 skipped", because it counts the two window modules as one skipped test each. Their 81 tests did NOT run there.
- **The first Windows run had errors:** three tests of `test_shown`, 16 errors, the same on both versions. The helper `renew()` closed a window twice. One line of this helper was corrected and the whole module was repeated on both versions: 14 of 14 passed. The other modules were not repeated, because none of their files changed. The table has the final results.
- `TEMP` and `TMP` were set to a folder on `D:` for the test processes. The tested files have the same SHA-256 as the committed ones (all Python files of `atm_app` and `tests`).
- Skipped on Windows: the four link cases, three Linux-only cases (folder permissions, folder sync, file size limits), and `test_folder_without_permission`, which would have to change permissions. Skipped on Linux: the four link cases and `test_windows_handle`.

A skipped test is NOT RUN, not passed.

## 10. Window tests

Automated tests of real Tkinter widgets on Windows. They press buttons, send events, hide, minimize and show the window and read its fields. **Nobody has looked at the window.** Layout, readability, contrast, high DPI and screen readers are not covered. Dialogs are answered by the test.

## 11. Windows links on NTFS

| Case (`test_operations.WindowsLinkTest`) | 3.14.11 | 3.15.3 |
|---|---|---|
| `test_link_to_an_ordinary_file` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_valid_database` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_folder` | **NOT RUN** | **NOT RUN** |
| `test_link_to_a_missing_target` | **NOT RUN** | **NOT RUN** |

Exact error in all eight: `[WinError 1314] Клиент не обладает требуемыми правами` (a required privilege is not held by the client), raised by `os.symlink`. The separate run says "Ran 4 tests … OK (skipped=4)", which proves nothing about links.

Junction and Linux tests do not replace these. No elevation, Developer Mode or change of rights was attempted.

## 12. Low findings

- **R1-07:** corrected, see 2.
- **R1-08:** two statements in the T1 report were wrong. (a) The legacy matrix lists 24 raw statements, but the first round that starts from version 1 has 23: that database has no `operations` table yet, so its DELETE is left out. (b) Unsafe characters in messages are replaced by spaces, not written as escapes. The T1 report itself was not changed.

## 13. Open points

- **Release gate (D-2):** where the four link cases may run. Until they pass, R3-03b and C-4 stay open.
- **Independent review** of this code: not made.
- **Accepted, Option A of cycle 1:** the short race in which the database folder is replaced remains. It is neither eliminated nor larger.
- **Limits named above:** first assignee (4), unobserved transitions (5), interruption before the dialog and killed process (6).
- **Power failure:** no guarantee, as before.
- **Junction test in the default temporary folder:** `test_replaced_folder_is_noticed_before_any_text_is_written` failed there with error 80 in T1. This time it passed there on both versions. The code it tests did not change, and the cause of the earlier error is not known.
- No new decision is needed from the owner except D-2.

## 14. Self-test

All results here are from the implementer. They are not an independent Codex review, and this report does not claim that R1 is resolved.
