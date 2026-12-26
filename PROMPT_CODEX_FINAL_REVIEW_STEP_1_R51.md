# Codex — Final independent review R51: ATM prototype Step 1

**Repository:** 2255845/atm  
**Review branch:** `prototype/step1-r47-fixes`  
**Exact branch HEAD to review:** `595cb37bb2cecd255756bede01c03f53e4bfd1ca`  
**Implementation commit:** `3951e448875d37ac5f3da6913f29acf9770fb328`  
**Implementation baseline:** `5a70b63054cde581b39daa949caa7459efe12d96`  
**Reports:** `r47.md`, `r48.md`, `r49.md`, `r50.md`  
**Final report:** `r51.md` (English), published on `main`.

## Purpose and finality

This is the **final independent review of ATM prototype Step 1**. R50 was the last permitted implementation correction. Do not request or perform another correction cycle. If a material blocker remains, report it clearly to the owner; no R52 or additional work is authorized.

Review the exact branch HEAD above, not a moving branch or a later revision. Verify that it has the stated implementation commit as parent and that the report commit only adds `r50.md`.

## Required review

1. Inspect the complete diff from the R50 baseline through exact branch HEAD, all changed files, and the complete relevant Step 1 implementation and tests.
2. Reassess every R47 finding (47-01 through 47-07) and R49 finding 49-01 against the actual code. Do not accept prior dispositions or Claude's report as proof.
3. For 49-01, independently reason through:
   - UTC normalization of observation and reset instants;
   - future/older/equal-instant ordering and equal-instant block precedence;
   - the shared fold-aware timezone regression;
   - stale AVAILABLE rejection, retained exhaustion, paused dispatch, and zero emulator calls;
   - reset countdown across the repeated hour and after reset expiry;
   - rejection of naive datetimes, including edge cases where reset data is absent or unreliable.
4. Look for regressions introduced by R50 and any remaining correctness, persistence, lifecycle, quota-safety, or test-quality blockers in Step 1.
5. Check documentation and owner policy: unknown/unavailable quota for a real agent requires a warning and a separate explicit owner approval for every launch; without approval, block; no automatic fallback. Step 1 must continue to block unknown quota.
6. Confirm exact scope: implementation commit should change only the two R50 prototype files; report commit should add only `r50.md`. Confirm no merge to `main` and no Step 2 work.

## Runtime verification

- Do not use or alter the owner's local working copy `D:\\gh\\projects\\ATM`.
- Do not access `D:\\gh\\projects\\_AI_TEAM` or any sibling directory under `D:\\gh\\projects`.
- Do not install packages, change system settings, use real agents/provider APIs, access credentials, run Stage 0A, or touch real projects/data.
- Run the standard-library unittest suite only if an exact disposable checkout is already available in your own isolated review environment without touching the owner's machine or protected paths. Do not create a checkout on the owner's machine.
- If safe runtime verification is unavailable, do not claim tests were run. State explicitly that R50's 40-test results are executor-reported and were not independently reproduced. Static review must still be completed.

## Verdict

Choose exactly one:
- **ACCEPT** — no material blocker; exact code and regression tests adequately resolve all reviewed findings. State any non-blocking limitations.
- **ACCEPT WITH CONDITIONS** — no known code blocker, but a specific verification limitation remains (for example, tests could not be independently run). State the precise condition and what it does or does not prevent.
- **REJECT PENDING FIXES** — at least one material correctness/safety blocker remains. Identify exact file/line, reproducible scenario, impact, and minimum required action. Do not prepare a fix prompt or perform another cycle.

Do not lower the verdict merely for cosmetic preferences. Do not call Step 1 accepted if a material quota-safety defect remains. Do not authorize Step 2; that decision belongs to the owner.

## Report and boundaries

Publish only `r51.md` on `main`, following the repository's standing numbered-report practice. Do not change implementation files, feature branch, other reports, architecture documents, README, or document register. The report must include:
- exact reviewed branch HEAD and implementation SHA;
- baseline and complete changed-file scope;
- verdict and concise rationale;
- disposition of each R47 finding and R49 finding 49-01;
- evidence with exact file paths and line references;
- runtime verification status, exact commands/results if actually run, or explicit reason not run;
- residual limitations and risks;
- confirmation that no implementation, local working copy, protected directory, system setting, real agent, Stage 0A, or Step 2 was changed or used.

After publishing `r51.md`, stop. Do not merge the feature branch, start Step 2, or initiate any further review/fix cycle.
