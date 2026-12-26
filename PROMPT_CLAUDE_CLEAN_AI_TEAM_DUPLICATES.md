# PROMPT — Safe duplicate cleanup in _AI_TEAM

## Objective
Remove redundant ATM project documents from `D:\gh\projects\_AI_TEAM` only. The owner explicitly authorized deletion of exact duplicates, including inside `_backup`, provided this does not impair ATM work.

## Absolute scope boundary
- The ONLY directory that may be modified is `D:\gh\projects\_AI_TEAM` and its descendants.
- Do not modify, rename, move, delete, or create anything elsewhere under `D:\gh\projects`.
- In particular, preserve `D:\gh\projects\ATM` completely. Do not fetch, pull, checkout, reset, clean, commit, or push.
- Do not modify the GitHub repository.
- Do not install software, change Windows/WSL/Git/Python settings, run ATM, or run tests.

## What may be deleted
Use the R45 duplicate-audit classifications as a starting point, but independently revalidate every deletion candidate against the current local ATM clone and the actual files.

A candidate is deletable only if:
1. Its bytes are an exact match (SHA-256 and byte-for-byte verification) to a tracked file in the local ATM repository at its current checked-out commit; AND
2. It is not one of the protected files listed below; AND
3. The file is not the only local copy of any content needed for the ongoing local ATM working setup. If this cannot be established confidently, KEEP it.

This rule applies throughout _AI_TEAM, including _backup. Do NOT delete files merely because their names match, because they are older/related versions, or because their contents are similar.

Preserve all:
- unique files and materials;
- older or alternative editions not byte-identical to a currently tracked ATM file;
- files found only in Git history but not currently tracked;
- unknown, unreadable, ambiguous, or unverified files;
- directory structure and all empty folders unless their removal is explicitly necessary (do not remove folders in this task).

## Protected files — never delete
- `README.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`

If any protected file appears in multiple locations, do not delete any copy in this task.

## Mandatory procedure
1. Confirm the exact target path is `D:\gh\projects\_AI_TEAM`; abort if it is missing or resolves elsewhere.
2. Confirm the local ATM clone exists and identify its current HEAD. Read only; do not synchronize it.
3. Rebuild/revalidate the duplicate inventory using SHA-256 plus byte-for-byte comparison. Do not trust filenames or the R45 counts alone.
4. Before deleting anything, create a complete deletion manifest in memory or a temporary report file INSIDE `D:\gh\projects\_AI_TEAM`. The manifest must include each candidate path, its matching ATM repository path, both hashes, and the reason it is safe to delete.
5. Apply the rules above. If the manifest reveals uncertainty, preserve the affected file.
6. Delete only verified candidates. Do not use broad wildcard deletion or recursive directory deletion.
7. Verify every deleted candidate is gone, every retained candidate/unique file remains, protected files remain, and the local ATM clone is unchanged.
8. Recalculate file counts and SHA-256 inventory for _AI_TEAM; report deleted, retained, skipped/ambiguous counts. Report any errors.

## Reporting
- Publish a concise English report as `r46.md` in the root of the ATM GitHub repository, following the owner's standing instruction that numbered reports are published there.
- The report must clearly state that the only modified local tree was `D:\gh\projects\_AI_TEAM`, list the exact deletion totals and verification results, and disclose any deviations.
- Do not include sensitive local data or unrelated file contents.
- Do not perform any follow-up cleanup after publishing the report.

## Stop conditions
Stop without deleting anything if:
- the target path is not exactly `D:\gh\projects\_AI_TEAM`;
- the local ATM clone cannot be read or its reference state is unclear;
- a candidate cannot be proven byte-identical;
- any action would affect a path outside _AI_TEAM;
- the cleanup could remove the only usable local copy of material needed for the active ATM work.

The owner's instruction is to clean exact duplicates safely, not to maximize the deletion count. When in doubt, keep the file.
