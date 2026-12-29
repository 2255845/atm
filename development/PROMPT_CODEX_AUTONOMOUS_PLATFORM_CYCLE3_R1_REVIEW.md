# OpenAI Codex — ATM Cycle 3 R1 Independent Review (staged assignment)

## Assignment
This is **one** independent Codex review R1 for Cycle 3, divided into three small sequential reading/review stages to keep each technical scope focused. It counts as one R1 review, not three separate reviews. Complete all stages in the same review workflow and publish exactly one consolidated report.

Review only. Do not modify source code, tests, T1 report, or other existing files.

## Exact target and immutable baseline
- Repository: `2255845/atm`
- Implementation branch: `development/autonomous-atm-cycle3-t1`
- Implementation commit to review: `73406b2d81fae7aae478b33d3884ca44431ae998`
- Expected baseline: `1244b2b1457f0b0612eb329e4edf19f1770d077d`
- T1 report commit: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- T1 report: `development/AUTONOMOUS_PLATFORM_CYCLE3_T1_REPORT.md`

Review the exact committed implementation tree at the implementation SHA, not an unpinned moving branch. Confirm ancestry and verify the report commit contains only the report. If the branch moved unexpectedly or the exact target cannot be established, stop and report the concrete blocker.

## Required governance reading
Read root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, the Claude Cycle 3 T1 implementation prompt, Cycle 2 T3 plan/clarifications/report, Cycle 2 R2 review report, Cycle 3 T1 report, and all changed implementation/test files. Do not read or use the prohibited `_AI_TEAM` directory.

## Sequential review stages
Read and complete these in order. Keep a single consolidated findings ledger; do not publish intermediate verdicts or separate review reports.

1. `development/PROMPT_CODEX_CYCLE3_R1_A_OPERATIONS.md` — R2-01 operation lifecycle, transactions, ambiguous COMMIT, rollback, restart/retry/concurrency.
2. `development/PROMPT_CODEX_CYCLE3_R1_B_PRESENTER_RECEIPT.md` — R2-02/R2-03 Presenter, receipts, rendering, acknowledgement, GUI locking.
3. `development/PROMPT_CODEX_CYCLE3_R1_C_SQLITE_MIGRATION_TESTS.md` — R2-05/R2-06/R2-07/R2-09 schema v3, legacy writers, migrations, UTF-8, docs, scope, tests, NTFS gates, final report requirements.

If context or execution limits require pausing, preserve the findings ledger and exact reviewed SHA; do not issue a partial verdict. Resume the next unfinished stage without repeating completed work unless verification requires it.

## Global constraints
- Independent review: Claude's report and test claims are assertions to verify, not proof.
- Use only synthetic databases and project test fixtures. Never touch real user DBs or personal files.
- Do not elevate, enable Developer Mode, change ACLs, change system settings, install dependencies, or use permission workarounds.
- Do not add dependencies or invoke subprocess/provider/network/credential/billing/scheduler/in-app Git/GitHub/deployment behavior in the application.
- Do not claim a receipt proves a human saw/read/understood text.
- Apply severity Critical / High / Medium / Low and verdict vocabulary APPROVED / APPROVED WITH NOTES / CHANGES REQUIRED / REJECTED. APPROVED WITH NOTES is invalid while an owner-decision item remains unresolved. Four NTFS symlink cases are an explicit open gate unless actually run and passed under already-authorized permissions.
- Separate verified facts, reproduced results, report claims, and unknowns. Do not count skips as passes.

## Final publication
Create exactly one consolidated report:
`development/CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md`

The report must satisfy all requirements in stage C and assess every item in stages A/B/C. Include exact reviewed SHA, findings with file/line evidence, overall verdict/severity, test commands and environment versions, full-vs-partial runs, all four NTFS symlink statuses, default-TEMP junction failure classification, unverified claims, residual risks, and accuracy of Claude's T1 report.

Codex may commit and push **only this new review report** to `development/autonomous-atm-cycle3-t1`, provided branch ancestry still satisfies the exact-target safety rule above and the branch has not moved unexpectedly. Git/gh commit and push within this task are authorized. Do not rewrite history. If unsafe, stop.

No source fixes, no test edits, no PR, merge, release, deploy, or T2. After publishing the report, stop.

## Final response
Reply only `ГОТОВО` plus a direct GitHub link to the consolidated report. If blocked, reply only with the concrete blocker and why it prevents completion.
