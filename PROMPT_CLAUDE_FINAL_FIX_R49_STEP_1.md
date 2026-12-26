# Claude — Final bounded correction R50: timezone-safe quota ordering

**Repository:** 2255845/atm  
**Working copy:** `D:\gh\projects\ATM`  
**Branch:** `prototype/step1-r47-fixes`  
**Exact starting HEAD:** `5a70b63054cde581b39daa949caa7459efe12d96`  
**Review to address:** `r49.md`, finding 49-01 only  
**Output report:** `r50.md` (English)

## Objective

Make the smallest safe correction for R49 finding 49-01. This is the **only remaining implementation window** for Step 1. Do not broaden scope or start another cleanup/refactor.

R49 found that aware datetimes with the same non-UTC tzinfo can compare/subtract by wall-clock values across a daylight-saving fall-back. A stale AVAILABLE observation can therefore replace a newer exhaustion observation. Reset countdown arithmetic can also be wrong.

Canonical reproduction described in R49:
- one shared America/New_York tzinfo on 2025-11-02;
- CONFIRMED_EXHAUSTED at 01:10 fold=1 (06:10 UTC);
- stale AVAILABLE at 01:50 fold=0 (05:50 UTC);
- current comparison may accept the stale observation because wall-clock 01:50 > 01:10;
- reset countdown can incorrectly report zero rather than 20 minutes.

## Mandatory safe setup

1. Inspect the working copy before doing anything: exact path, branch, HEAD, status, remotes, and local commits.
2. Work only in `D:\gh\projects\ATM`. Never inspect, change, or access `D:\gh\projects\_AI_TEAM` or any sibling/other directory under `D:\gh\projects`.
3. If the directory is absent, dirty, on another branch, or has unexpected local commits/divergence, STOP and report. Do not reset, rebase, discard, stash, or overwrite anything.
4. Fetch origin and fast-forward this branch only if safe and only if needed. No force push or non-fast-forward operation.
5. Confirm the resulting HEAD is exactly the stated R49-reviewed commit before editing.
6. Commit and push only to `prototype/step1-r47-fixes`. Do not merge to main.
7. For commit identity use a one-command override only: name `2255845`, email `354637036+2255845@users.noreply.github.com`. Do not change persistent Git configuration. Stop if Git rejects this identity.

## Required correction

- Normalize all datetime instants to UTC before comparing quota observation order, checking future observations, or calculating reset countdowns.
- Apply this consistently in `Orchestrator.set_quota` and `Quota.recovery_text` (and any related helper that compares/subtracts aware datetimes).
- Preserve current semantics:
  - reject naive datetimes;
  - reject future observations;
  - reject genuinely older observations;
  - at equal instants, an existing block cannot be replaced by AVAILABLE/UNKNOWN;
  - a newer observation may replace an older one;
  - reset countdown is informational only;
  - reaching/passing reset never changes quota availability or authorizes dispatch.
- Do not change quota policy, state machine, database schema, agent behavior, or public scope.

## Regression tests

Add focused deterministic tests for:
1. The fall-back scenario above, using a single shared fold-aware tzinfo fixture. Prefer a small custom stdlib `tzinfo` test fixture so the test does not depend on installed timezone database files.
2. Confirm the stale AVAILABLE observation is rejected and the exhaustion observation remains held.
3. Confirm dispatch remains blocked and no emulator is called after the stale observation is rejected.
4. Confirm reset countdown uses elapsed UTC time and reports the correct remaining duration across the fold.
5. Confirm equal-instant blocking, ordinary UTC ordering, future rejection, and reset expiry behavior remain unchanged.

Tests must fail against the R48 implementation and pass after the correction. Do not weaken or delete existing tests.

## Verification

- Use only Python standard library and existing unittest suite.
- Run the full suite from `prototype` with the documented command, and record exact command, interpreter version, test count, and result.
- Run the focused new regression tests separately.
- If any test fails, fix only within this scope and rerun the full suite.
- Do not claim tests ran unless they actually ran. Record any environment limitation honestly.

## Strict boundaries

- Modify only the minimum necessary files under `prototype/` and add `r50.md` at repository root for the standing numbered-report instruction.
- No changes to architecture documents, root README, document register, other reports, or unrelated files.
- No packages, network calls from the prototype, real Claude/Codex CLI, provider APIs, credentials, subprocess integration, GUI, Stage 0A, real projects, or production data.
- Do not change Windows, WSL, PATH, registry, security settings, global Git config, or install/update software.
- Do not access or modify `_AI_TEAM` or any other sibling directory.
- Do not begin Step 2, merge the branch, start Codex review, or perform any follow-up action.

## Report and stop

Publish `r50.md` in the repository root on the same feature branch. Include:
- baseline and final commit SHAs;
- exact files changed;
- precise explanation of UTC normalization;
- regression scenario and assertions;
- exact Python versions, commands, test counts and results;
- confirmation of branch, clean/dirty status, and push result;
- confirmation that no prohibited paths, real agents, Stage 0A, or system settings were touched;
- any remaining limitation.

After pushing the branch and report, STOP. Do not prepare or run the R51 review yourself.

**Cycle cap:** R50 is the last permitted correction iteration. R51 is the final independent review. If R51 does not accept Step 1, stop and present the remaining issue to the owner; no R52 or additional cycle without a new explicit owner decision.
