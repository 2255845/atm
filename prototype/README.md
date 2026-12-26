# ATM prototype, Steps 1 to 3

A small educational core: tasks, a SQLite history and **emulated** Claude and Codex agents. It is outside the v0.3.10 implementation stages and does not implement, validate or authorize any of them. Step 2 adds a local window over the same core. Step 3 adds adapters for the real Claude Code and Codex CLIs, but **real launches are disabled and none has been made**. No step connects to real quotas or projects.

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

## Real CLI adapters (disabled)

`RealDispatcher` in `atm_proto/real.py` can run one task through a real CLI on Windows. It is off by default, and neither the window nor the demo can turn it on. Emulated dispatch is unchanged and never reaches it.

A launch is blocked unless all of this is true:

- Real execution is enabled in code by the caller.
- The task is queued, and the CLI of its own agent is installed as a program file. The other agent is never used instead.
- The CLI can be kept inside the sandbox. **Codex is always blocked for now**, because its read-only mode is not documented to limit which files it can read.
- The owner has authorized this one launch of this task. The permission lasts two minutes, any attempt uses it up, and it is never stored.
- Quota is `available` and observed within five minutes, or the owner has accepted unknown quota for this launch. Exhausted and suspected states cannot be overridden and survive a restart.
- No other real run is active on this computer under this Windows account.
- The working folder is a new empty folder that ATM made in `atm-synthetic-sandbox` in the temporary folder, not a link and not inside a Git repository.

What happens in a run:

- Claude Code is started with no tools, so it can only answer with text. **The working folder alone is not a security boundary**: a program running under your account can open your files.
- The program gets a short list of environment variables, without API keys. It finds its own sign-in through your profile folders; ATM does not read it.
- It runs in a Windows job object. A timeout, too much output, cancelling the task or a crash of ATM ends it and everything it started.
- Only a complete, consistent answer completes or fails the task. Every other ending pauses it as `INTERRUPTED`. After a crash of ATM the task stays `running` until the owner calls `recover` or cancels it. Nothing is repeated by itself.
- Error output is discarded. Answers are shortened, and text that looks like a secret or an e-mail address is removed. Patterns cannot catch every secret.
- The history marks the run with `"emulated": false` and records whether unknown quota was accepted. Older versions of the window refuse such a file.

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

Emulated dispatch has no approval mechanism, so unknown quota always blocks there. Step 3 implements this policy for real launches, but does not authorize any. The first real launch needs a separate decision of the owner after an independent review.
