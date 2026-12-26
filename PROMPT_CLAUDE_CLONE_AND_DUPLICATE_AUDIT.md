# Claude Task: Clone ATM and Audit Duplicate Documents

## Owner authorization
The owner explicitly authorizes cloning the ATM GitHub repository into:
`D:\gh\projects\ATM`

The owner also wants redundant documents in:
`D:\gh\projects\_AI_TEAM`
identified for cleanup. The owner's standing instruction is that all numbered reports are published to the ATM GitHub repository. Follow that instruction.

## Part A — Clone only
1. Inspect whether `D:\gh\projects\ATM` already exists.
   - If it does not exist, clone `https://github.com/2255845/atm.git` into that exact path.
   - If it exists and is non-empty, DO NOT overwrite, reset, clean, or otherwise alter it. Stop Part A and report the conflict.
2. Confirm the resulting path, branch, HEAD commit, remote URL, and working-tree status.
3. Do not run the ATM application or its tests.

## Part B — Read-only duplicate audit
1. Inspect files directly inside `D:\gh\projects\_AI_TEAM` and relevant subfolders, without broad disk scanning.
2. Compare candidate documents against the cloned repository's documents.
3. Classify each candidate as:
   - Exact duplicate (byte-identical or matching cryptographic hash);
   - Content duplicate (same substantive content, formatting/metadata differs);
   - Related but not duplicate;
   - Unique / not found in repository.
4. For every candidate, report both paths and the evidence for the classification.
5. Do not delete, move, rename, modify, or overwrite anything in `_AI_TEAM` or the repository. This task is inventory and comparison only. The owner will decide what to delete after reviewing the list.

## Strict boundaries
- No software/package installation or updates.
- No Windows, WSL, PATH, registry, security, or environment changes.
- No real Claude/Codex CLI integration, no agent execution through ATM, no Stage 0A, no Step 2.
- Do not run the prototype, tests, builds, or demos.
- Do not access unrelated projects or user data.
- Do not perform Git operations other than the initial clone and read-only status/log inspection. No fetch/pull after clone, checkout, switch, reset, clean, commit, push, or branch creation.
- Do not change any files except those created by the authorized initial clone.
- If any unexpected condition appears, stop and report rather than improvising.

## Report
Create a concise English report at the repository root named `r45.md` and publish it to GitHub in a separate commit, following the owner's standing instruction that all reports go to GitHub. Include:
- clone result and verified repository state;
- duplicate-audit table with paths, classification, and evidence;
- any conflict or deviation;
- explicit statement that no files in `_AI_TEAM` were deleted or changed;
- confirmation that no code, tests, builds, or real agents were run.

Do not begin any further work after publishing the report.
