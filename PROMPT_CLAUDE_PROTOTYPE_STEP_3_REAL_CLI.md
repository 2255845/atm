# PROMPT — CLAUDE — ATM STEP 3: REAL CLI ADAPTERS IN AN ISOLATED SANDBOX

## Role
You are the implementation agent (Claude). Implement the next small, verifiable ATM increment. Codex remains the independent reviewer. ChatGPT coordinates and verifies; the user is the owner and final decision-maker.

## Accepted baseline and branch
- Repository: `2255845/atm`
- Accepted Step 2 implementation baseline: `7ec28ed5350355cc4b348606feaf2a50edb73ae6` (R61 Codex verdict: ACCEPT).
- Create/use feature branch: `prototype/step3-real-cli`, created directly from that exact baseline.
- Local clone expected at `D:\\gh\\projects\\ATM`. Inspect its current state first. Do not overwrite, reset, clean, stash, or otherwise disturb uncommitted user work. If the local clone is not at the expected repository/baseline or is dirty in a way that makes the task unsafe, stop and report.
- Do not use the report-only R60 commit as the code baseline. Do not merge this branch.

## Goal
Prepare the first real-agent integration increment for Claude Code and OpenAI Codex CLI while retaining the existing emulator workflow. The architecture must support real CLI adapters behind the same controlled task lifecycle, but real execution must remain explicitly gated and isolated.

This task is **implementation and safe local discovery only**. Do not launch a real Claude Code or Codex task in this run. A separate explicit owner approval is required for the first real-agent execution after the implementation has been reviewed.

## Required work

### 1. Inspect before changing
- Read the current Step 1 core, Step 2 controller/GUI, README, tests, and current task/quota/event contracts.
- Inspect the Windows environment for already-installed Claude Code and Codex CLI using non-invasive version/help/path discovery only.
- Do not print, read, copy, log, or commit credentials, API keys, tokens, auth files, environment secret values, or account data. It is acceptable to report only whether each CLI appears installed and its version/availability.
- Do not install anything or change PATH, shell profiles, registry, Windows settings, WSL, Python, packages, or authentication.
- If a CLI is absent or cannot be checked safely, record it as unavailable/unknown; do not guess.

### 2. Define a narrow adapter contract
- Add a small provider-neutral adapter interface for: capability/status discovery, constructing a task invocation, starting a process only when explicitly authorized by a caller, collecting stdout/stderr/exit status safely, cancellation/termination, and normalizing outcomes into ATM's existing task result/error/pause model.
- Keep provider-specific behavior in separate Claude Code and Codex CLI adapters. Do not assume their command-line flags, output formats, session semantics, or quota visibility are identical.
- Keep emulator adapters intact and usable. Do not replace them or silently route emulator tasks to real CLIs.
- Do not redesign Step 1 state machine, database schema, event semantics, or quota policy. If the current contract cannot safely represent a required real-process state, stop and document the smallest necessary design decision rather than changing core semantics unilaterally.
- Do not claim that a CLI exposes quota/reset data unless it is actually and safely available. Unknown remains unknown.

### 3. Hard safety gates
- Real-agent execution is disabled by default and must be impossible through ordinary GUI dispatch unless every required gate is satisfied.
- Require an explicit, per-launch owner authorization for each real CLI process. No blanket remembered consent, auto-run, unattended launch, queued auto-dispatch, retry launch, or automatic fallback.
- UNKNOWN, unavailable, stale, or suspected quota state blocks launch by default. If policy permits an owner override, it must be a distinct explicit per-launch decision and must be logged as such; never fabricate quota values or reset times.
- Confirmed exhaustion must stop further launches for that agent, persist a safe paused state, identify the agent and limit type, and show a reset countdown only when a reliable reset instant is known. Otherwise say reset time is unknown.
- No automatic one-agent fallback when the other agent is unavailable/exhausted. One-agent operation requires direct owner authorization for that specific launch.
- Never run Claude and Codex concurrently in this increment. One real process at a time.
- A task must execute only inside a dedicated disposable synthetic sandbox created for ATM tests. No production/customer data, personal files, `_AI_TEAM`, sibling projects, or arbitrary user-selected directories.
- Resolve and verify the sandbox path before process start; reject path traversal, symlinks/reparse-point escapes, and any working directory outside the designated sandbox.
- Limit the process environment to a safe allowlist. Do not dump inherited environment variables. Do not expose credentials in logs, GUI, reports, exception text, or test output. Do not attempt to extract or copy credentials from installed CLI stores.
- Do not let an agent modify ATM's own source tree, Git metadata, or the user's main local clone during this step.

### 4. Process lifecycle and failure handling
- Design for timeouts, user cancellation, process crash, malformed/partial output, encoding problems, and ATM restart.
- Do not mark an interrupted or ambiguous run as successful. Persist enough state for safe recovery; after restart, require explicit owner review before any retry.
- Avoid shell=True and command-string interpolation. Use argument arrays and explicit working directories.
- Capture output with bounded memory/disk use; redact likely secret material before persistence, and prefer not to persist raw output unless needed.
- Ensure cancellation terminates the child process safely and does not accidentally terminate unrelated processes.
- Do not implement speculative quota scraping, undocumented endpoints, browser automation, or account scraping.

### 5. GUI and tests
- Make only the smallest GUI changes needed to make SIMULATION vs REAL mode unmistakable and to prevent accidental real dispatch.
- The persistent simulation banner must remain truthful while real execution is disabled. Never imply that a real agent is connected merely because a CLI is installed.
- Provide a clear blocked state when a real CLI is unavailable, quota is unknown, the sandbox is invalid, or owner authorization is missing.
- Add deterministic tests with fake executable/process fixtures. Tests must not require real accounts, network access, credentials, or live CLI launches.
- Test default-deny behavior, per-launch authorization, unknown/exhausted quota, no fallback, path containment, environment allowlisting, output limits/redaction, cancellation, timeout/crash, malformed output, restart recovery, and emulator regression.
- Run the full existing test suite on installed Python versions (3.14 and 3.15 if available), plus focused adapter tests. Do not install missing Python versions or packages.
- A CLI presence/version check is not a real-agent execution test. State this distinction clearly.

## Explicitly out of scope
- No real Claude/Codex task launch in this implementation run.
- No package installation, dependency addition, external service/API integration, network calls, credentials/auth changes, or quota scraping.
- No Stage 0A, production projects, customer data, `_AI_TEAM`, sibling directories, or arbitrary workspace access.
- No schema migration, Step 1 state-machine changes, or broad refactoring.
- No merge, pull request, Step 4, or work beyond this scope.
- Do not create additional architecture documents unless needed to explain a concrete implementation limitation.

## Git and reporting
- Work only on `prototype/step3-real-cli`.
- Keep changes focused under `prototype/`; add an English report at `prototype/step3-real-cli/r62.md` (or `r62.md` at repository root only if the existing report convention requires it).
- Commit implementation separately from the report. Push both commits to the feature branch.
- Report exact base, branch, implementation commit, report commit, changed files, commands/tests and results, installed CLI presence/version (no secrets), safety gates implemented, limitations, and anything not tested.
- Stop after publishing the report. Do not merge and do not start a real CLI task.
- If a safety prerequisite is unclear or cannot be satisfied, stop and report rather than weakening a gate.
