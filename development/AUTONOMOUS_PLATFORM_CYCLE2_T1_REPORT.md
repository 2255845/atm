# ATM autonomous platform, cycle 2, T1: implementation report

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T1_IMPLEMENTATION.md` (on `main`).
Date: 2026-12-29. Status: **implemented and tested; one acceptance gate is open.** Code: `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa`.

| Finding | Result |
|---|---|
| R3-03a, uncertain COMMIT | Fixed. After an error, a crash or a restart the answer is read from the database, and nothing can be repeated before it is known. |
| R3-03b, unsafe notice file | Fixed in code, **not fully resolved**. On Linux every required object was tested. On Windows NTFS the four symbolic link cases are **NOT VERIFIED**: see 7.1. |

The task did not allow commit or push. The work was finished and reported without them. The owner then allowed publishing
the code and this report on this branch (2026-12-29). No pull request, merge, deployment, installation or system setting
change was made. No real Claude Code or
Codex CLI was started. Only synthetic databases in temporary folders were used.

## 1. Baseline and working tree

- Branch `development/autonomous-atm-cycle2-t1`, HEAD `7f74af5815d85f1741f62232a900727b6d29c548`. The tree was clean before the work.
- All code changes are in commit `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa`: 7 files changed, 1156 insertions(+), 209 deletions(-) in tracked files, and two new files: `app/tests/test_operations.py` (1056 lines) and this report.
- Governance documents, owner decisions, plans and earlier reports were not touched. No dependency was added. The minimum
  stays Python 3.11. The folder race policy of T3 (option A) is unchanged.

| File | Reason |
|---|---|
| `app/atm_app/model.py` | Kinds and states of an operation; operations in the snapshot |
| `app/atm_app/store.py` | Schema 2, two transactions and the fence, migration with a verified backup, exclusive file creation |
| `app/atm_app/service.py` | The `committed` callback is gone: what was saved is read from the operation, not reported on the way |
| `app/atm_app/gui.py` | Messages per state, write lock while anything is open, button «Разобрать операцию», migration question, new notices |
| `app/tests/test_operations.py` | New: operations, crashes, windows, migration, notices |
| `app/tests/test_core.py`, `app/tests/test_gui.py` | New window tests; changes of older tests are listed in 5.3 |
| `app/README.md` | User instructions (in Russian, like the interface) |
| this report | |

## 2. Protocol for R3-03a

Every change is an operation with a random 128-bit token in the new table `operations`.

1. **T1, intent.** One transaction records the token, the kind and the subject. It changes nothing else.
2. **T2, apply.** One transaction makes the change and marks the operation `applied`, only if it is still an `intent`.
3. **F, fence.** One transaction turns an `intent` into `abandoned`, or finds that it is `applied`. SQLite allows one writer
   at a time, so either T2 or F comes first. After F the answer is final: a late T2 finds no intent and is refused.

| State | Meaning | May the user repeat? |
|---|---|---|
| `intent` | another window is working, or it was interrupted | no, settle it first |
| `applied` | the change is in the database | no |
| `abandoned` | the change is not there and never will be | yes |
| unknown (only in the memory of a window) | a COMMIT reported an error and F has not succeeded yet | no |

- Only one intent can be open in the whole database (unique index and triggers). While it is open no window can change
  anything; reading works.
- An error of COMMIT is never interpreted. The state is unknown from just before COMMIT until F has read the database.
  Times, titles, waiting or a check whether a process is alive are not used as proof.
- If ROLLBACK fails too, the stuck connection refuses everything, including F. Other connections cannot settle either
  while its lock is held. This was tested with independent connections.
- The start of a simulation and the intent of its outcome are written in one transaction. So a crash during a simulation
  shows as an open outcome, and another window cannot mark a live simulation as interrupted without closing that outcome
  first. After that the first window can no longer save its outcome.
- The simulator runs only after the start is confirmed. A failed attempt to save the outcome is not repeated.
- Results stay unacknowledged until the screen has been refreshed completely. After a crash they are shown once more.
- C-3: a task with the same project, title and description is refused if another window has created it since the last
  refresh. It is shown, and pressing the button again creates a second one. This protects against an old screen; it is not
  an idempotency key.
- Contradictions stop everything with the number of the operation: a wrong event, a wrong order, a start without an
  outcome, a record without an operation, an open operation that its task no longer allows.

### 2.1 What happens at each point

| Failure | In the database | What the user sees |
|---|---|---|
| T1 lost, or a crash before its COMMIT | nothing | not saved; may be repeated |
| Crash after T1 | `intent`, no change | at the next start: not finished, do not repeat; «Разобрать операцию» gives "not saved" |
| T2 reports an error, change not written | `intent`, then `abandoned` by F | not saved; text kept in the fields |
| T2 reports an error, change written | `applied` | saved, with the error; fields cleared |
| T2 reports an error and F fails too | `intent` or `applied` | НЕИЗВЕСТНО, do not repeat; every write is blocked until «Обновить» succeeds |
| Crash after T2 | `applied`, unacknowledged | at the next start: saved |
| Crash during a simulation | start `applied`, outcome `intent` | start saved, outcome not finished |
| Crash during COMMIT with a journal left | decided by the journal | recovery into a new file as in T3, then as above |

`PRAGMA synchronous = EXTRA` is set. The process crash guarantees above were tested. **Nothing is promised for power loss**:
disks may confirm early, and Windows documents no way to make a file name durable.

## 3. Migration from version 1 (C-1, C-2)

1. A version 1 database is recognised from its header and is not opened by the program without consent. The question
   defaults to "No". A refusal leaves every byte as it was.
2. After consent the write lock is taken and the whole database is checked. An exact copy is saved under a new name
   `<name>-v1-backup-<date>-<time>-<code>.db`. An existing file is never replaced.
3. The copy is opened, checked completely and compared byte for byte. The original is then compared with the copy again.
4. Only now one transaction adds the table, index and triggers and sets version 2. Existing rows are not changed.
5. If COMMIT reports an error, the file itself decides whether it is still version 1 or a complete version 2. After a
   crash the next start decides in the same way. The backup is always kept.

There is no way back except the backup, which lacks everything done later.

**Windows of earlier versions.** The real code of T1 (`8a35c37`), T2 (`2d67915`) and T3 (`dd4ad9c`) was run with a window
opened before the migration. After it, creating a project, creating a task and changing a task were all refused, and the
file did not change by a byte. T1 and T2 are stopped by the triggers of the database, T3 by its own version check. None of
them can open version 2 again. Data that is already loaded can still be read there.

## 4. Notices for R3-03b

The old file `<database>-saved.txt` is no longer read, written or created. A message that the window cannot show goes to a
new file `atm-notice-<32 random hex digits>.txt` in the folder of the database.

| | Linux | Windows |
|---|---|---|
| Creation | `openat` in the opened folder with `O_CREAT`, `O_EXCL`, `O_NOFOLLOW` | `CreateFileW` with `CREATE_NEW` and `FILE_FLAG_OPEN_REPARSE_POINT` |
| Replaced folder | the opened folder is compared before anything is created | the final path of the new file is compared before any text is written; an empty new file may stay in the other folder |
| Written to disk | `fsync` of the file and of the folder | `os.fsync` (`_commit`, which calls `FlushFileBuffers`) of the file; nothing is claimed about its name |

- If a name is taken, two more random names are tried. An existing object is never opened, followed, extended or replaced.
- Success is reported only after writing, flushing, syncing and closing have worked. A partial file stays and is never
  deleted by the program. If the notice fails, the window stays locked and nothing claims that a file was written.
- The notice is only a convenience: the exact answer is in the database.
- Names `atm-notice-…` are refused for databases.
- Microsoft's documentation does not promise that `CREATE_NEW` refuses every kind of link. That is why 7.1 matters.

## 5. Tests

### 5.1 Commands and results

From `app/`: `python -B -m unittest discover -s tests -t .`

| Environment | Result |
|---|---|
| Linux ext4, Python 3.11.18 and 3.12.3 (SQLite 3.45.1), 3.13.18 (SQLite 3.55.0) | 110 tests pass on each. The 49 window tests are skipped as one module: no Tkinter here |
| Windows 10.0.26300 NTFS, Python 3.14.11 (SQLite 3.50.4) and 3.15.3 (SQLite 3.53.4), one full run each | 159 tests: 157 without an error, **1 failure and 1 error, both mistakes of the tests** |
| The same Windows, only these two tests after correcting them | both pass on both versions |

The full set was **not** run again on Windows after the correction. Only `test_operations.py` changed, by two places:
a second connection was not closed, so Windows did not delete the test file (`test_equal_requests_at_the_same_time_are_told_apart`), and
a file seen through a junction was counted twice (`test_replaced_folder_is_noticed_before_any_text_is_written`). The application code is the same.

Skipped on Windows: the four symbolic link cases (NOT VERIFIED, see 7.1), `test_folder_open_to_others_is_refused` (Linux
permissions) and `test_real_write_error_of_commit` (needs a Linux file size limit; it passes on Linux). The Windows cases that did
run include a text, an empty file, a database, a read-only file, a hard link, a folder, a junction, a junction to nothing, a taken
name, five processes at once, a folder replaced by a junction, a folder without permission, and failures of writing,
flushing, syncing and closing. The last group is simulated by a stand-in for the file, not by a real disk error.
On Linux a named pipe and all four link cases ran too.

### 5.2 Evidence that the tests can fail

- **T3 code through the window** (Linux, stand-in for Tk). R3-03a: the COMMIT of a new task works and then reports an
  error. T3 says "unknown", and pressing the button again creates a second task (2 tasks). The new code says "saved" and
  stays at 1. R3-03b: another ATM database is named `atm.db-saved.txt`. T3 appends text to it. The new code leaves it alone
  and creates a notice.
- **36 deliberate defects**, one at a time, in a copy of the new code: 25 in storage and 11 in the window. All 36 make at
  least one test fail. Three were missed at first (a fence that closes foreign operations, a backup that is not compared, a
  notice without `fsync`), and tests were added for them. The defects in the window were run on Linux with the stand-in.
- The new tests of the operations table, migration and notices cannot run on T3 itself, because T3 has none of these. For
  them the deliberate defects are the evidence. **Not every new test has its own defect**: the defects were chosen per
  guarantee, not per test.

### 5.3 Older tests that were changed

| Test | Change and reason |
|---|---|
| `test_commit_that_ends_with_an_unknown_outcome_is_not_called_unsaved` | Removed. It required the text "unknown" after every such error. `BoundaryOfCommitTest` replaces it with the exact answer at every COMMIT of every action. |
| `test_all_channels_of_the_window_fail` | Expects the new notice instead of `-saved.txt` |
| Tests that leave a task `running`, then interrupt it or write from another window | The open outcome must be settled first. That is the new rule; where it matters, the refusal is checked as well. |
| `test_whole_database_is_checked_under_the_write_lock…` and similar in `IntegrityTest` | "complete" and "fail" are no longer separate writes: an outcome belongs to its start |
| `test_database_written_by_t1_opens` | Needs the migration first |
| Tests of refused versions | Version 3 instead of 2; version 1 with its own schema |
| Helpers that damage or crash a database | Go through operations, because the triggers now refuse direct changes |
| `test_application_imports_no_network_process_or_thread_modules` | `msvcrt` and low-level file opening were added to the list on purpose |

### 5.4 Speed

Each action now takes two or three checked transactions, so writing takes about twice as long as in T3.

| Events in the database | Refresh | Write | Write and acknowledge | Migration |
|---|---|---|---|---|
| 1,000 | 5 ms | 12 ms | 19 ms | 36 ms |
| 10,000 | 54 ms | 92 ms | 139 ms | 145 ms |
| 100,000 | 596 ms | 973 ms | 1,468 ms | 1,506 ms |

Measured on the Windows computer with Python 3.14.11. Version 3.15.3 is slightly faster.

## 6. Deviations

- The notice of an unknown state contains no error text, because such texts can be long. It is still in the window and on stderr.
- A migration that is interrupted by Ctrl+C exactly at COMMIT is not resolved at once but at the next start.

## 7. Open gates and risks

1. **Windows symbolic links (C-4): open.** The account has no right to create them (error 1314), so a link to a file, to a
   database, to a folder and to nothing were skipped as NOT VERIFIED. No right was requested and Developer Mode was not
   turned on. To close this, run `python -B -m unittest tests.test_operations.NoticeTest -v` from `app/` under an account that has the
   right and check that nothing is skipped. Until then R3-03b must not be called fully resolved.
2. Power loss: see 2.1. Not tested.
3. A program that ignores locks and changes files in the folder right after a check can still do damage (option A of T3).
4. A journal of another ATM database with matching numbers may pass the recovery check, as in T3. Recovery writes a new file only.
5. Nobody has looked at the new window by eye. Tests check that everything fits at 900x600 and 1100x700.
6. No independent review has been made.
7. The test copy `D:\GH\Projects\_atm_c2t1_impl` (code, earlier versions and test output) is still on the Windows computer. It is not
   a repository and can be deleted.

## 8. Next step

Stop, as the task requires. The owner decides how to close gate 7.1 and when to start the review.
