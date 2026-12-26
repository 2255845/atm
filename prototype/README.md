# ATM prototype — Step 1 baseline notes

This file documents the Step 1 core baseline only. Later steps added a GUI and real-CLI adapter code; consult the repository-root `AI_TEAM_MANAGER_SECTION_STATUS.md` for the current stage and limitations. The prototype remains outside the v0.3.10 implementation stages and does not implement, validate or authorize them.

Needs Python 3.11 or later, no packages. Tested on 3.14.11 and 3.15.3 on Windows.

## Run

From the `prototype` folder:

```text
python -B -m unittest discover -s tests -t .
python -B -m atm_proto <new database file in an existing folder>
```

The demo completes one task and shows a second one blocked because no quota data was supplied.

## Rules

| Status | Can become |
|---|---|
| queued | running, paused, cancelled |
| running | paused, completed, failed, cancelled |
| paused | queued, cancelled |
| completed, failed, cancelled | nothing |

- Only a successful emulator result completes a task. The database also refuses `completed` without a result.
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
- Work never moves to the other agent.
- A run cut off by a crash stays `running`. The caller must pause or cancel it; nothing resumes by itself.

## Limitations

- Quota observations live in memory. After a restart every agent is unknown and therefore blocked. The observation used for each dispatch is kept in the event history.
- An `available` observation does not expire.
- Quota is checked before a run, not during it.
- One caller at a time. There is no concurrency or operation deduplication.
- Any caller can requeue or cancel. The prototype does not check that the owner asked for it.
- Codex is only a second worker here. Review verdicts, review limits and independent review are not modelled.

**Historical note:** the owner decision required before Step 2 was subsequently made. Step 2 and Step 3 status is maintained in the repository-root `AI_TEAM_MANAGER_SECTION_STATUS.md`; this Step 1 baseline note must not be read as the current project status.


## Team instructions and review-cycle policy

For ATM work, the canonical team regulation is the repository-root `README.md`. The owner decisions and clarifications are in `../OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`. Do not treat a local `_AI_TEAM` copy as a competing authority; do not access it when the task prohibits it.

The standard work cycle is limited to three Claude task assignments and three launched independent Codex reviews, paired T1→R1→T2→R2→T3→R3. After the third task/review, stop, report the outcome to the owner, and request a new direct instruction before doing more work. An earlier accepted result ends the cycle early. An UNRESOLVED Codex attempt consumes a review slot.

Python compatibility policy: minimum supported version is 3.11+. The verified Windows test interpreters currently recorded are 3.14.11 and 3.15.3. Do not silently raise the minimum to 3.12; if code requires a newer minimum, report the incompatibility and request an explicit owner decision.
