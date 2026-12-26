# PROMPT — Codex independent review of ATM prototype Step 2

You are the independent reviewer. Review only the Step 2 GUI implementation; do not modify source code, create fixes, merge branches, or start Step 3.

## Exact target
- Repository: `2255845/atm`
- Branch: `prototype/step2-ui`
- Implementation commit: `45db35819d8cd6c5a36549b12077870448b45ae5`
- Step 1 accepted baseline: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
- Executor report: `r52.md`
- Review the exact implementation commit above, not a moving branch head. The branch currently has a subsequent report-only commit; verify the implementation commit and report commit ancestry.

## Review scope
Inspect the complete diff from the exact baseline, all new/changed Step 2 files, relevant Step 1 core code, tests, and `r52.md`.

Assess:
1. **Scope and safety:** only `prototype/` implementation changes plus the permitted root report; no packages, subprocesses, network, real agents, provider APIs, credentials, Stage 0A, production data, or system changes. Confirm Step 1 core modules and semantics are unchanged.
2. **Database safety:** opening a file must never overwrite or initialize an unrelated existing file; failed open must preserve the currently open database; creating must refuse existing paths; errors and path handling must be safe.
3. **Task workflow:** create, list, inspect, dispatch, requeue, cancel; valid transition enforcement must remain in the core; UI state must not bypass or contradict the state machine; cancellation confirmation must default to No.
4. **Quota safety:** explicitly simulated only; no live telemetry implication; all four states; unknown blocks; no automatic requeue, dispatch, or fallback; reset time must not itself authorize dispatch; reliable countdown only when explicitly supplied and marked reliable; quota loss on restart/database switch is clearly communicated.
5. **Correctness and resilience:** selection refresh, stale selection, action errors, database switching, window close, malformed user input, Tk callback errors, and UI/controller separation. Look for hangs or accidental data loss.
6. **Tests and docs:** test quality and gaps, Python compatibility, README accuracy, GUI import must not open a window. Verify report claims against code; distinguish what was independently reproduced from what was only reported.

## Runtime verification
Use a disposable checkout of the exact implementation commit. Do not disturb the user's working copy. Do not install or update anything. Run the full standard-library test suite on already-installed Python 3.14 and 3.15 if available, with exact commands and counts. If no display is available, state that GUI tests requiring a display were skipped; do not claim a live GUI test. A visible GUI smoke test is optional only if a display is already available and can be used without changing system settings. Never launch real agents.

## Required output
Publish `r53.md` in the repository root on a separate review branch based on the current `main` (do not change main). Report:
- exact reviewed implementation SHA and report SHA;
- verdict: ACCEPT / ACCEPT WITH CONDITIONS / REJECT PENDING FIXES;
- findings ordered by severity, with file and line references, concrete impact, and minimum required fix;
- scope/safety assessment;
- exact test commands, interpreter versions, pass/fail/skip counts, and whether execution was independently reproduced;
- GUI smoke-test status and limitations;
- explicit statement that Step 3 was not started and no source files were changed.

Do not create a PR, merge, edit source, or begin remediation. Do not access `_AI_TEAM` or sibling directories. Do not change Windows, WSL, PATH, registry, security settings, or install software. If the exact commit cannot be verified or a safe disposable checkout cannot be made, stop and report that limitation rather than guessing.
