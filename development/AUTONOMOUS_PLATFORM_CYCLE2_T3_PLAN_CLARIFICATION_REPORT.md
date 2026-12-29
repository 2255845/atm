# ATM autonomous platform, cycle 2, T3: report on the clarification

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md` (on `main`). Date: 2026-12-29.
Status: **clarification ready for review. Nothing is implemented. No claim that ATM is ready for release.**

Document: [`AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md`](https://github.com/2255845/atm/blob/development/autonomous-atm-cycle2-t1/development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN_CLARIFICATION.md)

## 1. Result

| Point | Answer |
|---|---|
| R2-02 | The method in the plan was not sufficient: the caller supplied its own evidence. Now only the object that draws the report and reads it back can acknowledge it, once per store, with a receipt it made itself. The store checks the durable state again in the transaction. This prevents mistakes, not hostile code in the same process |
| R2-05 | The plan had a gap: an open window of the T2 build could go on writing. Proposed: format version 3, whose triggers need a function that no older build has |

The recommended way for R2-05 changes the statement of the plan that the file format stays the same. The clarification lists every place that it replaces. The plan itself was not edited.

## 2. Base

Branch `development/autonomous-atm-cycle2-t1`, start `ac2c63c9e4db49741ab126a12e28258c7f1c2b84`. It is the direct descendant of `58453cdd7be7aff4bcd586664c6ec744567182f8` and contains the plan and its report. Clean tree, equal to the remote.

## 3. What was executed

No application test was run. One script outside the repository ran on Linux ext4 with Python 3.11.18 and 3.13.18, with the same results on both. It used the original code of the old builds in separate processes, synthetic databases, and a stand-in for the new version.

- Format unchanged: the open T2 process wrote a project, a task, an assignment and a start.
- Version 3: it wrote nothing, whether the new version was idle, had an open intent, was in the middle of a write, or later. The file stayed byte for byte the same. With its own version checks switched off, the database refused it.
- The three builds of cycle 1 were refused as well.

Not tried: Windows, real windows of old builds, a real migration function. The clarification marks these as assumptions and gives a test for each.

## 4. Decisions of the owner

- **D-4 (new):** may the format become version 3, with consent and a verified backup? Recommended: yes. Otherwise closing old windows is an open restriction that ATM cannot enforce.
- D-2 (where the four Windows link cases may run) and D-3 (implementation) are still open. The four cases are NOT RUN and the gate stays open.

## 5. Confirmation

Only the clarification and this report were added. No source, test, schema, migration, README, governance document or earlier report was changed. No user database, network or provider call by ATM, or agent run. No pull request, merge, deployment, new branch, force push, installation or system change. Codex was not started.
