# Claude task · Fix R59-01 in ATM prototype Step 2

## Objective
Fix only the confirmed R59-01 finding in the Step 2 prototype database validator: non-finite numeric values in JSON event details are currently accepted or silently transformed.

## Exact source and scope
- Repository: 2255845/atm
- Source branch: prototype/step2-r58-fixes
- Exact source HEAD: a8d69a77da2f02815977483eac4c7ac9928878de
- Step 1 accepted baseline: 595cb37bb2cecd255756bede01c03f53e4bfd1ca
- Independent review: review/step2-r59-retry/r59-retry.md
- Finding: 59-01, non-finite numbers in manual notes.

Create a new branch named prototype/step2-r59-fix from the exact source HEAD above. If the branch already exists, stop; do not overwrite it. Check for a clean working tree before editing.

## Required correction
1. Define and document the Step 2 candidate-database validation contract: JSON numbers must be finite.
2. During validation, reject non-standard JSON constants NaN, Infinity and -Infinity at every nesting depth.
3. Reject valid JSON numeric literals that overflow Python float conversion (for example 1e9999), at every nesting depth. Do not silently convert them to Infinity.
4. Ensure the validator emits a controlled validation error, not an uncaught parser/encoder exception.
5. Ensure display/serialization checks cannot silently emit non-standard JSON numeric values.
6. Do not silently rewrite, normalize, or repair an existing database containing non-finite values. Refuse it and preserve the candidate bytes and the currently active Store, path, tasks, orchestrator and quota.
7. Document compatibility clearly: legacy databases containing non-finite values are rejected on open and require explicit owner-directed remediation; this task must not perform that remediation automatically.
8. Add regression tests for NaN, Infinity, -Infinity, 1e9999 and negative overflow, including nested objects/arrays. Include valid finite boundary values. Test controlled errors and active-session/candidate preservation.

## Strict boundaries
- Do not change Step 1 core, schema, state machine, quota policy, emulator behavior, or dispatch semantics.
- Do not change Store write semantics in this task unless strictly necessary and explicitly justified; prefer fixing strict candidate validation and documenting the finite-number contract. Do not introduce silent data conversion.
- No schema migration, database repair, or automatic data rewrite.
- No real Claude/Codex CLI, provider APIs, credentials, subprocesses, network integration, package installation, OS/system changes, Stage 0A, production projects, or _AI_TEAM.
- Do not start Step 3, merge branches, or create a PR.
- Keep the change narrowly limited to prototype validation, its tests, and prototype documentation. Do not alter unrelated GUI/controller behavior.

## Verification
- Run the full prototype test suite and focused validation tests on installed Python 3.14 and 3.15, if available.
- Report exact interpreter versions, commands, counts, failures/errors/skips.
- Verify each rejected candidate remains byte-for-byte unchanged and the active session remains usable, including subsequent task creation/dispatch.
- Verify finite ordinary numbers and supported finite exponent values remain accepted.
- Confirm Step 1 files and behavior are unchanged from the accepted baseline.
- Inspect the final diff and ensure no out-of-scope files changed.

## Delivery
- Commit implementation on prototype/step2-r59-fix.
- Publish an English report as r60.md on the same branch, in a separate report-only commit whose sole parent is the implementation commit.
- Report exact implementation/report commit SHAs, changed files, test evidence, compatibility behavior, and any limitations.
- Stop after publishing. Do not merge or begin another stage.
