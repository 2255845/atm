# ATM autonomous platform, cycle 2, T2: implementation plan

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T2_IMPLEMENTATION.md`. Findings: `development/CODEX_AUTONOMOUS_PLATFORM_CYCLE2_R1_REVIEW.md` at `5a2588dec8ad724566641ffbe8de5c964b3deead`.
Start: branch `development/autonomous-atm-cycle2-t1`, HEAD `4d2333be90852f5a68592b2a8dde25165caffba6`, clean tree. The application files are those of `38c6ed62b97fd5f0e17d5d55d7f7505a0d9572fa`.

## 1. Findings, design and tests

| Finding | Code | Design | Tests |
|---|---|---|---|
| C2R1-01 | `model.Operation`, `Store._transaction`, `_intend`, `gui.tell`, `compose`, `notice_text` | An operation is unknown from just before the first COMMIT too. A local field tells whether its change was ever sent. The text says that the change was not started, that the record of the intent is unknown, and that it must not be repeated. Such a state counts as "may be saved", so the notice stays available. A rolled-back change whose intent is still open gets its own text. | Persisted and rolled-back first COMMIT with a failing fence, no database, no Tk channel, restart, another window, later success |
| C2R1-02 | `Store.acknowledge` | Refuse before the transaction if this window has not settled the token or still owes its outcome. In the transaction every token must be final in the database; one bad token refuses all. Local entries go only after COMMIT. | Each state named in the task, called on the store |
| C2R1-03 | `gui.App.reload`, `confirm`, `compose` | No limit on the number of results; unresolved ones first. A report carries the tokens that its text tells about. They are acknowledged only when the window is on the screen, the refresh is complete and the text field holds exactly that text. Results stay on the screen until the next action of the user, so a later refresh by Tk cannot replace them. | Real windows: five projects and an open intent, failure between the two startup refreshes, restart |
| C2R1-04 | schema, `check_operations`, `read_operation` | See 3 | Corruption tests listed in the task |
| C2R1-05 | tests | The four link cases are separate subtests. The test that changed an ACL is no longer run on Windows. | See 5 |
| C2R1-06 | schema, `Store._write` | See 2 | Real T1, T2 and T3 code in separate processes |
| C2R1-07 | `migrate_database`, `gui.open_store` | See 4 | Faults named in the task |
| C2R1-08 | `create_new`, `windows_create_new` | One owner at a time: the handle, then the descriptor, then the file object. Each step closes what it owns if the next one fails. The length of the final path is checked. | Injected failures of each step |
| C2R1-09 | `read_*`, `sidecars`, README | Diagnostics name the record, field and reason, never the value. Times must have the one format that all versions write. An empty `-wal` counts as present and must fit the journal mode. Record helpers say that they check one record only. | One test per change |

## 2. C2R1-06: who may write

**Cause.** The triggers of T1 ask whether *any* intent is open. While a current window has one, a T1 or T2 window that was opened before the migration passes them.

**Proposal.** Every trigger on `projects`, `tasks`, `events` and `operations` calls the SQL function `atm_writer`. Only the current `Store` registers it, on its own connection.

- SQLite compiles the triggers of a table together with the statement that changes it. A connection without the function gets `no such function: atm_writer` before anything is written. Prepared statements are compiled again after the schema change of the migration, so an old open window is covered.
- The function returns the token of the active operation only if the row is exactly the one that the store has just announced (table, target, old and new status). An announcement is used once. Otherwise it returns an empty text.
- The trigger compares the result with the token of the open intent and also checks its kind and target. So a current connection with the wrong token, kind, project, task or row is refused as well.
- Creating an intent, ending it and acknowledging it are announced in the same way.
- `UPDATE` and `DELETE` of projects, `DELETE` of tasks and `REPLACE` are refused for everybody, because no version of ATM uses them.

**What was considered.** SQLite allows functions of the application in triggers only while `trusted_schema` is on. It is on by default, and the store turns it on explicitly; if it were off, writes would fail, which is the safe side. The name alone in a trigger does not hinder reading, `integrity_check` or `serialize`. Recovery and backup checks only read, so they work without the function.

**Rejected.** Checking the version in each transaction: T1 and T2 do not do it and cannot be changed. Waiting for old windows to close: depends on people. A new file name: old windows would go on writing to the old file.

**Limits.** A program that registers its own `atm_writer` or drops the triggers can still write. The mark and the function protect against old versions and mistakes, not against forgery. Dropped triggers are noticed by the check of the structure.

## 3. C2R1-04: migration boundary and identity

- New table `baseline` with one row: the highest project, task and event number at the time of the migration, 0 for a new database. It cannot be changed afterwards.
- Records up to the boundary are old and have no operation. After it, writers take turns and nothing is deleted, so the n-th applied operation of a kind must have exactly the number `boundary + n`, and the last number must match the count. This finds duplicate, exchanged, missing and dangling references without guessing.
- Unique indexes forbid a second applied creation of the same project or task.
- The subject must equal the short form of the project name or task title. The short form uses a fixed list of unsafe characters, because Python's own list changes between versions.
- Token, subject length and characters are checked on reading.

**Databases of the T1 build of this cycle.** Version 2 databases made by the unreleased build `38c6ed6` have no boundary, and it cannot be proved afterwards. They are refused with an explanation and are not changed. Their version 1 backup can be migrated. This is a deviation to be reported, not a guess in the data.

## 4. C2R1-07: three outcomes of a migration

After COMMIT, whatever it reported, and after any error since the backup:

1. The backup is read again and must equal the original image.
2. If the path still leads to the same file, nothing lies next to it and its bytes equal the image, the result is "unchanged, version 1".
3. If it is the same file, opens as a complete version 2 and holds the old records, the result is "migrated".
4. Everything else is "unknown", including a failed ROLLBACK. The message gives the path of the backup and says not to restore, replace or repeat anything before the original has been opened and checked.

## 5. C2R1-05: the Windows gate

The four link cases need a right that the account does not have (error 1314). It will not be requested or worked around. They will be run as they are and reported as NOT RUN if the error appears again. Then R3-03b and C-4 stay unresolved.

## 6. Assumptions and stop conditions

- The folder rule of T3 (option A) is unchanged.
- Nothing is promised about power loss.
- If a T1, T2 or T3 process can still write after the migration in any tested state, C2R1-06 is reported as unresolved.
