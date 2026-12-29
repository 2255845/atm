# ATM autonomous platform, cycle 2, T3: clarification of the plan

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md` (on `main`). Date: 2026-12-29.
Base: plan `development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md` at `ac2c63c9e4db49741ab126a12e28258c7f1c2b84`, code `f90fd66b5249cf0a971c0db67a3399adb0758560`, R2 review `ae72524dbf992154be762931b8f048964345211b`.
**Planning only. Nothing is implemented, and nothing here says that ATM is ready for release.**

**In short**

- **R2-02:** `acknowledge(shown, displayed)` from the plan is not sufficient, because the caller supplies its own evidence. The store gets no public acknowledgement. Only the object that writes the report to the screen and reads it back can acknowledge, with a receipt that it made itself.
- **R2-05:** the plan has a gap. Without a change of the file, a cycle 2 T2 window that is still open **can write** next to a newer version. This was tried and confirmed. Proposal: format version 3, which every older build refuses. **This needs a decision of the owner (D-4).**

**What this document replaces in the plan**

| Plan | Text | Now |
|---|---|---|
| In short; 9, first point | "without a change of the database file format, without a new migration" | No longer true for the recommended way. See B |
| 4.2 | "`Store.acknowledge(shown, displayed)`" and its rules 1 and 2 | Section A. Rule 3 stays |
| 4.4 | `TEMP` triggers "on its own connection"; "The triggers in the file stay as they are" | The same comparison of complete rows, but by triggers in the file. The contract table stays |
| 4.4, limits | "that build was not released" | Withdrawn as an argument |
| 6, step 3 and 11.1 | First check of `TEMP` triggers on Windows | Not needed for the recommended way |
| 12 | "A third version of the format" is not included | Included if D-4 is approved |

Everything else in the plan stays.

Words used here: C1-T1, C1-T2, C1-T3 are the builds of cycle 1 (`8a35c37`, `2d67915`, `dd4ad9c`). C2-T1 is `38c6ed6`, C2-T2 is `f90fd66`. "New" is a build made from this plan.

## A. R2-02: who may acknowledge

### A.1 Three different things

| | What it is | Can ATM know it? |
|---|---|---|
| 1. Report | What *should* be shown: lines and the operations they are about | Yes |
| 2. Receipt | The program has written exactly this text into the field on the screen and read the same text back | Yes, as a statement about its own drawing path |
| 3. Reading | A person has read or understood it | **No.** ATM must never claim it. The window may be covered |

### A.2 Why the method of the plan is not sufficient

Today (`store.py`, `acknowledge`) a bare token is enough. The plan adds the lines and the text read back. That stops an accidental call with only a token. But both arguments come from the caller:

```text
store.acknowledge([(token, line)], displayed=line)
```

This would succeed although nothing was shown. The method checks that the caller agrees with itself, not that anything was drawn. So it is type 1 presented as type 2.

### A.3 Threat model

**Protected against:** a mistake in ATM's own code, now or later: acknowledging too early, the wrong report, or from a place that shows nothing.

**Not protected against:** code in the same process that wants to get around it. Python has no private memory. Such code can call internal methods, replace objects or write to the database file. No object, flag, text or token is trustworthy in that sense, and none is called so here. So there are no signatures or secrets: they would add effort and no protection.

### A.4 Design

A small class `Presenter` in a new module `app/atm_app/presenter.py`. It knows the store and one `surface`: the feedback field of the window, with `show(text)`, `read()` and `visible()`.

| Part | Rule |
|---|---|
| `Store` | **Has no public method to acknowledge.** `Store.presenter(surface)` gives out the presenter once. A second call is an error. `App.__init__` takes it first |
| `Presenter.show(report)` | 1. Makes the previous receipt invalid. 2. Writes the text. 3. Reads it back. 4. If it differs, or anything fails: error, **no receipt**. 5. Otherwise makes a new `Receipt` and remembers it as the only valid one |
| `Receipt` | Holds the report: its lines, tokens and the state shown for each. There is no separate list of tokens, so a receipt cannot be combined with another report |
| `Presenter.acknowledge(receipt)` | Refuses unless it is *the same object* that this presenter issued last, the surface is visible, and the field **still** holds the same text. Then it calls the store |
| `Store._mark_seen(operations)` | Internal. In one write transaction: whole database checked; each token exists, is final, and has the state that was shown; it is not unresolved in this window and no outcome is owed. One bad entry refuses all. Local copies go only after COMMIT |

`App.reload` keeps the order of plan 4.3. `show` is its step "show and compare". A failure there keeps the window locked. `acknowledge` is the last step, after unlocking, and is repeated when the window becomes visible.

**What a wrong call meets**

| Call | Result |
|---|---|
| On the store, without a receipt | No such public method |
| `presenter.acknowledge(Receipt(...))`, made by the caller | Refused: not the issued object, even if all its content is right |
| An older receipt | Refused: a newer report was shown |
| The issued receipt after the field has changed, for example by «Повтор отклонён…» | Refused until the report is shown again |
| The issued receipt twice | Harmless: the flag is already set and nothing is written |

**Limits.** `_mark_seen` starts with an underscore, which is a convention only. A test reads the source and fails if anything but `presenter.py` uses it. Someone who takes the presenter first and gives it a false surface can acknowledge; in ATM only `App` does this, and the same test checks it.

**Considered:** a flag "was shown" (any caller can set it); a random token per report (the caller has it as well, so it proves nothing); acknowledging inside `App` with no rule in the store (then only a convention protects the store).

### A.5 Tests

In `test_findings.py` with a surface made for the test, and in `test_gui.py` with real windows.

| No. | Test | Expected |
|---|---|---|
| A1 | A final project in a store without a window; look for any public way to acknowledge it. Also: `presenter()` twice | None exists. The result is still pending, also after a restart. The second call is an error |
| A2 | `Receipt` built by hand: with right content; with a changed token; with a line of another operation; a copy of the issued one | All refused. All rows and the local state unchanged |
| A3 | Show report 1, then report 2; use the receipt of 1. Use a receipt with the presenter of another store | Refused. The results of both reports stay pending. The receipt of 2 then works for exactly its own |
| A4 | Real window, five results and an open intent, complete refresh | Exactly the five are acknowledged, the intent is not |
| A5 | `show` raises; the field keeps 40 characters; the field lacks the last line; reading back fails; any later drawing step fails | No receipt or no use of it. Locked. 0 flags. After «Обновить» without the fault as A4 |
| A6 | The field changes after `show`; the window is hidden | Refused or put off; pending. Works after showing again |
| A7 | The same receipt twice; another window has acknowledged first; COMMIT saved but reported as an error, then again | No error at the end, one flag, no second write, no other column changed |
| A8 | Between showing and acknowledging, a second connection changes the database: the shown state is no longer the stored one; the database is damaged elsewhere; the file is replaced | Refused inside the transaction; nothing written |
| A9 | One bad entry among four good ones | All five stay pending |
| A10 | Source check: `_mark_seen` only in `presenter.py`, `presenter(` only in `App` | Fails on any other use |

The present tests that call `Store.acknowledge` with tokens move to the presenter. None may become weaker; each change is listed in the report.

## B. R2-05: older processes that are still open

### B.1 What decides whether an old process can write

- The triggers are in the file. SQLite compiles them again for **every** connection when the structure has changed, also for one that was open before.
- The functions `atm_writer` and `atm_row` belong to **one connection**. They are *not* renewed or added in an open one. An old process has exactly the functions that its own code registered when it opened the database, until it closes.
- So an old process is stopped by the database only if a trigger needs a function that this process does not have.
- C1-T3, C2-T1 and C2-T2 also check the version themselves before each transaction. C2-T1 and C2-T2 check it again inside. C1-T1 and C1-T2 check only when they open.

C2-T2 registers `atm_writer`. The present triggers therefore cannot keep it out.

### B.2 What happens

"Confirmed" means: tried for this document on 2026-12-29 on Linux ext4 with Python 3.11.18 (SQLite 3.45.1) and 3.13.18 (SQLite 3.55.0), in a throw-away folder with synthetic databases. The old builds ran as separate processes with their original code. "New" was a copy of C2-T2 with the added triggers of version 3 and a function that accepts every row. The migration was a bare script. These were experiments about the boundary, **not tests of an implementation**, and not run on Windows.

| Situation | With the published plan (format stays 2) | With version 3 (B.3) |
|---|---|---|
| C2-T2 opened the database before the newer version came | It stays a valid writer. There is no migration that could stop it | It holds a connection without `atm_row` |
| It tries to write afterwards | **It writes.** Confirmed: project, task, assignment and start | Refused by its own check of the version. Confirmed |
| It is already past that check when the version changes | does not apply | Refused by its second check inside the transaction. With both checks switched off for the experiment: refused by the database, `no such function: atm_row`. Confirmed |
| It tries to write while the new version works | Not tried here. From the code: refused while an intent is open or the write lock is held; **possible in between**, under its narrower rules | Refused with an open intent of the new version and in the middle of its write. Confirmed |
| It stays open and tries again later | **It writes** | Refused each time. Confirmed |
| It is started again | Opens and writes | Refused before SQLite is used: unsupported version. Confirmed |
| Its own intent was open when the version changed | does not apply | The intent stays in the database. The new version can settle it as not carried out and go on. Confirmed |

After every refused attempt the file was byte for byte the same.

**Which builds were tried**

| Build | Open before the migration 1 → 2 | Open across 1 → 2 → 3 | Remark |
|---|---|---|---|
| C1-T1, C1-T2, C1-T3 | Tested in T2 (`LegacyTest`, Linux and Windows) and again by R2 on Windows | Refused, idle and with an open intent. Experiment, Linux | |
| C2-T2 | does not apply | Refused in all situations above. Experiment, Linux | |
| C2-T1 | does not apply | **Not possible:** it refuses a database of C2-T2 when opening (confirmed), and its own databases are never migrated (R2-08) | It can go on writing to its own databases without a baseline. ATM does not touch those |
| Real windows of any old build | **Not tested.** Only their stores were | **Not tested** | The window uses the same store. That is an assumption |

### B.3 Proposal: format version 3

| Part | Content |
|---|---|
| Triggers | Eight more in the file: `AFTER INSERT` and `AFTER UPDATE` on `projects`, `tasks`, `events` and `operations`. They give all columns to `atm_row`. This is the comparison of plan 4.4, and they replace the `TEMP` triggers there |
| `user_version` | 3 |
| Tables, indexes, older triggers, baseline, all records | Unchanged |
| New connection | Registers `atm_writer` and `atm_row` before it is used |

One mechanism now does both: a mistake in the new version is refused because a value differs, and an older build is refused because it has no `atm_row`. A trigger that runs *after* the change sees the generated number. An error in it undoes the statement, and the store rolls back the transaction.

**Migration 2 → 3**

- Consent with default No, a verified backup, and the three outcomes of plan 4.5. The backup is named `…-v2-backup-…`.
- One transaction adds the eight triggers and sets the version. No record is written. Projects, tasks, events, operations and baseline must be equal before and after.
- Version 1 goes to 3 in one step.
- It takes the write lock, so it waits for a running write or gives up without a change. An intent left open by an old window stays open and must then be settled.
- **Without a baseline (R2-08):** recognized before the question is asked, refused, not changed. No migration is offered.

**The release boundary** is then: *a database of version 3 is written only by a build that knows version 3.* The database enforces this against every build named above, whether it was released or not. No instruction to the user is needed for it. Still useful as advice: close old windows before the change, because an old window shows old data and its actions fail.

**It does not cover:** a program that registers its own `atm_row` or removes the triggers; a process that writes the file without SQLite; the accepted folder race (option A). A future build that changes the contract of a write must again need something that older builds do not have, normally a new version number and function name. That becomes a comment at the version constant and test B6.

**If the owner does not want a third version:** `TEMP` triggers as in the plan, and this restriction, stated openly in the README and in the window: *"ATM cannot stop a window of the previous build that is still open. Close all old windows before you start the new version."* Then the new version is protected against its own mistakes, but not against C2-T2. This is weaker and not recommended.

### B.4 Tests

In `test_legacy.py`. C2-T2 (`f90fd66`) is added to `app/tests/legacy/` as an exact copy of its model and store. Every old build runs in its own process and opens the database **before** the migration, with the real migration code. After each attempt: nothing written, bytes and all rows equal, and the new version still reads the whole database.

| No. | Test | Expected |
|---|---|---|
| B1 | Control: each build writes before the migration | Works, so the later refusals mean something |
| B2 | C1-T1, C1-T2, C1-T3 across 1 → 3; C2-T2 across 2 → 3. By their own methods: project, task, assignment, start, completion, failure, interruption. C2-T2 also: intent, fence, acknowledgement | All refused |
| B3 | The same processes, direct SQL: insert, update, delete and replace on `projects`, `tasks`, `events`, `operations`, `baseline` | All refused |
| B4 | B2 and B3 in each state: just migrated; idle; open intent of the new version for a project and for a task; open outcome; in the middle of a write; after it; after a restart of the new version | All refused |
| B5 | Retry: the same process tries again after every state of B4, and once more after 100 writes of the new version | Refused each time, never partly written |
| B6 | C2-T2 with its two version checks switched off in the test | Refused by the database, `no such function: atm_row`. This proves that the boundary does not depend on the old program's own care |
| B7 | C2-T2 is stopped at five points while the migration runs: before its intent, with an open intent, after its start with an open outcome, inside its write, before its COMMIT | Either its write is complete before the migration, or it is refused. An open intent or outcome survives and can be settled. No record twice |
| B8 | New version between and after all attempts: every operation of the contract in plan 4.4 | Works; every column as in the contract |
| B9 | C2-T2 and C2-T1 started on a version 3 database | Refused, unchanged |
| B10 | Database of C2-T1 without a baseline | No question, refused, unchanged |
| B11 | Migration 2 → 3 with the injected errors of plan 7.2 | Outcomes as there; all five tables equal; path of the backup always named |
| B12 | A real window of the C2-T2 build, open across the migration; press «Создать задачу» and «Обновить» | An error in that window, nothing written |

All on Linux and on Windows. B6 for C1-T1 and C1-T2 is already covered by B2, because they have no such checks.

## C. Findings, code and tests

| Finding | Design | Modules and functions | Tests |
|---|---|---|---|
| R2-01 | Plan 4.1, unchanged | `model.py`; `store.py`: `_transaction`, `_intend`, `_apply`, `settle`; `gui.py`: `tell`, `notice_text` | Plan 7.1 |
| **R2-02** | **A** | New `presenter.py`; `store.py`: `acknowledge` removed, `presenter`, `_mark_seen`; `gui.py`: `App.__init__`, `reload`, `confirm` | **A1 to A10** instead of the rows for 02 in plan 7.1 |
| R2-03 | Plan 4.3. The comparison is now in `Presenter.show` | `gui.py`: `compose`, `say`, `announce`, `reload` | Plan 7.1, and A4 to A6 |
| **R2-05** | **B.3** and the contract table of plan 4.4 | `store.py`: `SCHEMA_VERSION`, `SCHEMAS`, new triggers, `Store.__init__`, `_write`, `_add_intent`, `_end`, `_add_event`, `create_project`, `create_task`, `change`; `model.py`: `Change` | Plan 7.1 without the `TEMP` cases, and **B1 to B12** |
| R2-06 | Plan 4.5, now for 1 → 3 and 2 → 3 | `store.py`: `migrate_database`, `change_version`, `check_migrated`; `gui.py`: `open_store`, `main` | Plan 7.2 for both, and B11 |
| R2-07 | Plan 4.6, unchanged | `store.py`: `connect`, `check_text` | Plan 7.1 |
| R2-08 | Plan 3, unchanged. The owner's decision stands: preserved unchanged, no repair, downgrade, overwrite, restore or export | `store.py`: `check_database` (text); refused before any question | Plan 7.1 and B10 |
| R2-09 | Plan 4.7. In addition the README names version 3 | `app/README.md` | Review |
| C2R1-05 | Plan 8, unchanged. **Four Windows link cases NOT RUN, gate open** | | Plan 8 |

## D. Verified, proposed, assumed

| | |
|---|---|
| **Verified by reading the code** | `acknowledge` accepts bare tokens. C2-T2 registers `atm_writer`. Where each build checks the version. C2-T1 cannot open a database of C2-T2 |
| **Verified by experiment, Linux only** | Everything marked "confirmed" in B.2 |
| **Verified by earlier tests** | C1-T1, C1-T2 and C1-T3 refused after 1 → 2, Linux and Windows |
| **Proposed, not built** | All of A.4 and B.3, and every test in A.5 and B.4 |
| **Assumed** | Windows behaves like Linux in B.2. Old windows behave like their stores. The migration as a real function keeps what the script kept |

## E. Decisions of the owner

| No. | Question | Recommendation |
|---|---|---|
| **D-4** (new) | May the format become version 3, with a migration 2 → 3 that needs consent and makes a verified backup? | **Yes.** Without it an open window of the T2 build can write next to the new version. If no: the restriction at the end of B.3 |
| D-2 | Where may the Windows link cases be run? | As in the plan |
| D-3 | May the plan with this clarification be implemented? | As in the plan, by a direct instruction |

D-1 of the plan is answered as far as this work goes: such databases are kept unchanged and nothing is exported.
