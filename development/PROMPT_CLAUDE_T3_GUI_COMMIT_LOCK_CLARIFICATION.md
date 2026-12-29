# T3 plan clarification: keep the post-COMMIT retry lock until refresh completes

**Owner authorization:** The owner authorized publishing this clarification and asking Claude to revise the existing T3 plan only. This does not authorize implementation, test changes, application documentation changes, Codex R3, pull requests, merge, or deployment.

## Repository and scope

- Repository: `2255845/atm`
- Branch: `development/autonomous-atm-platform-t3`
- Existing plan: `development/AUTONOMOUS_PLATFORM_T3_PLAN.md`
- Current plan blob SHA at publication: `2b9f935682bb9b2d764e0699a9c2c63525ee901b`
- Task: clarify T3-03 only.
- Read the root `README.md`, owner decisions, original T3 assignment, both prior T3 clarifications, and the current plan before editing.
- Verify branch ancestry and current HEAD before writing. Do not reset, rebase, force-push, or rewrite history.

## Required correction

The current T3 plan contains a direct contradiction in section 6:

1. It says the post-COMMIT operation lock is removed only after the entire refresh/redraw succeeds.
2. It then says the lock is currently removed at the beginning of redraw.

These cannot both be true. The second behavior defeats the stated protection: if redraw fails after the lock is released, the user may be able to repeat an operation that has already committed.

Revise section 6 so that one unambiguous invariant governs every mutating UI action:

- Once the storage operation has returned successfully (COMMIT completed), immediately retain its committed result/identity and enter a locked, post-COMMIT UI state before attempting any fallible widget operation.
- Keep all controls capable of repeating or initiating a conflicting mutation disabled/guarded while in that state.
- The lock must remain active through the entire refresh: loading the snapshot, rebuilding all relevant widgets, updating selection/details/history, and presenting the saved outcome.
- Release the lock only after every required refresh/render step has completed successfully and the UI is known to represent the committed database state.
- If any refresh, rendering, widget cleanup, notification, or other UI step fails, do not release the lock. Keep stale/partial UI invalidated, preserve the committed result identity, and provide the recovery path. The user must be able to invoke a safe refresh/recovery action, but not repeat the committed mutation.
- A failed refresh attempt must not itself clear the lock. Only a later fully successful refresh may clear it.
- Ensure callbacks cannot bypass the lock through keyboard shortcuts, double-clicks, re-entrant Tk callbacks, or alternate controls. Centralize the guard where appropriate rather than relying only on visual button disabling.
- The saved-result fallback (including the adjacent `-saved.txt` file) is notification/recovery evidence, not permission to unlock the UI. Failure to write the fallback must also leave the lock active; do not misreport the committed operation as failed.
- Apply the same invariant to project creation, task creation, assignment, simulation start/completion/failure, and manual interruption.

## Required plan additions

Update the plan's T3-03 implementation and test sections to specify deterministic fault-injection coverage for at least:

1. A successful COMMIT followed by a failure at the earliest UI cleanup step.
2. A successful COMMIT followed by a failure during list/detail/history rendering.
3. A successful COMMIT followed by a failure while showing the saved notification.
4. A failure writing the `-saved.txt` fallback.
5. A user/re-entrant callback attempting the same mutation while the post-COMMIT lock is active.
6. A failed recovery refresh followed by a successful recovery refresh.

For each case, assert all of the following where applicable:
- The original database mutation and its history event exist exactly once.
- The operation is reported as saved, never as unsaved/failed.
- Repeating the original action is blocked while the lock is active.
- No second task/event/project is created by a retry attempt.
- The lock remains active after every failed refresh/notification attempt.
- The lock is released only after a fully successful refresh.
- The UI does not present partial/stale state as valid.

Tests may use injected failures and fake widgets, but the plan/report must distinguish those deterministic tests from manual visual verification with a real Tk window.

## Deliverable and stop condition

- Update only the existing `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` on the existing T3 branch.
- Commit and push only that plan update to the T3 branch.
- Do not modify source code, tests, `app/README.md`, other application documentation, or historical T1/T2/R1/R2 reports.
- Do not start implementation or Codex R3.
- Do not create a PR, merge, deploy, install packages/runtimes, or change system/environment settings.
- Git and GitHub CLI (`git`, `gh`) are authorized only within this assigned scope and the existing owner rules. No force-push.
- After publishing, verify the plan URL, blob SHA, branch HEAD, ancestry, and changed-file list. Confirm no implementation files changed.
- The revised plan must continue to state that implementation is not authorized and that the owner's separate decision under section 1.1 is still required.
- Stop and wait for the owner/ChatGPT decision.

In chat, respond only with `ГОТОВО` and the direct GitHub URL to the revised plan. If publication is blocked, report only the concrete blocker.
