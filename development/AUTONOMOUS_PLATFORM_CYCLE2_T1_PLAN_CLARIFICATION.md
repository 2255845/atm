# ATM autonomous platform · Cycle 2 T1 · Plan clarification (R3-03a, R3-03b)

29 December 2026 · Clarifies `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN.md`, blob `5f57aaba48186a3579b9dc12597e8caa8e768ee6`, commit `e2436cc`. The plan itself is unchanged. No application code or tests were changed. Published with the owner's separate permission of 29 December 2026, which covers this document only.

## 1. Recommendation

**Ready for implementation, on two conditions:**

1. The owner approves **schema version 2** with a migration (decision C-1). The plan's schema-free variant cannot meet the restart requirement, so I withdraw it.
2. The Windows symbolic-link cases are treated as **unverified** until tested (section 4.3). They are an acceptance gate for implementation.

| Decision for the owner | Recommendation |
|---|---|
| C-1. Durable operation record in the database, schema 2 | Approve. It replaces plan decision V-1 (marker in the event note) |
| C-2. In-place migration, after consent and a verified backup file | Approve. T3 code will refuse the migrated database |
| C-3. Refuse an identical task created after this window's last refresh | Keep plan decision V-2 |
| C-4. How to test Windows symbolic links: this account lacks the privilege | Choose a test account or machine that has it. Otherwise accept the gap explicitly |

## 2. R3-03a: uncertain COMMIT and restart

### 2.1. What was wrong in the plan

The token existed in memory and in the event note. After a restart nothing tells ATM which token to look for, so the note proves nothing useful. Project creation had no event and therefore no token at all.

### 2.2. Where the intent can live

| Option | Pre-COMMIT evidence after a crash | Weakness |
|---|---|---|
| Record in the same transaction as the change | None. It appears and disappears together with the change | Cannot express "attempted" |
| Separate journal file | Yes | Two stores with no common atomic step. A late database commit cannot be fenced by a file |
| **Separate, earlier transaction in the same database** | **Yes** | Has its own uncertain COMMIT, but at that point the change has not been issued, so this window is harmless |

The third option is the smallest one with a defensible guarantee. It needs a table, hence schema 2.

### 2.3. Protocol

New table `operations`: random unique `token`, `kind`, `subject` (what the user asked for), `state`, `project_id`, `event_id`, `acknowledged`.

States: `intent → applied` or `intent → abandoned`. Both are final and enforced by a trigger. A partial unique index allows **at most one open intent in the whole database**.

```text
T1  BEGIN IMMEDIATE; validate the database and the request; refuse if any intent is open;
    INSERT intent(token); COMMIT
T2  BEGIN IMMEDIATE; validate again; make the change;
    UPDATE ... SET state='applied' WHERE token=? AND state='intent'   -- must change exactly one row
    COMMIT
F   the fence, used to resolve an unfinished operation:
    BEGIN IMMEDIATE; UPDATE ... SET state='abandoned' WHERE token=? AND state='intent';
    read the state; COMMIT
```

T2 and F compete for the same row under the write lock. If F commits first, T2 finds no open intent and must roll back, however late it arrives. If T2 commits first, F reads `applied`. No process-liveness check, timeout or clock is involved.

**Simulation.** The start's T2 marks the start `applied` and inserts the outcome's intent **in the same transaction**. A recorded start therefore always has a durable, separate outcome record. Completion, failure and Ctrl+C interruption all consume that outcome intent. An open outcome intent also stops another window from marking a live run as interrupted without resolving it first.

**Projects** follow the same protocol. Identity is the token, and the row created is `operations.project_id`. Names are never used to decide what happened.

### 2.4. Crash and error table

| Moment | Durable state found | Resolution |
|---|---|---|
| Crash before T1 COMMIT | No record | Nothing was attempted |
| T1 COMMIT ambiguous | Record or no record; T2 never issued | Fence the token. Not saved |
| Crash between T1 and T2, or before T2 COMMIT | `intent` | Fence. Not saved |
| T2 COMMIT succeeded, crash before the UI knew | `applied`, not acknowledged | Report "saved" at restart, with the project or task number |
| T2 COMMIT raised | `applied` or `intent` | Fence: the answer is exact either way |
| T2 rolled back cleanly | `intent` | Fence. Not saved |
| Fence COMMIT ambiguous | Any | Still unresolved. Repeating the fence is idempotent |
| Crash after the simulation start, before its outcome | Start `applied`, outcome `intent` | "Start saved, outcome not saved." The task stays `running` until the user marks it interrupted |
| `-journal` left behind by a crash | Database not opened in place | Existing T3 recovery on a copy, then the rows above apply to the copy |
| Database busy, missing or damaged | Unknown | Stay blocked and show the operation |

### 2.5. When a retry is safe

A retry is offered only when **both** hold:

1. the earlier token was read back as `abandoned` after a fence COMMIT that returned success, or a validated read shows that the token was never recorded;
2. no open intent exists in the database.

In every other case all writes are refused, in every window. ATM never repeats an action by itself. A retry is a new click with a new token.

### 2.6. Restart and several windows

