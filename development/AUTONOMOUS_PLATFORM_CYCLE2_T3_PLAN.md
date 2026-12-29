# ATM autonomous platform, cycle 2, T3: plan for the R2 findings

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md` (on `main`). **Plan only. Nothing described here is implemented or authorized.** Date: 2026-12-29.

**In short.** All blocking code findings can be fixed without a change of the database file format, without a new migration and without a dependency.
Two things cannot be closed by code: the Windows link gate (section 8) and the treatment of version 2 databases without a baseline (section 3).
The owner's decisions are listed in 11.3. None of them blocks sections 4 to 7.

"Checked" below means: tried on 2026-12-29 in a throw-away copy of `58453cd` with synthetic databases, on Linux ext4, Python 3.11.18 (SQLite 3.45.1) and 3.13.18 (SQLite 3.55.0). These were small experiments, not test runs. Everything else comes from reading the code.

## 1. Target

| Item | Verified |
|---|---|
| Branch and HEAD | `development/autonomous-atm-cycle2-t1` at `58453cdd7be7aff4bcd586664c6ec744567182f8`, local and remote equal, clean tree |
| Code | `f90fd66b5249cf0a971c0db67a3399adb0758560`, the parent of HEAD. HEAD adds only the T2 report |
| R2 report | `ae72524dbf992154be762931b8f048964345211b`, whose only parent is HEAD; it adds only the report |

The branch has not moved. The line numbers in the R2 report fit this code.

## 2. Findings and changes

| Finding | Confirmed by | Change | Section |
|---|---|---|---|
| R2-01 Medium, blocking | Checked: after an event error and a failed ROLLBACK the state is `intent`, `sent=False`, while the open transaction holds one task. A new outcome has `sent=True` before anything is written | Local phase of each operation instead of `sent` | 4.1 |
| R2-02 Medium, blocking | Code: `acknowledge` takes bare tokens | Acknowledgement needs the lines shown and the text read back from the screen | 4.2 |
| R2-03 Medium, blocking | Code: `reload` unlocks, then `confirm` compares | Compare first, unlock last; an identifier in every line | 4.3 |
| R2-05 Medium, blocking | Code: arguments of the triggers | Full rows compared by triggers of the connection; no change of the file | 4.4 |
| R2-06 Medium, blocking | Checked: a close error escapes without the path of the backup, although the database is a valid version 2 | One result object for everything after the backup exists | 4.5 |
| R2-07 Low | Checked: the message contains the stored text and no task number | Undecodable text stays bytes, and the existing checks name the record | 4.6 |
| R2-09 Low | README lines 19 to 25 and 62 to 64 | Wording | 4.7 |
| R2-08 Medium, owner | Code: `check_database` | Wording only; the rest is a decision | 3 |
| C2R1-05, Windows links | R2 and T2: error 1314 | Tests only; the gate stays open | 8 |

**Found while planning, same causes, included above:**

1. If the COMMIT of a simulation start is unknown, the outcome recorded with it is still shown locally as a confirmed open intent (checked). Belongs to R2-01.
2. A result can be in the list of acknowledged tokens without a line of its own: the start that is told together with its outcome, and an outcome whose start failed. Belongs to R2-02 and R2-03.
3. If comparing the text locks the window (R2-03), a character that a text field changes or drops would lock it for good. Error texts are not filtered today. So the report must be made safe before it is shown.
4. After a successful migration the program opens the database once more. An error there is reported without the path of the backup. Belongs to R2-06.

## 3. R2-08: version 2 databases without a baseline (owner decision)

**Situation.** The unreleased build `38c6ed6` made version 2 databases without the migration boundary. T2 refuses them and does not change them. They may hold real work. Two cases differ:

- *Migrated by that build:* a `…-v1-backup-…` file may exist. It holds the state before the migration and nothing later.
- *Created new by that build:* there is **no** such backup. The present message sends the user to a file that never existed.

It is not known whether such a database exists. None was looked for or opened.

| Option | Data loss | Integrity | Effort |
|---|---|---|---|
| **A. Keep the original as an untouched artifact.** ATM goes on refusing it | None. Its contents cannot be reached in ATM | No risk | Wording only |
| **B. A separate read-only export**, commissioned later. It works on a private copy and writes a new text or JSON file marked "not verified against a boundary" | None. The user can read projects, tasks and history and enter them again | The original is not touched. The projects, tasks and histories can be checked as in version 1. What cannot be proved is which records are older than the operations | Small separate task, own review |
| **C. A converter** that makes a new database and treats all present records as history | The list of operations would be lost or its meaning changed | It would declare something as proved that is not. A wrong operation reference would be hidden for ever | Medium, high risk |
| **D. Use the older backup and go on from there** | **Everything after the migration**, unless copied by hand | The backup itself is sound if checked | None |

**Recommendation: A now. B only if the owner confirms that such a database exists and matters.** C is not recommended. D is acceptable only as a deliberate choice, with the original kept.

**Decision needed (D-1):** does a database made by the build of 2026-12-29 before T2 exist, and is its content needed? If no: A is final. If yes: may option B be commissioned as a separate task? Until then nothing is built.

**Wording to use at once** (part of the implementation, no recovery):

> База создана пробной сборкой ATM, которая не выпускалась. В ней нет сведений, без которых ATM не может проверить список операций, поэтому он её не открывает. ATM ничего не изменил, все данные остались в этом файле.
>
> Сохраните этот файл и все файлы рядом с ним. Не удаляйте, не переименовывайте и не заменяйте их. Рядом может лежать копия с «-v1-backup-» в имени. Это состояние ДО обновления: проектов, задач и событий, созданных позже, в ней НЕТ. Если база сразу была создана этой сборкой, такой копии нет.
>
> Чтобы начать заново, укажите ATM другой путь.

The code cannot tell this case from a damaged version 2 whose baseline was removed. So the first sentence becomes "…создана пробной сборкой ATM или повреждена". The README gets the same text.

## 4. Design

### 4.1 R2-01: what a window knows about an operation

**Today.** `Operation.state` mixes the state in the database with "unknown", and `sent` says only whether COMMIT of the change was reached. A statement that ran but was not undone is invisible.

**Change.** `state` stays (intent, applied, abandoned, or `None` for unknown). `sent` is replaced by `phase`, known only to the window that made the operation:

| Phase | Set | Meaning |
|---|---|---|
| `REQUESTED` | just before COMMIT of the intent | Nobody knows whether the intent is recorded. The change was not started |
| `RECORDED` | COMMIT of the intent has returned | Intent recorded, no statement of the change issued |
| `STARTED` | just before the first statement of the change | The change may be in the open transaction. Not committed, not proved undone |
| `COMMITTING` | just before COMMIT of the change | It may be saved |
| `UNDONE` | the transaction is over and COMMIT was never sent, or ROLLBACK has worked | The change is not there. The intent is still open |

Operations read from the database have no phase.

**Rules**

- `_transaction` sets the phases. After an error it asks `in_transaction`: `UNDONE` only if ROLLBACK returned and the transaction is over, or if SQLite ended it by itself before COMMIT was sent. A failed ROLLBACK leaves `STARTED` or `COMMITTING`.
- A transaction can carry several operations. The outcome that is recorded with the start of a simulation gets `REQUESTED` with it, and `RECORDED` only when COMMIT has returned. If the start is undone, the outcome never existed.
- Only the fence or a checked read gives a final state. Its local copy changes only after its own COMMIT, as today.

| State and phase | Message | May it be repeated? |
|---|---|---|
| applied | «СОХРАНЕНО» | no |
| abandoned | «не сохранено» | yes |
| unknown, `REQUESTED` | «НЕИЗВЕСТНО, записано ли намерение»; the change was not started | no, «Обновить» |
| unknown, `COMMITTING` | «НЕИЗВЕСТНО, сохранено ли» | no, «Обновить» |
| **`STARTED`, not undone** (new) | «НЕ ПОДТВЕРЖДЕНО: изменение начато, но его отмену проверить не удалось.» Close ATM and start it again; the database will give the answer | no. This window cannot write any more |
| intent, `UNDONE` or `RECORDED` | «Изменение не сохранено, но операция ещё открыта» | no, «Обновить» |

"Not saved" may appear only for `abandoned`, `UNDONE`, `RECORDED` and `REQUESTED`, that is, only where it is proved.

**Path of every exception**

| Error at | Result |
|---|---|
| Checking the request, before the intent is written | Nothing recorded; ordinary error; the input stays |
| COMMIT of the intent | `REQUESTED`, unknown. Fence. If that fails: locked |
| BEGIN or the check before the change | `RECORDED`. Fence |
| Before, during or after any statement; ROLLBACK works | `UNDONE`. Fence, then abandoned |
| The same; ROLLBACK fails | `STARTED`. The fence refuses. Locked until ATM is restarted |
| COMMIT of the change | `COMMITTING`, unknown. Fence |
| The fence itself, also repeatedly | Phase and state stay as they are |
| Ctrl+C anywhere | As an error at the same place |
| Process ends | The phase is lost. The database decides: intent or applied |

Identity and input: the token stays in `Store.recent`. The text fields are cleared only if the operation is applied. Both are so today and get tests for the new phase.

### 4.2 R2-02: acknowledging only what was shown

**Change.** `Store.acknowledge(tokens)` becomes `Store.acknowledge(shown, displayed)`. `shown` is a list of (token, line). `displayed` is the text read back from the text field. The store refuses the whole list, and changes nothing, unless

1. it has itself given out each token as final, in `snapshot` or `settle`, since it was opened;
2. each line contains the identifier of its operation, and is one complete line of `displayed`;
3. the checks of T2 hold: not unresolved in this window, not an outcome still owed, final in the database and in the same state.

Then the flags are set in one transaction. The local copy goes only after COMMIT. Repeating it is harmless. If that COMMIT is unknown, the results stay and are shown again; showing a result twice is safe, losing one is not.

A result without a line of its own is not in the list. An outcome whose start never happened has no record in the database and is only dropped locally.

**Limit.** Code that passes an invented `displayed` text can still acknowledge. The store cannot look at the screen. The rule makes the evidence an explicit argument, so that a call with only a token is impossible. It proves presentation, not that a person has read it.

### 4.3 R2-03: complete report before unlocking

**Order in `App.reload`:** lock → settle → checked snapshot → compose → draw lists and card → show the report → **read the field back and compare it** → enable the buttons → check that Tk reported no error → unlock → acknowledge if the window is visible.

- A mismatch is an error like any other in this function: buttons disabled, locked, nothing acknowledged. «Обновить» tries again from the start. A direct call of a write is refused, as today.
- `say` compares each time. In `announce` a field that does not hold the text counts as a failed channel, so the title, a dialog and the notice follow.
- `compose` returns the lines with their tokens. **Every** line about an operation contains «операция xxxxxxxx», also «СОХРАНЕНО». The line for a started simulation names both operations. If two identifiers in one report begin alike, both are shown in full.
- Before it is shown, the report goes through one function that replaces control and other unsafe characters except line breaks. So the comparison cannot fail for ever because of an error text.
- Unresolved ones first, no limit on the number, scrolling: as today. New: the field can be reached with Tab and scrolled with the keyboard.
- A window that is hidden acknowledges nothing until it is shown, as today.

**An acknowledgement that fails** does not lock: the report is complete on the screen. The results stay in the database and come back at the next refresh. A connection that is stuck in a transaction refuses everything, as today.

**What the user can lose:** nothing from the database. A result leaves the list of pending ones only by the call in 4.2.

### 4.4 R2-05: every column of every written row

**Today** the triggers in the file compare the token, the kind, the target and some columns. They separate ATM from older versions. A mistake in the note, assignee, result, error, time or number would pass.

**Change.** The triggers in the file stay as they are, byte for byte. In addition each `Store` creates `TEMP` triggers on its own connection:

- `AFTER INSERT` and `AFTER UPDATE` on `projects`, `tasks`, `events` and `operations` pass **all** columns, for an update the old and the new ones, to the function `atm_row`.
- `atm_row` compares them with the one complete row (or pair of rows) that the store has announced. A difference aborts the statement, and the transaction is rolled back.
- The announcement is a value `Change(table, before, after)` with every column. `before` is the record read under the write lock. The statement is built from the same value, so there is one place per operation where the columns are written down.
- Before COMMIT the store checks that every announced change has happened, that none is left, and that `total_changes` has grown by exactly their number.
- The set of `TEMP` triggers is compared before each write transaction. If one is missing, writing is refused.

**Why this way.** Checked: `TEMP` triggers see the generated number (a `BEFORE INSERT` trigger in the file sees `-1`); they work on tables of the main database; the file stays byte for byte the same; nothing is added to its schema and no file appears next to it; they stay active after another connection has written; and the unchanged T2 build opens the database afterwards. A refusal by one column left the tables unchanged. The rows per transaction are 1 for an intent, 2 for a project, 3 for a task, an assignment or an outcome, and 4 for a start.

| Alternative | Why not |
|---|---|
| More arguments in the triggers of the file | The structure is compared exactly, so every database made by T2 would be refused, or need a third version and another migration. The case of R2-08 again |
| Only reading the rows back before COMMIT | Works, but the refusal is then only in Python. Kept as the fallback if `TEMP` triggers fail on Windows |

**Contract.** *Request* = given by the caller. *Database* = read under the write lock. *Generated* = made by the store before the statement and announced. All of it is compared by `atm_row`. Whatever is not named must be equal before and after.

| Operation | Rows | Complete contract |
|---|---|---|
| Intent (every kind) | +1 operation | id: highest + 1. token, kind: generated. subject: short form of the requested name or stored title. state `intent`. project, task: request or database. event empty, acknowledged 0 |
| New project | +1 project | id: highest + 1. name: request. created_at: generated |
| | 1 operation | state `intent` → `applied`, project: the new id |
| New task | +1 task | id: highest + 1. project, title, description: request. status `created`. assignee, result, error empty. created_at = updated_at: generated |
| | +1 event | id: highest + 1. task: the new id. at = created_at. from empty, to `created`. note: fixed text |
| | 1 operation | → `applied`, task and event: the new ids |
| Assignment | 1 task | status `created` → `assigned`, assignee: request, updated_at: generated |
| | +1 event, 1 operation | at = updated_at, from and to as in the task, note: request. → `applied`, event: the new id |
| Start | 1 task | status `assigned` → `running`, updated_at. **assignee unchanged**, result and error empty |
| | +1 event, 1 operation | as above |
| | +1 operation | intent of the outcome: id highest + 1, own token, same subject, project and task |
| Outcome | 1 task | status `running` → `completed` with result only, `failed` with error only, or `interrupted` with neither. updated_at. assignee unchanged |
| | +1 event, 1 operation | as above, with the token of the outcome |
| Manual interruption | 1 task, +1 event, 1 operation | as `interrupted`, with its own token |
| Fence | 1 operation | `intent` → `abandoned`, nothing else |
| Acknowledgement | n operations | acknowledged 0 → 1, nothing else. A flag that is already 1 is not written again |
| Baseline, old records, deletions | none | Refused by the triggers in the file, as today |

The status rules move from the caller to this table: a start may not change the assignee, and only an assignment may set it. Today `change` accepts any combination of the three optional fields and relies on the table's CHECK rules.

**Limits.** This protects against old versions of ATM and mistakes in ATM. A process that changes the schema or registers its own functions is outside it. If the announcement itself is wrong, the row will be wrong too: that is why the table above is tested field by field against independent values. A window of the T2 build that is still open can write under its narrower rules; that build was not released.

### 4.5 R2-06: one result for a migration

**Boundary.** Before a backup exists, an error is an ordinary refusal and the database is unchanged. From the moment a backup file has its name, also if it then fails its check, `migrate_database` does not raise. It returns one `Migration`:

| Field | Content |
|---|---|
| `outcome` | `SUCCESS`, `FAILED`, `UNKNOWN` |
| `backup` | Its full path. Always there |
| `copy` | Its condition **now**: `equal` to the original image, `different`, `missing` or `unreadable`. Whether it was verified before the change is said separately; without that the change never begins |
| `problems` | Short safe texts of every error, in order: change, COMMIT, ROLLBACK, close, checks |
| `counts` | Only for `SUCCESS` |

1. Backup published and verified. If the check fails, the change is skipped and the original is looked at (step 4).
2. Change and COMMIT; an error becomes a problem.
3. ROLLBACK if needed; an error becomes a problem.
4. **Close the connection; an error becomes a problem.** Nothing after this relies on that connection.
5. Look at the original, by a fresh opening. Look at the backup. Each error becomes a problem or a condition.
6. Decide. Closing the last file also happens inside the boundary.

| Outcome | Condition |
|---|---|
| `SUCCESS` | COMMIT was sent; the same file opens as a complete version 2 with every old record; the backup is `equal` |
| `FAILED` | The same file equals the original image byte for byte and has no neighbours. The condition of the backup is reported, but is not needed for this answer |
| `UNKNOWN` | Everything else, also a proved version 2 whose backup is not `equal`. The text says what is proved and what is not |

If closing failed but the fresh opening proves version 2, the answer is `SUCCESS` with the problem named, and the program ends instead of opening the window. The next start opens it. Ctrl+C after the backup counts as a problem too.

**In the window**

- One text per outcome, always with the path. «Проверена до обновления. Сейчас: совпадает / отличается / не найдена / не читается». The word "verified" never stands alone.
- `UNKNOWN`: do not restore, retry, delete, rename or replace. Close ATM, keep the original, the backup and all neighbours.
- If the message or the next opening fails after `SUCCESS`, the error text still contains the path.
- After a killed process nobody can print a path. So when ATM offers to migrate a version 1 database, it names the `…-v1-backup-…` files that already lie next to it. It neither opens nor judges them.

**Before any advice to restore,** both must be established: (1) the *original*: same file, header, neighbours, version, structure and all records; (2) the *backup*: readable, version 1, structure and all records, and equal to the old records of the original. After a restart the original image is gone, so byte equality cannot be shown any more. ATM has no function for this comparison and will not give this advice. The texts say so.

### 4.6 R2-07: text that is not UTF-8

`connect` gets a `text_factory` that returns the raw bytes if they are not UTF-8. The checks that already refuse bytes in a text field then answer with record and field: checked, «задача #1: в поле title не текст», without the content. The wording becomes "не текст UTF-8".

- Every reader of text must pass such a check. The names in `sqlite_master` and the answer of `integrity_check` are compared or cleaned, not shown raw.
- Errors that come from SQLite itself are shown by type and a cleaned, short text. If one says "Could not decode", its text is replaced.
- The same applies to `log`: the traceback must not contain the payload, also not through a chained error.

### 4.7 R2-09: README

- Old windows: "Such a window cannot change the database. It shows an error, whose text depends on its version." No fixed text is promised.
- Linux: ATM reads the type of the file system from the list of mounts and checks owner and rights of the folder. `ext4` does not prove that a disk is local or fixed: an external or network block device can be ext4 as well. On such a disk ATM does **not** refuse. The sentence that it refuses network and removable disks is limited to what Windows reports.
- The accepted folder race of T3 (option A) stays described as it is.

## 5. Files

| File | Change | Finding |
|---|---|---|
| `app/atm_app/model.py` | `Phase`; `Operation.phase` instead of `sent`; `Change` | 01, 05 |
| `app/atm_app/store.py`, `Store` | `_transaction`, `_intend`, `_apply`, `settle` | 01 |
| | `acknowledge`, `snapshot` (tokens given out) | 02 |
| | `__init__` (`TEMP` triggers), `_write`, `_add_intent`, `_end`, `_add_event`, `create_project`, `create_task`, `change` | 05 |
| `store.py`, functions | `migrate_database`, `change_version`, `check_backup`, `check_migrated`; `Migration` replaces `Migrated` and `UnknownMigration` | 06 |
| | `connect`, `check_text`, `check_database` | 07, 08 (text) |
| `app/atm_app/gui.py` | `Report`, `tell`, `compose`, `notice_text`, `say`, `announce`, `reload`, `confirm` | 01, 02, 03 |
| | `open_store`, `main`, the texts of the migration, `describe`, `log` | 06, 07 |
| `app/atm_app/service.py` | Only if the assignment gets its own method; behaviour unchanged | 05 |
| `app/tests/` | See 7 | all |
| `app/README.md` | See 3 and 4.7, plus the new message and the backup condition | 01, 06, 08, 09 |

**Unchanged:** the tables, indexes and triggers in the file, `user_version` 2, `baseline`, recovery, creation of files, the simulator, `app/tests/legacy/`.

## 6. Order

| Step | Content | Needs |
|---|---|---|
| 0 | Failing tests for the reproductions of R2 | |
| 1 | R2-07: `text_factory`, safe error texts | |
| 2 | R2-01: phases and messages | |
| 3 | R2-05: `Change`, `TEMP` triggers, contract | 2, because the first write sets `STARTED` |
| 4 | R2-02 and R2-03 together: lines, comparison, acknowledgement | 1 and 2 |
| 5 | R2-06: `Migration`, texts | 1 |
| 6 | R2-08 text, R2-09, README | 5 |
| 7 | Windows link tests as separate methods | |
| 8 | Deliberate defects, full runs on Linux and Windows, report | all |

First check in step 3: `TEMP` triggers on Windows with 3.14 and 3.15. If they do not behave as in 4.4, use the fallback there and say so in the report.

## 7. Tests

### 7.1 Acceptance per finding

| Finding | Test | Passes if |
|---|---|---|
| 01 | An error **before and after each statement** of each operation, with ROLLBACK working and failing | Phase and message as in 4.1; "not saved" never while the transaction is open; restart gives the durable answer; no record twice |
| 01 | First COMMIT saved or lost; fence fails repeatedly; repeated submission; a second window; restart | As in T2, with the new phases |
| 01 | COMMIT of a start saved or lost with a failing fence | The outcome is unknown or never existed, not a confirmed intent |
| 01 | Child process ends before and after each statement and COMMIT | Old state or complete new state |
| 02 | **Final token that was never shown**, called directly on the store | Refused; still pending after a restart |
| 02 | Line missing, cut, without identifier, of another operation; token of another store; one bad entry among good ones | All refused; rows and local state unchanged |
| 02 | COMMIT of the acknowledgement saved or lost; second window acknowledges first; repeated | Nothing lost; at worst shown again |
| 03 | Real window, text cut to 40 characters, five results, no intent (R2) | **Locked**, buttons disabled, direct write refused, 0 flags. After «Обновить» without the fault: all shown, exactly these acknowledged, unlocked. Replaces today's test, which expects an unlocked window |
| 03 | 1, 5 and 200 results; mixed with an intent; several on one task; long Unicode subjects; error texts with control characters | Every identifier is in the field; the end can be reached by mouse wheel and keyboard; no permanent lock |
| 03 | Failure in each drawing step, first and second refresh of the start, hidden window, all channels fail | Nothing acknowledged; locked where the display is incomplete |
| 05 | Ordinary flow, each row compared with values written down in the test | All 28 columns of the four tables as in the contract |
| 05 | **For each operation and each column:** change only this value in the statement, not in the announcement | Refused; the four tables are equal before and after |
| 05 | One row too many, one missing, another target, a missing `TEMP` trigger | Refused before COMMIT |
| 05 | A database from T2 opens; the file is byte-equal after opening; `LegacyTest` | Unchanged; T1, T2, T3 still refused |
| 06 | See 7.2 | |
| 07 | Bytes that are not UTF-8 in **every** text column, with a harmless marker; also in version 1 before a migration and in a file being recovered | Record and field named; marker neither in the window nor on stderr |
| 08 | Database without a baseline, created new and migrated by `38c6ed6` | Refused, bytes unchanged; text says that later data are not in the backup and that there may be none |
| 09 | README by review | No promise of one error text or of recognizing local disks |

### 7.2 Migration: injected errors

Each case checks outcome, path, condition of the backup, the window text, and what the next start finds.

| Error | Expected |
|---|---|
| None | `SUCCESS`, equal |
| The new backup fails its first check | `FAILED`; the change was never begun; the backup is named as not verified |
| Before COMMIT; ROLLBACK works | `FAILED` |
| Before COMMIT; ROLLBACK fails, closing works | `FAILED` if the bytes prove it, otherwise `UNKNOWN` |
| COMMIT lost | `FAILED` |
| COMMIT saved, then an error | `SUCCESS` |
| **Close fails after COMMIT** (R2) | `SUCCESS` if a fresh opening proves it, with the problem and the path; otherwise `UNKNOWN` |
| Close fails after a lost COMMIT | `FAILED` or `UNKNOWN`, never an escaping error |
| Closing the checking connection or the file fails | Outcome is kept |
| Backup missing, changed or unreadable after COMMIT | `UNKNOWN`; the condition is named; not called verified now |
| Backup missing or changed, original proved unchanged | `FAILED` with that condition |
| **Close fails and the backup is missing or changed** | `UNKNOWN`, both named |
| Neighbours appear; file replaced; old record changed | `UNKNOWN` |
| Ctrl+C at each step after the backup | An outcome, with the path |
| Child ends before and after COMMIT; restart | Offer to migrate, with the names of existing backups; or opens as version 2 |
| The message window fails; opening after `SUCCESS` fails | The path is in the error text |

### 7.3 Runs

Full set on Linux 3.11, 3.12, 3.13 and on Windows 3.14 and 3.15 with real windows. One deliberate defect per guarantee of section 4, each of which must be caught. Results of the author are not an independent review. Not planned: power loss, a full disk, assistive technology, a look at the window by a person.

## 8. Windows link gate (C2R1-05, C-4): stays OPEN

The one test with four subcases becomes four methods, so that each has its own line. Each makes the link, records the bytes of all targets, asks for the notice under the taken name, and checks that the call was refused or used another new name, that no byte changed, that a missing target was not created, and that the database opens and is valid.

| Case | Today |
|---|---|
| Link to an ordinary file | **NOT RUN**, error 1314 |
| Link to a valid ATM database | **NOT RUN**, error 1314 |
| Link to a folder | **NOT RUN**, error 1314 |
| Link to a missing target | **NOT RUN**, error 1314 |

```text
python -B -X utf8 -m unittest -v tests.test_operations.WindowsLinkTest
```

- **Closed only if** all four say `ok` on NTFS under an account that already has the right. A skip counts as NOT RUN, although the run as a whole says OK.
- Creating the link is the only step that needs the right. If it fails, the exact error is printed and nothing is worked around.
- Not used: elevation, Developer Mode, changed rights, mocks as proof, results from Linux.
- The owner's computer has refused every attempt so far. Repeating it there will not help. **Decision D-2:** which already authorized Windows environment may be used, or does the hold stay?
- All other notice tests stay: hard links, junctions, taken names, five processes, ordinary, empty, read-only and database files, errors of writing, flushing, syncing and closing. Whether a name survives a power failure on Windows is not claimed. The record in the database is what counts.

## 9. Safety of existing data

- The format of the file does not change, so nothing has to be migrated again. Databases of T2 stay usable. This is tested first.
- Version 1 still needs consent (default No), a verified backup before the first change, and never replaces a file.
- Without a baseline: refused, not changed. No repair, downgrade, conversion or automatic restoring.
- Recovery after a crash is not changed.
- Tests use synthetic databases in temporary folders only. No database of the user is opened.

## 10. Compatibility and scope

- Python 3.11 stays the minimum. `TEMP` triggers and `text_factory` were tried on 3.11 and 3.13. No new module, no dependency.
- Simulation only. No subprocess, network, provider, credentials, scheduler, retry, Git or deployment in the application.
- Cost: a few function calls per write, plus the comparison of the text. The check of the whole database remains by far the largest part. It will be measured once.

## 11. Risks, limits, decisions

### 11.1 Risks

| Risk | Answer |
|---|---|
| `TEMP` triggers behave differently on Windows | First check of step 3; fallback in 4.4 |
| The stricter comparison locks a window that could be used | Safe text before showing; tests with odd characters and 200 results; «Обновить» repeats it |
| Many older tests use `sent`, bare tokens and `UnknownMigration` | Each changed test is listed with its reason; none may become weaker |
| The text of a failed ROLLBACK asks for a restart | Intended: that connection cannot be trusted |

### 11.2 Limits that remain

A person may not read what is shown. A hostile program with access to the file is not stopped. The accepted folder race (option A) remains. Power loss is not covered. After a killed process, backups are found only by their names.

### 11.3 Decisions of the owner

| No. | Question | Recommendation | Blocks |
|---|---|---|---|
| D-1 | Is there a database without a baseline, and is its content needed? | Keep the original (A); export (B) only as a separate task if needed | Only a recovery, not this plan |
| D-2 | Where may the four Windows link cases be run? | An environment that already has the right; otherwise the hold stays | R3-03b, C-4 and release |
| D-3 | May this plan be implemented? T3 was the last Claude task of cycle 2, so this needs a direct instruction | Yes, sections 3 (wording only) to 8 | Everything |

## 12. Not included

Recovery, export or conversion of any database. A third version of the format. Protection against hostile programs. The race of option A. Power-loss guarantees. R2-04 (more exact place in two messages, Low, not in this assignment). Redesign of the window. Changes of governance documents, status or earlier reports. Any pull request, merge, release or deployment.

## 13. Size and blockers

| Part | Size | Risk |
|---|---|---|
| R2-01 | Medium | Medium: touches every write |
| R2-02 and R2-03 | Medium | Medium: many window tests |
| R2-05 | Medium | Medium: new mechanism, small amount of code |
| R2-06 | Medium | Low |
| R2-07, R2-08 text, R2-09 | Small | Low |
| Tests | The largest part | |

The work fits one implementation task. Blockers: no Tkinter in the cloud, so window tests need the owner's Windows computer; no account there may create symbolic links, so the gate of section 8 cannot be closed in either environment.
