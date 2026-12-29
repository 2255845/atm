# Claude Code Clarification — Cycle 2 T1 Plan (R3-03a / R3-03b)

## Assignment

Repository: `2255845/atm`

Review the current plan at:

- `development/AUTONOMOUS_PLATFORM_CYCLE2_T1_PLAN.md`
- Plan blob SHA: `5f57aaba48186a3579b9dc12597e8caa8e768ee6`

This is a **plan clarification only**. Do not implement code, edit tests, edit application documentation, or modify the existing plan. Do not create or switch branches unless needed for read-only inspection. Do not commit, push, create a PR, merge, or deploy. Publish one concise clarification document only if your available workflow explicitly permits publication; otherwise return the document content as an artifact in your normal task output. The owner has authorized Git and GitHub CLI use within this task's scope, but that does not expand the permissions above.

## Required analysis

The owner has selected FIX for both R3-03a and R3-03b. The current plan is promising, but implementation is not yet authorized. Resolve the following design questions and update the proposed plan in a separate clarification document.

### 1. R3-03a — uncertain COMMIT and process restart

The current plan keeps operation state `UNKNOWN` in memory. After a process crash/restart, that state disappears. A marker embedded in an event note does not by itself tell a restarted application which operation token it must search for.

Provide a concrete crash-recovery design, covering at least:

- crash before COMMIT;
- COMMIT succeeds but the process crashes before recording `SAVED`;
- COMMIT returns/raises an ambiguous error;
- crash after a simulation start is committed but before its outcome is committed;
- restart with one or more unresolved operations;
- multiple application windows and concurrent attempts.

Do not claim that an in-memory token, event-note marker, or best-effort UI message survives process restart.

Evaluate whether a durable operation-intent/idempotency record is needed and where it can be stored. Explicitly analyze atomicity: a record written in the same SQLite transaction as the mutation cannot independently record a pre-COMMIT intent; a record written separately has its own crash/durability window. Do not hand-wave this boundary.

Recommend the smallest design that gives a defensible guarantee. If the required guarantee cannot be achieved safely without a schema migration or a more substantial transaction redesign, say so and propose that design rather than preserving compatibility at the cost of a false safety claim.

Define precisely when a retry is safe. A user must not be offered an ordinary retry while the previous outcome could still be committed. Explain how the application resolves or keeps blocking an unresolved operation after restart. Cover project creation separately because it currently has no event marker; do not rely on title matching alone as an idempotency key.

### 2. R3-03b — exclusive fallback-file creation on Windows

The current plan proposes random names plus `open(path, "xb")`. Linux observations do not establish Windows NTFS behavior for symlinks, junctions, other reparse points, or path races.

Specify and verify a Windows-specific strategy for creating the fallback notice without overwriting or following an existing file/link and without modifying another database. Include:

- pre-existing regular file, directory, symlink, broken symlink, junction/reparse point, and target file;
- collision and concurrent creators;
- a destination that is or resolves to another ATM database;
- write, flush, fsync, and close failures;
- byte-for-byte preservation of every pre-existing target.

Use actual Windows NTFS tests if an appropriate environment is available. If it is not available, state that explicitly and do not claim the behavior is verified. If Python's standard-library API cannot provide the required guarantee on the supported Windows versions, propose a fail-closed behavior or a narrowly scoped Windows API approach; do not assume that `"xb"` alone defeats every reparse-point/path race.

### 3. Fallback notice durability

Distinguish clearly between:
- successful write/flush of file contents;
- successful file `fsync`;
- durability of the directory entry/name across sudden power loss or system crash.

State what is guaranteed on each supported platform/filesystem. If parent-directory synchronization is unavailable or not reliably portable, document the limitation and ensure the UI does not claim stronger durability than the implementation provides. Do not silently equate file `fsync` with durable creation of the directory entry.

## Required output

Create a concise, technical clarification document that:

1. answers each question above;
2. identifies any changes required to the existing plan;
3. lists exact tests needed, separating tests actually run from tests still required;
4. records platform/version/filesystem evidence and limitations;
5. gives a clear recommendation: ready for implementation, needs another design iteration, or infeasible under current constraints.

Do not implement anything. Do not authorize yourself to start implementation. Do not run Codex review. Do not alter historical reports or owner decisions.

## Reporting and permissions

- All task documentation must be in English.
- Use `git` and GitHub CLI `gh` only within the explicitly permitted read-only inspection and document-publication scope.
- No source/test changes, no installation, no system configuration changes, no real Claude/Codex execution from the ATM application, no network/provider integration, and no credentials or billing changes.
- No commit/push is authorized by this clarification assignment.
- Do not claim tests were run unless they were actually executed; include exact commands and environment details for any tests that were run.
- Keep the output concise and focused on the unresolved design decisions.
