# Claude Task — ATM Prototype Step 2: Local GUI for Task Management

## Objective

Implement the first usable local desktop interface for the ATM prototype: create, inspect, dispatch and manage synthetic tasks through a GUI. This is an emulator-only learning prototype. It is not the production ATM architecture and does not authorize real-agent integration.

## Exact baseline and branch

- Repository: `2255845/atm`
- Source baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca` (R51-reviewed Step 1 implementation plus its R50 report)
- Create a new feature branch: `prototype/step2-ui`, starting from that exact commit.
- Do not base implementation on main's report-only commits.
- If the remote branch already exists, inspect it and STOP; do not overwrite or reuse it without owner approval.

## First safety gate

Before editing:
1. Inspect `D:\\gh\\projects\\ATM`: exact path, current branch, HEAD, status, remotes and local commits.
2. Work only inside this clone and only after confirming it is clean and safe to fast-forward.
3. Fetch the required baseline. Do not reset, rebase, stash, discard, clean or overwrite any local work.
4. Verify the baseline commit exists and create the new branch from that exact SHA.
5. Check whether the installed Python interpreter can import and initialize Tkinter. Do not install anything. If Tkinter is unavailable or cannot initialize, STOP and report; do not substitute a third-party GUI library.

If any path, branch, status, ancestry or environment check is unexpected, stop without modifying anything and report the exact condition.

## Scope

Build a small, clear Windows desktop GUI using **Tkinter and Python standard library only**.

Required user capabilities:
- Open/create an ATM SQLite database by an explicit path. Reuse the existing Store safeguards: refuse an existing non-ATM database; do not overwrite or silently replace files.
- View tasks in a table/list with ID (short display), title, assigned role, status, pause reason and last update.
- Create a task with title, description and explicit assignment to Claude emulator or Codex emulator.
- Select a task and inspect its full details and append-only event history.
- Dispatch a queued task through the existing Orchestrator.
- Requeue an eligible paused task and cancel an eligible task, respecting the existing state machine.
- Refresh the task list and show clear success/error feedback.
- Make the selected task's current status and any pause reason obvious.

Safety and clarity in the UI:
- Display a persistent, prominent banner: **SIMULATION ONLY — CLAUDE/CODEX ARE EMULATORS; NO REAL AGENTS OR PROVIDER ACCOUNTS ARE CONNECTED.**
- Quota data must be labelled **SIMULATED QUOTA**, never presented as live telemetry.
- Provide a deliberate way to set a simulated quota observation for each emulator (available / confirmed exhausted / suspected exhausted / unknown). If a reliable reset time is supported by the existing model, make its reliability explicit; do not guess a reset time.
- Explain visibly that quota observations are in memory and become UNKNOWN after application restart. Unknown quota blocks dispatch.
- Never imply that a quota reset automatically authorizes dispatch. A fresh explicit observation and explicit requeue remain necessary.
- No automatic fallback or agent switching.
- Confirm before cancellation. Do not allow terminal tasks to be edited, requeued or dispatched.
- Do not make network calls or start subprocesses.

## Technical constraints

- Use Python standard library only; no pip, package managers, downloads or installers.
- Do not change the Step 1 state machine, quota policy, SQLite schema, event immutability or dispatch safety semantics.
- Prefer adding a separate GUI module and small UI/controller helpers. Keep business logic in existing Store and Orchestrator; do not duplicate state-machine logic in the UI.
- Keep the GUI responsive, but do not add threads or concurrency for this emulator-only step.
- Make UI logic testable without requiring a display. Add standard-library unit tests for non-visual controller/validation behavior. A display-dependent smoke test may be documented, but do not claim it ran unless it actually ran.
- Handle expected exceptions without crashing the GUI; preserve diagnostic details in a user-readable way.
- Use explicit database paths. Never choose a real project folder or existing business database automatically.
- Add concise launch instructions to `prototype/README.md`, including a clearly synthetic example database path in an existing folder.
- Keep all implementation and tests under `prototype/`. The only permitted root-level addition is `r52.md` as the standing report convention; do not alter architecture documents or unrelated files.

## Explicitly prohibited

- Real Claude/Codex CLI, provider APIs, quota telemetry, credentials, tokens or account access.
- Stage 0A, v0.3.10 implementation stages, production projects, real business data or external apps.
- Installing packages or changing Python/Windows/WSL/PATH/registry/security settings.
- Editing `_AI_TEAM` or any sibling directory under `D:\\gh\\projects`.
- Changing the Step 1 core semantics or adding automatic recovery/fallback.
- Starting Step 3 or expanding scope beyond the GUI described above.

## Tests and report

Run the full documented Step 1 test suite plus new Step 2 tests on each available installed interpreter among Python 3.14 and 3.15. Record exact versions, commands, test counts and results. If a version is unavailable, state that; never install it. Verify the GUI module imports without opening a window. If a real GUI smoke test is possible in the current Windows session, perform it and describe exactly what was tested; otherwise mark it NOT RUN and explain why.

Publish an English report at repository root: `r52.md`. Include:
- exact baseline and final implementation commit;
- branch name and clean working-tree confirmation;
- files changed;
- Tkinter availability check;
- features implemented and known limitations;
- exact test commands, interpreter versions and results;
- GUI smoke-test status;
- explicit confirmation that no real agents, provider APIs, packages, Stage 0A or real project data were used.

Commit and push only `prototype/step2-ui`. Do not merge to main. Do not begin Step 3. Stop after publishing the report and provide the report link.
