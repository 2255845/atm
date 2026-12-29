# ATM autonomous platform, cycle 2, T2: implementation report

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T2_IMPLEMENTATION.md` (on `main`). Plan: `development/AUTONOMOUS_PLATFORM_CYCLE2_T2_PLAN.md`.
Review: `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md` at `5a2588dec8ad724566641ffbe8de5c964b3deead`. Date: 2026-12-29.

**Status: partial. NOT release-ready.** Eight findings are fixed in code and tested. The mandatory Windows gate **C2R1-05 is UNRESOLVED**:
Windows did not let this account create symbolic links (error 1314), so the four cases were NOT RUN. R3-03b and C-4 therefore stay open.
All results here are the author's own. No independent review has been made.

| Finding | Disposition |
|---|---|
| C2R1-01, unknown first COMMIT | Fixed |
| C2R1-02, acknowledgement drops unresolved state | Fixed |
| C2R1-03, results acknowledged without being shown | Fixed |
| C2R1-04, identity and coverage of operations | Fixed; one deviation, see 5 |
| C2R1-05, Windows symbolic links | **UNRESOLVED: 4 of 4 cases NOT RUN** |
| C2R1-06, old windows write after the migration (High) | Fixed |
| C2R1-07, ambiguous migration | Fixed |
| C2R1-08, ownership of handles | Fixed |
| C2R1-09, claims, diagnostics, WAL | Fixed; record helpers by narrower claims, not by more checks |

## 1. Baseline and commits

- Branch `development/autonomous-atm-cycle2-t1`. Start: `4d2333be90852f5a68592b2a8dde25165caffba6`, clean tree, equal to the remote.
- Plan, code, tests and README: [`f90fd66b5249cf0a971c0db67a3399adb0758560`](https://github.com/2255845/atm/commit/f90fd66b5249cf0a971c0db67a3399adb0758560), 19 files, +2904 −235, pushed without force.
- This report is the next commit on the branch and changes only this file. A commit cannot contain its own SHA; it is the last commit that touches [this file](https://github.com/2255845/atm/commits/development/autonomous-atm-cycle2-t1/development/AUTONOMOUS_PLATFORM_CYCLE2_T2_REPORT.md).

| File | Reason |
|---|---|
| `app/atm_app/store.py` | Write authorization, baseline, checks of operations, unknown first COMMIT, acknowledgement, migration outcomes, handles, diagnostics |
| `app/atm_app/model.py` | `Operation.sent`: whether the change itself was ever sent |
| `app/atm_app/gui.py` | Texts of the unknown states, all results shown, acknowledgement after display, unknown migration |
| `app/tests/test_findings.py` | New: 01, 02, 04, 07, 08, 09 at the store |
| `app/tests/test_legacy.py`, `app/tests/legacy/` | New: 06. The model and store of T1 (`8a35c37`), T2 (`2d67915`) and T3 (`dd4ad9c`), byte for byte |
| `app/tests/test_gui.py` | New window tests for 01, 03 and 07 |
| `app/tests/test_core.py`, `app/tests/test_operations.py` | Adapted, see 4.3 |
| `app/README.md` | Behaviour as implemented, with narrower claims (in Russian, like the interface) |

## 2. Findings

### C2R1-01: fixed

An operation counts as unknown from just before its first COMMIT until the database has answered. If the fence fails too, the message starts with
«НЕИЗВЕСТНО, записано ли намерение», says that the change was not started and that it must not be repeated. The window stays locked, and the
emergency notice is written if no Tk channel works. A change that was rolled back while its intent is still open has its own text as well.

- Evidence: `FirstCommitTest` (saved and lost COMMIT, fence failing repeatedly, database gone, repeated submission, second window, restart, later success);
  `test_nothing_is_possible_while_the_answer_is_missing`, `test_unknown_first_commit_without_any_channel_and_after_a_restart` and
  `test_rolled_back_change_with_an_open_intent_is_not_called_finished` in real windows.
- Residual risk: if every channel and the notice fail, only stderr is left. After a restart the answer comes from the database.

### C2R1-02: fixed

`acknowledge` refuses the whole list if this window has not settled one of the tokens, still owes its outcome, or finds it open in the database or
in a state other than the one it knows. Local entries go only after COMMIT.

- Evidence: `AcknowledgeTest`, called on the store: open intent, unknown first and second COMMIT, failed fence, live outcome, applied, abandoned, repeated, error of the acknowledgement itself. After each refusal the rows, the local state and the block on writing are unchanged.
- Residual risk: none known.

### C2R1-03: fixed

There is no limit on the number of results; unresolved ones come first and the field scrolls. A result is acknowledged only if the window is on the
screen, the start is over, the refresh is complete and the field holds exactly the text that names it. Results stay until the next action of the user.

- Evidence, in real windows: five projects and an open task; every line present and the end of the field reachable; exactly the five acknowledged; nothing acknowledged while the window is hidden, when the text is cut, or when either of the two refreshes at the start fails; restart.
- Residual risk: the program knows that the text was in a visible window, not that a person has read it. Another window may cover it.

### C2R1-04: fixed

- The new table `baseline` holds one unchangeable row: the highest project, task and event number at the migration (0 in a new database). Older
  records need no operation, and none is invented for them. After the baseline the n-th applied operation must name exactly the n-th new record.
- Unique indexes forbid a second applied creation of one project or task. Names must match, tokens must be 32 lower-case hexadecimal digits,
  subjects at most 80 characters without unsafe ones.
- Evidence: `IdentityTest`: duplicate, exchanged (with and without matching names), wrong, missing first, missing later and dangling references, malformed token, control characters, oversized subject, changed, missing and doubled baseline. For duplicates the index refuses them, and the check also finds them with the index removed.
- Residual risk: a deliberate forgery that keeps everything consistent is not detected.

### C2R1-05: UNRESOLVED

Windows 10.0.26300, NTFS, Python 3.14.11 and 3.15.3, ordinary account. Each case was tried on both versions and stopped at `os.symlink`, before any ATM code ran:

| Case | Result | Error |
|---|---|---|
| Link to an ordinary file | **NOT RUN** | `[WinError 1314] Клиент не обладает требуемыми правами` (a required privilege is not held by the client) |
| Link to a valid ATM database | **NOT RUN** | the same |
| Link to a folder | **NOT RUN** | the same |
| Link to a missing target | **NOT RUN** | the same |

Consequence: that a notice never follows a symbolic link in Windows is not proved. The four cases pass on Linux, which is no evidence for Windows.
No right was requested or worked around.

Passed on Windows on both versions: text, empty file, database, read-only file, hard link, folder, junction, junction to nothing, taken name, five
processes at once, folder replaced by a junction, and injected failures of writing, flushing, syncing, closing and handle transfer.
NOT RUN there: a folder without permission. The test would have to change an ACL, which this task forbids. It passes on Linux.

To close the gate, run `python -B -m unittest tests.test_operations.NoticeTest -v` from `app/` under an account that already has the right. No link case may be skipped.

### C2R1-06: fixed

Every trigger that allows a write calls the SQL function `atm_writer`. Only the current `Store` registers it, on its own connection. The function returns
the token of the active operation only for the one row that the store has just announced. The trigger compares it with the token, kind and target of the open intent.
A connection without the function gets `no such function: atm_writer` before anything is written.

- **Old versions in separate processes** (`LegacyTest`, Linux and Windows). Each of T1, T2 and T3 opened a version 1 database before the migration. Its own store methods for creating projects and tasks and for each status change were tried, and direct SQL on every table.

| State | T1 | T2 | T3 |
|---|---|---|---|
| Before the migration | writes, as expected | writes | writes |
| Just migrated; no open operation | refused | refused | refused |
| Open intent of a task (the case of the review); of a project | refused | refused | refused |
| Open outcome of a simulation; after it | refused | refused | refused |
| While a change is being applied; after it | refused | refused | refused |
| After a restart of the current version | refused | refused | refused |

  After every refusal the file bytes and all rows were unchanged. Between and after the attempts the current version kept working. The same test
  **fails on the code of T1 of this cycle** (`38c6ed6`), so it reproduces the finding.
- **Current connections** (`AuthorizationTest`): wrong token, project, task, status and row, a second row, unannounced changes of projects, tasks, events, operations and baseline are refused.
- Residual risk: a program that registers its own `atm_writer` and knows the token, or that removes the triggers, can write. This protects against old versions and mistakes, not against forgery. It relies on the setting `trusted_schema`, which the store turns on itself; without it writing fails and reading works.

### C2R1-07: fixed

After any error, and also after success, the original and the backup are read again. There are three answers, each with the path of the backup:

| Answer | Condition |
|---|---|
| Migrated | The same file opens as a complete version 2, holds every old record, and the backup equals the original image |
| Unchanged, version 1 | The same file equals the original image byte for byte, with nothing next to it |
| **Unknown** | Everything else. The window says not to restore, replace or repeat anything until ATM has opened and checked the original |

If COMMIT was never sent but another program changed the file, the message says that ATM did not change it.

- Evidence: `MigrationOutcomeTest` and the older `MigrationTest`: COMMIT saved or lost and then an error, files appearing next to the database, failing ROLLBACK, replaced file (on Windows the open file cannot be replaced, which is checked), damaged backup, changed old record, Ctrl+C at COMMIT, process ending just before and just after COMMIT. `test_migration_needs_consent`: consent, default No, and the message of the unknown state.
- Residual risk: a process that dies cannot print the path. The backup is then found by its name next to the database.

### C2R1-08: fixed

One owner at a time: the Windows handle, then the descriptor, then the raw file, then the buffered file. Each step closes what it owns if the next one fails. The length of the final path is checked before the buffer is used.
On Linux the folder is compared again before it is synced.

- Evidence: `HandleTest` and `NoticeTest`: injected failure of the conversion, of both wrapping steps, of closing, a final path that is empty or too long. The handle case ran on Windows.
- Residual risk: a new but empty file can stay behind after such an error, as before.

### C2R1-09: fixed

- Messages name the record, the field and the reason, never the value.
- Times must have the form that every version writes, `2026-01-01T00:00:00.000000+00:00`, and be real dates.
- An empty `-wal` or `-shm` counts as present. Next to a database that is not in WAL mode it is refused, also by recovery.
- `task()`, `projects()`, `tasks()` and `events()` still check single records only; this is now said in the code. Every refresh and every write checks the whole database, and the README claims no more.
- Evidence: `DiagnosticsTest`, `RecoveryTest`. Residual risk: a version 1 database with a time in another form is refused and not migrated. No version of ATM wrote one.

**C2R1-10** (not part of this task's list) was only touched in the README: its claim about links now names what was tested and what was not.

## 3. Migration and data

Old projects, tasks and events are compared with the backup after the migration. Consent, default No, the verified copy before the first change and "never replace a file" are as before. The accepted folder race of T3 (option A) is neither changed nor claimed to be gone.

## 4. Tests

### 4.1 Full runs

From `app/`: `python -B -m unittest discover -s tests -t .` (on Windows with `-X utf8` and `-v`)

| Environment | Result |
|---|---|
| Linux, ext4, Python 3.11.18 and 3.12.3 (SQLite 3.45.1), 3.13.18 (SQLite 3.55.0) | On each: `Ran 152`, OK, 2 skipped: the window tests as one module (no Tkinter there) and the Windows handles |
| Windows 10.0.26300, NTFS, Python 3.14.11 (SQLite 3.50.4) | `Ran 206 tests in 99.701s`, OK, 8 skipped |
| The same, Python 3.15.3 (SQLite 3.53.4) | `Ran 206 tests in 97.513s`, OK, 8 skipped |

- Skipped on Windows, the same on both: the four link cases, the folder without permission, and three Linux-only tests (folder open to others, sync of the folder, file size limit).
- The files tested on Windows are identical to those in `f90fd66`. After the last Linux run only the wording of one skip message in `test_operations.py` changed; that module was run again on 3.13 and passed.
- Python 3.11 to 3.13 were **not** run on Windows, and the window was **not** run on Linux with real Tk.

### 4.2 Can the tests fail?

55 deliberate defects were put into copies of the code, one at a time, on Linux; those of the window ran with a stand-in for Tk. Each makes at least one test fail or, in one case, stops the run.
Two were missed at first (acknowledging before the start is over, and a failed ROLLBACK that is called unchanged). The tests were extended for them. Not every new test has its own defect.

### 4.3 Older tests that were changed

| Test | Change and reason |
|---|---|
| Matrix of errors at every COMMIT | Now requires the first COMMIT to be unknown too. It accepted the defect of 01 before. |
| `test_open_operation_next_to_finished_ones` | Now requires that an open operation refuses the whole list |
| `test_error_of_commit_that_cannot_be_resolved_names_the_copy` | Expects "unknown" instead of "not completed", and the backup bytes |
| Contradictory operations | New messages. Two cases use other records, because the stricter check stops earlier in the old ones. |
| Unknown status | The message no longer repeats the value |
| Helpers that crash inside a write | Register `atm_writer` themselves, and use real times instead of `x` |
| `test_change_without_an_operation_is_refused_by_the_database` | Expects the new refusal |
| Direct rules of the operations table | Run with the new triggers removed, to show that the older rules hold by themselves |
| `test_description_is_short_and_safe` | Was `…_and_printable`. A fixed list of unsafe characters replaces Python's own, which differs between versions. |
| Files next to a database | `-shm` and `-wal` have their own cases now, also empty |
| `test_folder_without_permission` | **Weaker on Windows:** not run there, because it changed an ACL. Unchanged on Linux. |
| Allowed imports | `io` and `re` added |

### 4.4 Not tested

Power loss, a full disk, the speed (not measured again), assistive technology, and the look of the window by a person.

## 5. Deviations

- **Databases of the unreleased build `38c6ed6`** (version 2 without `baseline`) are refused and left unchanged. Which of their records are older cannot be proved afterwards. The version 1 backup made by that migration can be migrated again, but changes made since then would not be in it. No real database of that build is known to the author.
- The schema number stays 2, because no version 2 has been released.

## 6. Prohibited actions

None was performed: no pull request, merge, deployment, release, other branch, force push, installation, elevated right, Developer Mode, ACL or system setting; no secrets, provider or billing access;
no real Claude Code or Codex was started. Governance documents and earlier reports are unchanged. All databases were synthetic and in temporary folders.

The test copy `D:\GH\Projects\_atm_c2t2` (code and test logs) is still on the Windows computer, like `_atm_c2t1_impl` from T1. Neither is a repository; both can be deleted.

## 7. Next step

Stop, as the task requires. **The release hold stays in force.** Open for the owner: where the four link cases can be run, and when the independent review starts.
