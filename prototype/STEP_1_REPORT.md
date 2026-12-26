# Step 1 report: minimal local core

Date: 2026-12-26. Executor: Claude Code. Task: `PROMPT_CLAUDE_PROTOTYPE_STEP_1.md`. Base: `main`, commit `e43776c906277354d9fcec436f54a5e072034141`.

> **Added 2026-12-26 after R47.** The text below is the original report and describes the first version. Later changes are in `../r48.md`.
> - The owner has since decided the policy for unknown quota data. See "Owner policy for real agents" in `README.md`; the question in section 5 is closed.
> - Section 3 overstates the isolation test. It observes selected Python audit events, is not a sandbox, and does not prove the absence of all file, process or network activity.

**Step 1 works with emulated agents and all 22 of its tests pass.** It has not been independently reviewed. Step 2 has not been started.

## 1. Files added

`prototype/` did not exist before, and no existing file was changed.

| File | Purpose |
|---|---|
| `atm_proto/models.py` | statuses, allowed transitions, quota observation, countdown |
| `atm_proto/store.py` | SQLite tasks and append-only events |
| `atm_proto/emulators.py` | Claude and Codex emulators |
| `atm_proto/orchestrator.py` | quota check and dispatch |
| `atm_proto/__main__.py` | demo |
| `atm_proto/__init__.py` | package marker |
| `tests/test_lifecycle.py`, `tests/test_persistence.py`, `tests/test_quota_safety.py` | tests |
| `tests/support.py`, `tests/__init__.py` | shared test setup, package marker |
| `README.md`, `STEP_1_REPORT.md`, `.gitignore` | usage and rules, this report, exclusion of local databases and caches |

## 2. Implemented behavior

- **Lifecycle:** six statuses and an explicit transition table. Invalid transitions raise an error and change nothing.
- **Completion:** only a successful emulator result completes a task. An emulator exception is recorded as `failed` and raised again.
- **Persistence:** a status change and its event are one transaction. Reopening the file restores both.
- **Quota:** available, confirmed exhausted, suspected exhausted and unknown are separate states. All except available pause the task and record the observation used. Unknown gives `WAITING_FOR_QUOTA_POLICY`.
- **Recovery time:** a countdown needs a supplied reset time marked reliable. Otherwise the text is "Recovery time unknown".
- **No fallback:** a task runs only on the emulator it was assigned to.

## 3. Verification

Run from `prototype/` with interpreters that were already installed:

```text
python -B -W error -m unittest discover -s tests -t .
```

| Interpreter | SQLite | Result |
|---|---|---|
| Python 3.15.3 | 3.53.4 | Ran 22 tests, OK |
| Python 3.14.11 | 3.50.4 | Ran 22 tests, OK |

- **Transitions:** all 36 status pairs are covered.
- **Demo:** run once on 3.15.3 with a temporary database. The Claude task completed; the Codex task paused with `WAITING_FOR_QUOTA_POLICY`. A second run on the same file was refused.
- **Isolation test:** it fails on any process launch, socket use, file opened for writing, or database outside the test folder. To confirm that it detects violations, four were planted in a temporary copy: a harmless `python -V` process, a socket that was never connected, and two file writes. The test failed for each. The copy was deleted.

The isolation test observes Python-level events only. It does not isolate the program.

## 4. Boundaries

- No packages were installed and no virtual environment was created.
- No Windows, WSL, PATH, registry or security setting was changed.
- The prototype and its tests used no real agent, provider API or network.
- No Stage 0A file was run or changed, and no other project was opened.
- No provider quota was measured. All quota data in the tests and demo are fixtures.

## 5. Limitations and owner decision

The README lists all limitations. The ones that matter for Step 2:
- quota observations are kept in memory and become unknown after a restart;
- quota is checked before a run, not during it;
- an available observation does not expire;
- Codex is only a second worker; review is not modelled.

**Owner decision before Step 2: should a real-agent run be allowed when quota data is unknown?** v0.3.10 §15.1 shows "Нет данных" for subscription figures under the selected API option, so a strict block would stop every run there. Recommendation: warn and require the owner's permission for each run. Until the owner decides, the prototype blocks.

## 6. Deviations

- **Publication:** the prompt does not mention commits. The prototype was committed and pushed to `main` under the owner's standing instruction to keep project files in this repository.
- **One file outside `prototype/`:** the owner's standing instruction also requires a numbered report, so `r43.md` was added at the repository root.
- **Extra files:** `__main__.py`, `support.py`, `tests/__init__.py` and `.gitignore` are additions to the suggested structure.