- **At start** ATM reads unresolved and unacknowledged operations before enabling any button. There can be at most one open intent, and any number of unacknowledged `applied` ones.
- **An open intent at start** may belong to a live window, so it is never fenced automatically. The window shows it and offers "Resolve". Resolving is safe even if the other window is alive: that window's late commit is refused.
- **The window's own failed operation** is fenced once, during the refresh that already follows an error. After that, only on "Refresh".
- **`acknowledged`** is set after a complete screen refresh, together with the next T1 or on normal close. If that write is lost, the "saved" notice simply appears again.
- **Two live windows with the same request** are two valid operations to the database. C-3 covers this with a stale-screen refusal. It is a guard against mistakes and is not used as an idempotency key.

### 2.7. Migration

Schema 1 is not changed silently. On opening a version 1 database ATM asks for consent, with No as the default. It then takes `BEGIN IMMEDIATE`, validates, and publishes a version 1 image from `Connection.serialize()` under a new exclusive name. It verifies that backup, creates the table, index and triggers, sets `user_version = 2` and commits. All of this is one transaction, and the version number itself tells whether an ambiguous COMMIT happened. On refusal the database stays untouched and unopened. Old events and tasks are not rewritten. T3 windows left open refuse the next action, because they check the version in every transaction.

Costs: one extra commit per action, and three for a simulation instead of two. Each repeats the full validation unless T1 is limited to the operation and request checks. That limit is acceptable because T2 validates everything.

### 2.8. What this guarantees

- **Process crash or kill:** each operation is reported as saved, not saved or unresolved, and a retry cannot duplicate it.
- **Power loss:** the operation record and the change still agree, because they share a transaction. However, the **last** reported commit may be rolled back. SQLite documents this for `synchronous=FULL` in DELETE journal mode and recommends `EXTRA`, which syncs the directory after the journal is removed. ATM currently uses the default, measured as FULL. Set `EXTRA`. I found no documented equivalent for Windows, so the UI and README must not promise survival of a power failure.
- **Outside the guarantee:** programs that bypass ATM, faulty disks, and continued use of an old original after recovery to a copy.

## 3. Changes to the plan for R3-03a

- Remove the event-note marker (V-1) and the neutral wording for projects.
- Add the table, fence, restart screen and migration. Raise `SCHEMA_VERSION` to 2, and teach `identify` and `check_database` both versions.
- The in-memory `UNKNOWN` state remains as the first lock. The database record becomes the source of truth.
- Tests A7, A11, A12 and A17 are replaced by section 5.2. The "no schema change" acceptance criterion is dropped.

## 4. R3-03b: the notice file

### 4.1. Strategy

Name: `atm-notice-<32 random hex digits>.txt`, beside the database, with a new name for every notice. ATM never opens an existing notice.

**Windows:** `CreateFileW` through `ctypes`, with `CREATE_NEW`, `FILE_FLAG_OPEN_REPARSE_POINT` and sharing for reading only. **Linux:** `openat` on an opened directory descriptor with `O_CREAT | O_EXCL | O_NOFOLLOW`.

Before writing any text, compare the created file's real location with the database folder resolved at start. Windows uses `GetFinalPathNameByHandleW`; Linux compares the directory descriptor's device and inode. On a mismatch write nothing, leave the new empty file and report failure.

"Exists" and "access denied" are both refusals. Up to three names are tried when the name exists. Any other error stops the attempt. The lock stays on in every case.

`open(path, "xb")` behaved the same as the native call in every case that could be tested. The native call is still preferred, because it states the reparse-point rule explicitly and gives a handle for the location check.

### 4.2. Results

| Existing object at the exact name | Linux ext4 | Windows NTFS |
|---|---|---|
| Regular file, empty file, valid ATM database | Refused | Refused, error 80 |
| Hard link to another ATM database | Refused | Refused, error 80 |
| Read-only file | Not tested | Refused, error 80 |
| Directory | Refused | Refused, error 5 |
| Junction, and junction to a missing folder | Not applicable | Refused, error 5 |
| Symbolic link to a file, a database, a folder, a missing file | Refused | **Not tested:** error 1314, no privilege |
| Named pipe | Refused | Not applicable |
| 8 concurrent creators, 100 rounds | Exactly one winner each round | Exactly one winner each round |

No pre-existing file changed by a single byte, no file appeared at a link target, and the other database still opened.

### 4.3. Limits

- **Windows symbolic links are not verified.** The Microsoft page I read describes `CREATE_NEW` as failing if the file exists, but does not promise that it refuses to follow a link. An unpredictable name makes a planted link impractical, but that is not proof.
- **A replaced parent folder is not prevented.** When the folder was swapped for a link, both systems created the new file in the other folder. An existing file there was still refused and preserved. The location check detects this and writes no text. It can leave an empty file behind.
- The check cannot stop a swap that happens after it. The text then goes to ATM's own new file through the open handle and never into an existing one.
- A Microsoft forum moderator states that handle-relative creation with reparse protection is not established by the documentation. `CreateFile3` offers protection against path redirection, but only from Windows 11 24H2, so ATM cannot rely on it.

### 4.4. Durability

