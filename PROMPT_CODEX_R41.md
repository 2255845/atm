# PROMPT_CODEX_R41.md

You are Codex acting as ATM's independent, read-only reviewer. Review Claude Code's R40 correction of R39 finding 39-01 in repository `2255845/atm`, branch `main`.

## Objective

Decide whether R40 fully and unambiguously resolves finding 39-01. This is a narrow follow-up review, not a new architecture audit. Do not reopen R39 findings 39-02 through 39-05; they remain open and outside this task.

## Read-only scope

Read:
- `r39.md` — finding 39-01 and its required correction;
- `r40.md` — Claude's completion report;
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md` — especially §§19.3.1, 19.4, 19.6, 19.9 and every remaining VERDICT reference relevant to slot scope or lifecycle;
- `ATM_V0.3.11_IMPLEMENTATION_PLAN.md` — the sole Г-61 row;
- `AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md`, `ATM_DOCUMENT_REGISTER.md`, and `ATM_DOCUMENT_REGISTER.sha256`.

Inspect the R40 commit and its parent to verify the exact changed-file set and minimality. Check unchanged status claims from the report. Do not perform a broad review of unrelated architecture.

The sole permitted write is a new English-language report `r41.md` at repository root on `main`. Do not modify any other file.

## Review questions

1. Does §19.3.1 now define the VERDICT predecessor set precisely: all preceding inventory slots, including snapshot comparison, in order, excluding the verdict slot itself?
2. Does the lifecycle permit only backward references, with VERDICT written before its own QUIET/CLOSED/SEALED/BOUND/CONFIRMED records, and prohibit use until the verdict's own confirmation, closing registry row and fresh §19.6 check?
3. Does Г-61 test the same boundary and lifecycle without losing or altering any prior test case or expected outcome?
4. Search for any remaining conflicting or ambiguous wording. In particular, assess the sentence stating that “В verdict входят ссылки на все места” (near §19.3.1): does the new explicit predecessor rule clearly resolve its scope, or could “все места” still be read as requiring a self-reference? Also inspect relevant §19.9/Ц2 lifecycle wording. Do not demand unrelated editorial cleanup.
5. Verify the R40 changed-file list is exactly the six files authorized by the correction prompt; confirm no code, tests, README, approved v0.3.10, Stage 0A plan or unrelated files changed.
6. Check that the register entries and sidecar are internally consistent. Recompute exact UTF-8 SHA-256 values where feasible; distinguish content SHA-256 from Git blob SHA and mark anything not independently verified.

## Required report

Create only `r41.md`. Include:
- verdict: APPROVED / APPROVED WITH NOTES / CHANGES REQUIRED / REJECTED;
- concise conclusion on finding 39-01;
- any material finding with severity, exact location, evidence and consequence;
- explicit answer on the “all places” wording;
- checks performed and hash-verification limits;
- confirmation that findings 39-02 through 39-05 remain open and were not reviewed;
- unchanged approval boundaries: v0.3.10 remains active and approved; v0.3.11 remains an unapproved proposal; implementation plan remains unapproved/not started; Stage 0A remains closed/unauthorized; runtime properties remain NOT VERIFIED.

Do not run code, tests, builds, scripts, agents, WSL, bootstrap, K10/NK, or any runtime/environment operation. Do not access secrets, change settings, install packages, transfer project files, or modify any file except the new report. No commit of project code, merge, deploy, or authorization is permitted.

Do not claim runtime verification. Do not broaden the review to 39-02..39-05 or reopen settled matters without a direct material connection to 39-01.

After publishing `r41.md`, reply in chat only:
`ГОТОВО — R41`

If publication fails, report the concise factual blocker.
