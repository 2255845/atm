# ATM prototype, Steps 1 to 3

A small educational core: tasks, a SQLite history and **emulated** Claude and Codex agents. It is outside the v0.3.10 implementation stages and does not implement, validate or authorize any of them. Step 2 adds a local window over the same core. Step 3 adds adapters for the real Claude Code and Codex CLIs, but **real launches are unavailable and none has been made**. No step connects to real quotas or projects.

Needs Python 3.11 or later, no packages. The window also needs Tkinter, which the standard Windows installer includes. Tested on 3.14.11 and 3.15.3 on Windows.

## Run

From the `prototype` folder:

```text
python -B -m unittest discover -s tests -t .
python -B -m atm_proto <new database file in an existing folder>
```

The demo completes one task and shows a second one blocked because no quota data was supplied.

## Window

From the `prototype` folder in PowerShell, with a clearly synthetic database in the existing temporary folder:

```powershell
python -B -m atm_proto.gui "$env:TEMP\atm-synthetic-demo.db"
```

If that file does not exist, it is created. Without a path, the window opens no database until you choose **Open database** or **New database**. A file that is not an ATM prototype database, or is a damaged or incomplete one, is refused and the current database stays open. An existing file is never replaced or repaired.

1. Create a task and assign it to the Claude or Codex emulator. Creating a task does not dispatch it.
2. Record a **simulated** quota observation for that emulator.
3. Select the task and dispatch it. Its status, pause reason and history are shown on the right.

- If dispatch is blocked, the task is paused. Record a new observation, requeue the task and dispatch it again; none of these steps happens by itself.
- Simulated quota is lost when the window closes or another database is opened. Both emulators are then unknown, which blocks dispatch.
- A reset time is optional, needs a UTC offset and counts as reliable only if you tick the box. Reaching it does not allow dispatch.
- The list and the countdown change only after an action or **Refresh**.
- **Why is REAL blocked?** lists every reason why the selected task cannot go to a real CLI. The window has no button that starts one.
- The emulators always succeed here, and there is no manual pause. A task left `running` by a crash can only be cancelled in the window.

### Check when a database is opened

The whole event history is checked against the rules below and against each task. This finds contradictions, not a careful consistent forgery. The check has known limits:

- If the computer's clock was set back between related records of a task, a genuine file is refused as well.
- `Store.pause` accepts any reason and any notes and does not record who paused the task. A pause with a quota reason and no dispatch data is therefore accepted, although it may be a damaged dispatch record.
- For the same reason, a manual pause is refused if its notes look like incomplete or contradictory dispatch data: with a quota reason, if they use any of the names `agent`, `emulated` or `quota`; with another reason, only if they use all three.

**Numbers in event details must be finite.** A file with `NaN`, `Infinity`, `-Infinity` or a number too large for a float, such as `1e9999`, is refused, at any depth. `Store.pause` does not check this, so an older file with such a note can exist. It is not changed or repaired; what to do with it is the owner's decision.

## Rules

| Status | Can become |
|---|---|
| queued | running, paused, cancelled |
| running | paused, completed, failed, cancelled |
| paused | queued, cancelled |
| completed, failed, cancelled | nothing |

- `Orchestrator.dispatch` is the only supported way to start and finish an emulated run, and `RealDispatcher.launch` a real one. The store has no public method for either; underscore methods are internal, which Python does not enforce.
- Only a valid successful result from the current run completes a task. A wrong result type, a non-Boolean `success` or empty text fails the task and raises an error.
- An interrupted run can never be finished later, even through the same database connection.
- The database also refuses `completed` without a result.
- A status change and its event are written in one transaction. Events cannot be updated or deleted through SQL. Someone who can edit the file can still remove that protection.
- Times are UTC ISO 8601, for example `2026-01-01T12:00:00.000000+00:00`.
- The database path is always supplied by the caller. An existing file that is not an ATM prototype database is refused.

| Quota state | Dispatch |
|---|---|
| available | runs |
| confirmed exhausted | paused, `CONFIRMED_EXHAUSTED` |
| suspected exhausted | paused, `SUSPECTED_EXHAUSTED` |
| unknown or not supplied | paused, `WAITING_FOR_QUOTA_POLICY` |