| Step | Linux ext4 | Windows NTFS |
|---|---|---|
| Write and flush succeeded | Survives an ATM crash, not power loss | Same |
| File `fsync` succeeded | File contents were handed to the disk. The name is not covered | `FlushFileBuffers` on the file. The name is not documented as covered |
| Name in the folder | Needs a separate `fsync` of the folder. It returned success here | `FlushFileBuffers` on a folder handle returned success here, but I found no documented guarantee |

ATM therefore reports "notice written" only after write, file sync, folder sync (Linux) and close all succeed. It never says that the notice survives a power failure. No power-loss test was run. If write, sync or close fails, the partial file stays and ATM says that no notice was saved. Since the operation record is in the database, the notice is only a convenience and correctness no longer depends on it.

## 5. Tests

### 5.1. Actually run

These are throw-away models outside the repository, using synthetic data. They are **not** the application test suite, which was not run. `protocol.py` uses the real T3 schema with the proposed table and protocol. `notice.py` compares three ways of creating the file.

| System | Python / SQLite | `protocol.py` | `notice.py` |
|---|---|---|---|
| Linux 6.18.44, ext4 | 3.11.18 / 3.45.1 · 3.12.3 / 3.45.1 · 3.13.18 / 3.55.0 | 91 checks, 0 failures on each | Section 4.2 |
| Windows 10.0.26300, NTFS | 3.14.11 / 3.50.4 · 3.15.3 / 3.53.4 | 91 checks, 0 failures on each | Section 4.2, same on both |

```text
Linux:    python3.11 -B protocol.py          python3.11 -B notice.py          (also 3.12 and 3.13)
Windows:  <python.exe> -B -X utf8 protocol.py    <python.exe> -B -X utf8 notice.py    (3.14 and 3.15)
SHA-256:  protocol.py b36bffc44cc2d60e1fea9e3532885ab85b376d10e4fee5f2b4cf47b810057cd2
          notice.py   9a0f31f285ecac747d01f3d7de1156830f6a6596f78a94e26aed62fff21b45f8
```

`protocol.py` covers project creation, task creation and simulation at every COMMIT. At each one the process is killed before and after it, or an error is raised with the change saved and with it lost. It then fences, retries and checks for exactly one result. It also covers a live second window, a late commit after the fence, an ambiguous fence, a killed migration, and T3 refusing version 2. Time was frozen, so equal operations had identical rows.

On Linux a partial write (size limit), "no space" and folder sync were also exercised.

**Not modelled:** the window, `acknowledged`, the restart screen, the backup before migration, the location check of section 4.1, and T3's journal recovery combined with an open intent. The model let SQLite replay journals itself, which ATM does not do.

### 5.2. Still required during implementation

**Operations**

1. Every row of section 2.4 through the real `Store`, with a killed child process and an independent connection.
2. All six write routes, with errors at T1, T2 and the fence. Repeat them through the real window, with the retry button pressed while unresolved.
3. Restart with an open intent, with several unacknowledged operations, and with both.
4. Two real processes: one paused between T1 and T2, fenced by the other, then resumed.
5. Two equal projects or tasks with identical text and time: tokens tell them apart.
6. Open intent plus a leftover journal: recovery to a copy, then resolution.
7. Lost acknowledgement: the notice repeats and nothing is written twice.
8. Damaged operation rows (unknown state, wrong event, two open intents) are refused and named.
9. C-3: identical task after, and before, the last refresh.

**Migration**

10. Consent refused; backup name taken; backup write failure; kill before and after COMMIT; ambiguous COMMIT; open T3 window. The version 1 image must equal the backup's content.
11. Databases from T1, T2 and T3 with all statuses, including `running`.

**Notice file**

12. Every row of section 4.2 through the real code, plus the pre-existing `work.db-saved.txt` as plain text and as a database, all compared byte for byte.
13. **Windows symbolic links, all four kinds, on a system where they can be created.** A skip is reported as a gap, not as a pass.
14. Parent swapped before creation: no text written, lock kept, failure reported.
15. Injected failures of write, flush, sync, folder sync and close, and a folder without write permission: no success message.

The rest of plan section 7, the full regression suite and the deliberate-defect check stay in force. No available environment can test real power loss.

## 6. Evidence and sources

The scripts and Linux output are in the project files, `cycle2-t1/evidence/`. Windows output was returned by a session on the owner's computer. The scripts remain there in `D:\GH\Projects\_atm_c2_facts_removed_2026-12-29`, which can be deleted.

Documentation was read on 29 December 2026 through a page-reading tool. The SQLite statements come partly from its extracts, so implementation should recheck the exact wording:

- [SQLite: PRAGMA synchronous](https://www.sqlite.org/pragma.html)
- [SQLite: atomic commit](https://www.sqlite.org/atomiccommit.html)
- [Microsoft: CreateFile2](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfile2)
- [Microsoft Q&A: NtCreateFile and reparse points](https://learn.microsoft.com/en-us/answers/questions/6059993/ntcreatefile-supported-api-contract-for-secure-han)

The statement that a file sync on Linux does not cover the folder entry is general knowledge of `fsync(2)`. That page was not opened here.
