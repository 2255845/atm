# Claude Task — ATM Prototype Step 1: Minimal Local Core

## Objective

Create the first small, runnable ATM prototype core in this repository. This is an **experimental educational prototype**, explicitly outside the implementation stages of the approved ATM v0.3.10 architecture. It does not amend, implement, validate, or authorize any v0.3.10 stage.

The goal is a narrow, testable first slice: Python standard library + SQLite + in-process Claude/Codex emulators + automated tests. Keep the implementation deliberately small. Prefer clear, boring code over extensibility.

## Authority and hard boundaries

The owner's current approval covers only this Step 1 prototype task and the scope below.

**Allowed**
- Inspect the repository and the current Python environment.
- Add files only under `prototype/`.
- Use the Python standard library, especially `sqlite3`, `unittest`, `dataclasses`, `enum`, `datetime`, and `json`.
- Run the prototype's own unit tests and a harmless local demo, if a suitable Python interpreter is already available.
- Produce a concise English report.

**Not allowed**
- Do not install, upgrade, download, or configure any software or package.
- Do not use pip, virtual-environment creation, package managers, or external dependencies.
- Do not use WSL or change Windows, PowerShell, registry, services, security settings, PATH, environment variables, or system configuration.
- Do not access or modify any real user project or data outside this repository.
- Do not connect to, invoke, inspect credentials for, or otherwise use real Claude Code or Codex CLI processes. Agent emulators must be ordinary in-process Python objects; do not use subprocesses or shell commands.
- Do not use network access, APIs, MCP, plugins, or external services.
- Do not inspect, execute, modify, or activate Stage 0A or its kit.
- Do not add PySide6, a GUI, WSL integration, real-agent adapters, model/API clients, automatic package installation, or project-file access.
- Do not modify architecture documents, README, document register, section status, or any files outside `prototype/`.
- Do not broaden the task or silently make product/architecture decisions.

If Python is unavailable or the environment cannot safely run the tests, **do not install or repair anything**. Complete only what can be done safely and report the blocker.

## Required first action

Inspect the current branch/status and the repository's existing instructions. Confirm that `prototype/` does not contain existing work that would be overwritten. Do not discard, reset, or overwrite unrelated changes. If there is a conflict or pre-existing prototype work, stop and report it before editing.

## Step 1 deliverable

Create a minimal package under `prototype/`. A suggested structure (adjust only if a simpler structure is clearly better):

```text
prototype/
  README.md
  atm_proto/
    __init__.py
    models.py
    store.py
    orchestrator.py
    emulators.py
  tests/
    test_lifecycle.py
    test_persistence.py
    test_quota_safety.py
```

Implement only these capabilities:

1. **Task lifecycle**
   - Create a task with an ID, title/description, assigned emulator role, status, timestamps, and persisted result/error fields.
   - Support a small explicit state machine: queued, running, paused, completed, failed, cancelled.
   - Reject invalid transitions; do not silently repair inconsistent state.
   - A completed task must have a successful emulator result. A paused or failed task must never be reported as completed.

2. **SQLite persistence**
   - Store tasks and an append-only event history in a local SQLite database.
   - Use transactions for state changes and their corresponding events so they cannot diverge.
   - Store timestamps in a consistent documented format (UTC ISO 8601 recommended).
   - Reopening the database must restore the task and event history.
   - Keep database creation local to an explicitly supplied prototype data path; never search user folders or infer a data location.

3. **In-process agent emulators**
   - Provide deterministic Claude and Codex emulator implementations.
   - They must not launch processes, execute commands, access files outside the prototype's own test fixtures, or access the network.
   - They should return controlled success/failure outcomes for tests. Do not simulate actual model reasoning or claim to test real agents.

4. **Quota/availability model — first-class, but no invented telemetry**
   - Represent each agent's quota/availability distinctly, at minimum:
     - available;
     - confirmed exhausted;
     - suspected exhaustion;
     - data unavailable/unknown.
   - Keep observed facts, observation time, source, and any known reset time separate. Never invent token counts, reset times, or countdowns.
   - A reset countdown may be calculated only from a reliably supplied reset timestamp. If none is supplied, expose the state as **"Recovery time unknown"**.
   - Confirmed exhaustion and suspected exhaustion must safely pause/block dispatch to that agent, preserve task state and event history, and never mark unfinished work successful.
   - Unknown/unavailable telemetry must remain explicitly unknown and must never be presented as available or exhausted. For this isolated emulator-only step, do not silently choose a general real-agent operating policy for unknown telemetry. Make dispatch fail closed with a distinct `WAITING_FOR_QUOTA_POLICY`/blocked outcome and record the reason; document that the owner must decide the real-agent policy before Step 2. Do not implement automatic single-agent fallback.
   - Include tests for confirmed exhaustion, suspected exhaustion, unknown telemetry, known reset time, and unknown reset time.
   - Do not claim that any real provider quota has been measured or integrated.

5. **Minimal orchestration path**
   - Provide a small Python API and, if useful, a simple local demo entry point that creates a task, dispatches it to an emulator when allowed, and persists the outcome.
   - No GUI and no background workers or concurrency in this step.
   - No free-form command execution or dynamic tool invocation.

## Tests and acceptance criteria

Use only `unittest` and temporary directories/databases created by the tests. Tests must not touch the user's real data.

At minimum, test:
- task creation and valid/invalid lifecycle transitions;
- successful and failed emulator outcomes;
- task/event atomic persistence and restoration after closing/reopening SQLite;
- confirmed exhaustion and suspected exhaustion prevent dispatch and preserve unfinished state;
- unknown quota data remains distinct from exhaustion/availability and blocks dispatch pending an explicit policy;
- reset countdown is present only for a supplied reliable reset timestamp; otherwise it says "Recovery time unknown";
- no blocked, interrupted, or failed task is marked completed.

Run the tests if an existing compatible Python interpreter is available. Report the exact interpreter version and exact test command/result. Do not claim tests passed unless you actually ran them.

## Design constraints

- Keep APIs typed and small; use type hints.
- Add no third-party dependency.
- Avoid abstractions that are not needed by this first slice.
- Make failures explicit; do not swallow exceptions.
- Do not store secrets or real provider credentials.
- Do not include real-agent integration stubs that could accidentally be mistaken for working adapters.
- Document known limitations and the unresolved owner decision about unknown quota telemetry.

## Completion report

Create `prototype/STEP_1_REPORT.md` containing, in English:
1. files added/changed;
2. concise description of implemented behavior;
3. Python version and exact test command/result, or why tests could not be run;
4. confirmation that no packages were installed, no system/WSL settings changed, no real agents/network/Stage 0A/real projects were accessed;
5. known limitations and the owner decision required before Step 2;
6. any deviations from this prompt.

Do not start Step 2. Do not install PySide6. Do not connect real CLIs. Stop after this deliverable and wait for owner review.