- A countdown exists only when the caller supplies a reset time and marks it reliable. Otherwise the text is "Recovery time unknown".
- A passed reset time does not unblock anything. A new observation and an explicit `requeue` are required.
- The quota is checked before the emulator is looked up. If the quota allows the run but no emulator is registered, `MissingEmulator` is raised and the task stays queued.
- An observation is refused if it is older than the one held or dated in the future. At equal times it cannot replace a block.
- Work never moves to the other agent.
- A run cut off by a crash stays `running`. The caller must pause or cancel it; nothing resumes by itself.

## Real CLI adapters (unavailable)

`atm_proto/real.py` contains the checks for running one task through a real CLI on Windows. **It cannot be used**: the prototype has no trusted way to confirm that the owner decided on a launch, because any Python code can call it. There is no setting, button or argument that turns it on. Only the tests replace the internal constant, to run fake programs. Emulated dispatch is unchanged and never reaches this code.

If launches ever became available, all of this would still be required:

- The task is queued, and the CLI of its own agent is installed as a program file. The other agent is never used instead.
- **Codex is always blocked**, whatever adapter is used, because its read-only mode is not documented to limit which files it can read.
- There is an unused ticket for this one launch of this task. It lasts two minutes, any attempt uses it up first, and it is never stored. **A ticket is not proof of the owner's approval.**
- Quota is `available` and observed within five minutes, or unknown quota was accepted for this launch. An observation counts for one launch.
- No other real run is active on this computer, whatever database or folder it uses.
- The working folder is a new empty folder that ATM made in `atm-synthetic-sandbox` in the temporary folder, not a link and not inside a Git repository.
- It is established that no earlier limit of this agent was lost. **Nothing in ATM can establish that** (see below), so this alone blocks every launch.
- ATM can write a record that blocks the whole account until the end of the run is recorded. Without it there is no launch.
- The task, the program file, the folder, the quota, that record and the missing loss are checked again immediately before the program may run, and after them, last of all, the age of the ticket and of the quota observation. A new block from any ATM process either stops the start, or its writer is told that it is recorded only after the start is over. This also holds if the writer could not get the lock and had to write without it; it then waits without a time limit.

**An exhausted limit stays blocked.** It is kept in the task history and, for all databases of the account, in `exhausted-<agent>.json` in the sandbox folder. No later run, observation or passed reset time ends it, because nothing here can reliably show that it is over.

- If the task was cancelled or changed meanwhile, it stays that way, and ATM keeps the limit in a separate paused task named "Exhausted limit of ...". Requeuing or cancelling that task does not end the block.
- If ATM crashes, or the end of a run or its limit cannot be written, the record made before the start stays. All databases of the account are then blocked as suspected, even after `recover`, which also writes the suspicion into its own journal.
- If that file cannot be written, the limit goes into another file, `exhausted-<agent>-<id>.json`, which also blocks as suspected and which no run removes. If no file can be written, a named Windows event blocks every ATM process on this computer while one of them runs. If that fails as well, the caller gets an error instead of a confirmation, after ATM has tried to write the limit into the journal of its own database. The end of a run removes the record made before its start only if nothing reports a limit at that moment.
- **A missing record never proves that there was no limit.** If no file could be written and all ATM processes have ended, other databases have no trace of it, and if the journal failed too, nobody has. So a launch also needs a second named event which says that no limit was lost. It is clear whenever a first ATM process opens it, it is cleared when a limit cannot be written to a shared file, and nothing in ATM sets it. After every restart of all ATM processes the state is therefore unresolved and nothing can be launched. A trusted decision of the owner would have to set it; only the tests do. **There is no automatic recovery and no supported way to end a block.** An observation that the quota is available counts as unknown while this event is clear. **Only one ATM process can count on it.** A process that learns of a limit may fail to write any file and to change any event, and nothing would tell the others. So every ATM process announces itself with one more event before it can do anything here, and from then on that second event counts for none of them until all have ended. A process that cannot announce itself is refused, so it cannot report a limit either. Opening a second window, or "Why is REAL blocked?" in it, is enough. This is stricter than necessary, on purpose. An answer of Windows other than "set" or "not set" is an error and blocks. Windows does not check who sets a named event, so another program of the same user could; it is no protection against that.
- An unreadable record or folder blocks as well. While that event is set, ATM does not notice that somebody deletes a record. A database that recorded the limit in its own history still blocks, and its next refused launch, or `recover`, writes the record again.
- Nothing here is guaranteed to survive a power failure.

