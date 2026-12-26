# Codex — Independent Review R49: ATM Prototype Step 1 R48 Fixes

**Repository:** 2255845/atm  
**Exact implementation branch:** `prototype/step1-r47-fixes`  
**Exact branch HEAD to review:** `5a70b63054cde581b39daa949caa7459efe12d96`  
**Implementation commit:** `ef0b047bc5734a8a4967d50facfb1abf7a22c6a7`  
**Previous review:** `r47.md`, findings 47-01 through 47-08  
**Executor report:** `r48.md`  
**Your report:** `r49.md` on `main`

## Objective

Independently determine whether R48 actually resolves the R47 findings and whether Step 1 now meets its original acceptance criteria. Do not rely on Claude's R48 claims. Review the exact commit above, not a moving branch name or current `main`.

## Review scope

1. Read the original Step 1 prompt, the complete prototype at the exact target revision, R47, R48, and the complete diff from R47's reviewed implementation commit `cda14016cce3864569b22f2703d738eccf94daf8` (if this SHA is not found, use the exact R47 reviewed SHA `cda14016cce3864569b22f2703d738eccf94aaa7`).
2. Review each finding independently:
   - 47-01: no fabricated completion; run identity, stale/interrupted/reopened runs, multiple Store connections, transaction failures.
   - 47-02: runtime validation of malformed outcomes, exception handling, SQLite-unrepresentable text, KeyboardInterrupt semantics.
   - 47-03: quota is checked and recorded before emulator lookup; missing emulator is distinct; no fallback; zero emulator calls on every blocked path.
   - 47-04: task pause reason and event metadata cannot disagree.
   - 47-05: strict type validation, observation ordering, equal-time rules, future timestamps, reset countdown and expiry behavior.
   - 47-06: owner policy accurately documented; no accidental authorization for real agents.
   - 47-07: independent transition matrix, both emulators' success/failure, blocked-call counts, accurate audit-hook claims.
3. Inspect the new tests for meaningful assertions, false positives, test isolation, and whether they genuinely fail when the original defect is reintroduced. Treat the reported 16 mutation checks as claims until independently evidenced.
4. Check for regressions in persistence, task lifecycle, quota handling, event journal, and demo behavior. Check the report's changed-file list against the actual commit diff.
5. Pay particular attention to acknowledged limitations: underscore methods are a convention rather than a security boundary; failure during final persistence can leave a task running; quota observations remain in-memory and are checked before dispatch only. Decide whether any is a Step 1 blocker or a clearly documented limitation for this educational prototype.

## Runtime verification

- If you already have a safe, exact checkout of the target revision in a disposable location outside protected project folders, you may run the standard-library test suite and focused tests read-only. Tests may use temporary files/databases.
- Do not modify the user's working copy, `D:\\gh\\projects\\ATM`, `D:\\gh\\projects\\_AI_TEAM`, or any other folder under `D:\\gh\\projects`.
- Do not fetch/pull/checkout/switch/reset/clean in the user's working copy. Do not create a new persistent clone. If no safe exact checkout is available, perform static review and clearly state that runtime verification was not performed. Do not claim tests passed based only on R48.
- No package installation, no system/WSL/PATH/registry/security changes, no real agents, no provider APIs, no Stage 0A, no real projects or production data.

## Verdict

Use exactly one:
- **ACCEPT** — Step 1 meets acceptance criteria; no unresolved Critical/High issues and no material Medium issue.
- **ACCEPT WITH CONDITIONS** — no Critical/High issue; only bounded, documented non-blocking issues remain.
- **REJECT PENDING FIXES** — any Critical/High issue or a material Medium issue prevents acceptance.

Classify findings as Critical / High / Medium / Low / Informational. For every finding, provide exact file/line evidence, impact, reproducible reasoning, and minimum corrective action. Do not invent findings to fill a quota. Distinguish confirmed defects from risks and unverified assumptions.

## Reporting and stopping

- Publish only `r49.md` at the repository root on `main`, following the standing owner instruction to publish numbered reports. Do not modify implementation files or the R48 branch.
- Include exact target SHA, verdict, per-finding disposition (fixed / partially fixed / not fixed / not applicable), runtime verification status and commands if actually run, test evidence, residual limitations, and a concise recommendation.
- Do not start Step 2, do not implement fixes, do not merge branches, and do not launch another review.
- Stop after publishing the report.

**Cycle limit:** This is the independent review iteration for R48. The project owner has capped this Step 1 closeout at R48 implementation → R49 review → at most one corrective implementation (R50) → one final review (R51). Do not recommend open-ended review cycles. If R49 finds no blocking issue, recommend closing Step 1. If it finds blockers, identify only the minimum changes required for the single remaining correction window.
