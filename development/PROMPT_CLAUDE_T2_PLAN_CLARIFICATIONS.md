# ATM — T2 Plan Clarifications (Owner-approved instruction)

**Applies to:** T2 planning only  
**Repository:** `2255845/atm`  
**Branch:** `development/autonomous-atm-platform-t2`  
**Related plan:** `development/AUTONOMOUS_PLATFORM_T2_PLAN.md`

The owner has authorized the following clarifications. Claude must update the existing T2 plan to incorporate them, publish the revised plan on the same authorized T2 branch, and then stop for owner approval. **This instruction does not authorize implementation changes.**

## 1. SQLite sidecar protection (R1-05)

When evaluating an existing empty database path, check for all SQLite sidecar files:
- `<database>-journal`
- `<database>-wal`
- `<database>-shm`

If any sidecar exists, do not initialize, overwrite, delete, rename, or otherwise alter the database or sidecar files automatically. Explain the risk and require the owner to handle/review the files. Tests must cover each sidecar independently and verify byte-for-byte that all existing files remain unchanged after refusal. Do not imply that the presence of a sidecar proves recoverable data exists; describe it as a reason to preserve the files and stop automatic initialization.

## 2. Windows/Python environment constraints

Do not install Python 3.14/3.15, packages, runtimes, or other software, and do not modify system or environment configuration. First check whether the required interpreters and Windows GUI environment are already available. Run only what is already available and permitted. If Python 3.14/3.15 or a Windows GUI environment is unavailable, record the exact limitation in the plan/report and do not substitute an unverified environment or claim the check was completed.

The declared minimum remains Python 3.11+. Do not raise it.

## 3. Event sequence validation (R1-04)

Before specifying sequence-number validation, inspect the actual schema, constraints, insertion logic, and existing data model. Determine whether event identifiers are global database IDs, per-task sequence numbers, or another representation. Do not require per-task contiguous numbering if the schema uses globally allocated IDs or otherwise does not guarantee that property.

Define integrity checks against the actual data model and legitimate application behavior. Tests must include valid histories for multiple tasks created/interleaved in different orders, as well as corruption cases. Explain precisely which invariant is checked and why it is valid. Do not alter the schema or historical data merely to make the proposed check easier.

## 4. R1-01 post-commit refresh failure

The regression tests must exercise the actual service/GUI boundary:
- the database write successfully commits;
- the subsequent UI refresh/read fails;
- the user-visible result clearly says the operation was saved but the screen could not be refreshed;
- retrying or repeating the relevant UI action does not create a duplicate;
- exactly one persisted record/event exists for the single intended operation.

Do not rely solely on a test that clears input fields and then clicks an empty form. Test the committed-write/failed-refresh path directly, including the actual state and message presented to the user. Keep persistence errors distinct from refresh errors.

## 5. Required next action and permissions

Claude must:
1. Read this clarification and the canonical root `README.md` plus owner-decision rules.
2. Update `development/AUTONOMOUS_PLATFORM_T2_PLAN.md` to address all four sections above.
3. Publish the revised plan on `development/autonomous-atm-platform-t2`.
4. Stop and wait for explicit owner approval before modifying implementation code, tests, or other project documentation.

The owner explicitly authorizes Claude and Codex to use `git` and GitHub CLI (`gh`) within their assigned ATM task scopes. This is permission to use those tools, not blanket permission for arbitrary repository changes. The existing task-specific commit/push permissions and branch restrictions remain unchanged. No force-push, PR, merge, deploy, package installation, system change, or work outside the assigned scope is authorized.

All agent deliverables, plans, blockers, and reports must be published as GitHub files. Agents must not paste work reports or progress summaries into the owner's chat. Their chat response must contain only:

`ГОТОВО`

and the direct GitHub URL to the published artifact. If publication is blocked, they must state only that publication is blocked and the concrete reason. The owner communicates about the work with ChatGPT; ChatGPT retrieves and analyses GitHub artifacts and reports conclusions to the owner.

**No implementation work is authorized by this clarification.**