What would happen in a run:

- Claude Code is asked to use no tools, so it should only answer with text. No real run has confirmed this.
- **None of these checks is a security boundary.** A program running under your account can open your files. Folder checks, a short environment and a job object do not prevent that.
- The program gets a short list of environment variables, without API keys. It finds its own sign-in through your profile folders; ATM does not read it.
- A timeout, more than 1,000,000 bytes of output and error output together, cancelling the task or a crash of ATM ends the program and everything it started.
- A reported limit always wins, even next to a successful answer. A limit that appears only in a damaged line counts as suspected. Otherwise only a complete, consistent answer completes the task: a repeated key at any depth, an unknown field in the answer or in a limit, or a wrong type pauses it. Every other ending pauses it as `INTERRUPTED`.
- Once the program may have run, only a complete and consistent answer shows that no limit was missed. Without one, for example after a timeout, a cancellation, a crash, or with empty, damaged or contradictory output, the task is `INTERRUPTED` and the account is blocked as suspected, in the journal and for all databases. A stop is judged by the same rules as a normal end and never gives a success. If ATM itself ended the program, even a complete answer does not count, because more could have followed. Only a start that was certainly refused before the program ran does not block.
- **A reported error never fails the task.** No material in this project shows which errors of a CLI rule out an exhausted limit, whatever the exit code is. So every error, also a clear one, pauses the task as `INTERRUPTED` and blocks the account as suspected. The text of the error is kept in the history. Real runs therefore never end as `failed` for now.
- The only outputs that give a result are synthetic examples of this project. For Claude Code: exit code 0 and one `result` record with `subtype` `success`, `is_error` false and a text that is not empty, with no sign of an error in any record, and otherwise only `system`/`init` and `assistant` records without content before it, and `rate_limit_event` records with status `allowed` or `allowed_warning`. For Codex: exit code 0, exactly one `agent_message` with text, optional `reasoning` items and a final `turn.completed`. **No output of a genuine CLI has been checked**: which fields, error types, exit codes and limit reports it uses, for any version, is unknown.
- Only a line feed ends a line of output, and only the white space of JSON may surround a record. Other bytes make the line damaged.
- Records and fields that this project has no material about are refused. That includes the content of `assistant` records, most fields of the first `system` record, the token counts other than `input_tokens`, and the contents of `modelUsage` and `permission_denials`. **So the answer of a genuine CLI will probably be refused and block the account.** Its format must be established for an exact version, with examples, before any real use.
- A cancelled task stays cancelled. After a crash of ATM the task stays `running` until someone calls `recover` or cancels it. Nothing is repeated by itself.
- Error output is counted and discarded. Answers are shortened, and text that looks like a secret or an e-mail address is removed. Patterns cannot catch every secret.
- The history marks the run with `"emulated": false`. When a database is opened, the start and the pause of a real run are checked against each other. A real Codex run, a real run after an exhausted limit of the same agent in any task, and an answer after a permission that had expired are refused. After a real run, a manual pause note cannot use the names that ATM uses there, such as `real_run`, `cause` or `observation`.

## Limitations

- Quota observations live in memory. After a restart every agent is unknown and therefore blocked. The observation used for each dispatch is kept in the event history.
- An `available` observation does not expire.
- Quota is checked before a run, not during it.
- One caller at a time. There is no concurrency or operation deduplication.
- Any caller can requeue or cancel. The prototype does not check that the owner asked for it.
- Codex is only a second worker here. Review verdicts, review limits and independent review are not modelled.

- The isolation test observes selected Python audit events during one successful run of each emulator. It is not a security sandbox and does not prove that there is no file, process or network activity.

## Owner policy for real agents

Decided by the owner after Step 1 was written:

- When quota telemetry is unavailable or unknown, show a warning and require a separate explicit owner approval for **each individual launch**.
- Without that approval, the launch is blocked.
- An approval cannot be reused. It does not authorize fallback or another agent.
- There is no automatic launch and no automatic fallback.

Emulated dispatch has no approval mechanism, so unknown quota always blocks there. Step 3 prepares this policy for real launches, but cannot confirm an owner's approval and therefore allows none. That needs a trusted approval step, stronger isolation, an independent review and a separate decision of the owner.
