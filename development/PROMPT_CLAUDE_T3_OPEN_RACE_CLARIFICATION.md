# T3 plan clarification: existing database identity and open-time TOCTOU

**Owner authorization:** The owner approved publication of this clarification and a revised T3 plan only. This does NOT authorize application code, tests, application documentation, implementation, R3, PR, merge, or deployment.

Repository: `2255845/atm`  
Branch: `development/autonomous-atm-platform-t3`  
Current plan: `development/AUTONOMOUS_PLATFORM_T3_PLAN.md`  
Current expected branch HEAD before this clarification: `4f5efbfecd411343fd5f0cf269c78929bd8e2c73`  
T3 base: `2e465faabdd32c1a33e1c153c2537614ddf76b08`

## 1. Why another plan revision is required

The revised plan correctly avoids SQLite during creation of a new database. However, section 7 explicitly leaves an open-time race:

- ATM checks a non-empty database and its adjacent files.
- A non-cooperating process may create, replace, or modify a database or sidecar after that check and before SQLite first accesses the path.
- SQLite may then process a sidecar that ATM did not inspect.
- The SQLite change counter being nonzero does not establish that the file is an ATM database. An unrelated SQLite database can also have a nonzero change counter.

This is not an acceptable basis for claiming that the existing-database path is safe. Do not treat the creation-time hard-link solution as solving the separate open-time problem.

## 2. Required revision: establish ATM database identity before SQLite can process sidecars

Revise the plan to define a concrete pre-open identity check and its limits.

At minimum:

1. Explain which SQLite header fields and/or other on-disk metadata are inspected before the first SQLite connection to the target path.
2. Explain how the ATM application identity and schema version are distinguished from an unrelated SQLite database. A nonzero change counter alone is not sufficient.
3. State whether the proposed identity marker can be forged or copied, and do not describe a simple header marker as cryptographic authentication.
4. Define what happens when the file is malformed, truncated, replaced, has an unknown application identity/version, or cannot be conclusively identified: fail closed without allowing SQLite to initialize, overwrite, recover, or otherwise process it.
5. Explain how the check is bound to the exact file that SQLite subsequently opens. If the standard library cannot guarantee that binding against a non-cooperating process on a supported platform, state that limitation and define the fail-closed policy rather than claiming the race is eliminated.
6. Do not infer ATM ownership from filename, nonzero change counter, file size, or the mere presence of expected-looking tables.

The plan must identify the exact point of first SQLite access and list every operation that occurs before it.

## 3. Required revision: explicit policy for the irreducible open-time race

The current plan says the residual risk exists and that implementation should not proceed if the owner finds it unacceptable. That leaves a critical design decision unresolved.

Replace this with an explicit proposed policy, with clear distinctions between:

- ATM instances that follow the same coordination protocol;
- unrelated processes that cooperate with that protocol;
- non-cooperating processes that can write, replace, or create adjacent files;
- file-system/platform guarantees on Windows NTFS and POSIX/Linux;
- unsupported or unverified file systems, network shares, removable media, and permission models.

If the implementation cannot guarantee safe handoff from preflight to SQLite open against a non-cooperating process, it must say so plainly. The plan must propose a fail-closed behavior for environments where the required guarantee cannot be established. Do not claim that repeated stat checks, sentinels, advisory locks, open descriptors, hard links, or a header check alone eliminate the race.

A safe refusal is preferable to silently risking a foreign database or sidecar. If no portable standard-library-only design can safely support the desired open behavior, state that implementation should refuse that environment or that the owner must explicitly accept a documented limitation before implementation. Do not make that owner decision on the owner's behalf.

## 4. Preserve legitimate recovery of ATM databases

Do not solve the race by indiscriminately rejecting every `-journal`, `-wal`, or `-shm` file for an established ATM database. Valid SQLite recovery sidecars may be required to recover a genuine ATM database after an interrupted transaction.

The revised plan must distinguish:

- a new/uninitialized path, where any pre-existing adjacent sidecar causes refusal and is preserved byte-for-byte;
- an empty target file, which remains a refusal and is never initialized or overwritten;
- a verified existing ATM database with legitimate SQLite recovery sidecars;
- an unrelated or unverified database with sidecars;
- a sidecar that appears or changes during the preflight-to-open interval.

For any case where the implementation cannot safely distinguish a legitimate recovery sidecar from an unrelated or concurrently substituted file, specify the fail-closed behavior and the consequence for availability/recovery. Never delete, rename, overwrite, or let SQLite process an unverified user's sidecar.

## 5. Required tests and evidence in the revised plan

Add deterministic test cases for:

- an unrelated SQLite database with a nonzero change counter;
- a foreign database containing ATM-like table names but no valid ATM identity marker;
- a malformed or truncated database header;
- an ATM identity marker with an unsupported schema version;
- target path replacement between preflight and SQLite open;
- sidecar creation/replacement between preflight and SQLite open;
- a non-cooperating process attempting to modify or replace the database/sidecar, where reproducible on the tested OS;
- legitimate ATM database recovery with a valid hot rollback journal;
- legitimate ATM database in WAL mode, including the required `-wal`/`-shm` handling;
- byte-for-byte preservation of foreign database and sidecar files after every refusal.

For each race test, distinguish what is simulated by an injected hook from what is actually guaranteed by the operating system. Tests must not be presented as proof of a stronger OS guarantee than they establish.

State the exact supported file systems and operating-system guarantees. If a guarantee cannot be verified, the corresponding environment must be unsupported or fail closed.

## 6. Scope and publication instructions

- Update only the existing `development/AUTONOMOUS_PLATFORM_T3_PLAN.md` on the existing T3 branch.
- Do not modify application source, tests, app README, T1/T2/R1/R2 reports, historical artifacts, or any other file.
- Do not begin implementation or create the T3 implementation report.
- Do not start Codex R3.
- Do not create a PR, merge, deploy, release, install packages/runtimes, or change system/environment settings.
- Python 3.11+ remains the minimum; use only runtimes already installed.
- You are authorized to use `git` and GitHub CLI `gh` within this assigned task and the repository boundaries above. This does not expand the authorized scope.
- Verify the T3 branch ancestry and current HEAD before editing. Do not reset, rebase, force-push, or rewrite history.
- Commit and push only the revised plan file to `development/autonomous-atm-platform-t3`.
- After publishing, verify the exact branch HEAD, plan blob SHA, and changed-file list against the T3 base. The only new change in this task must be the revised plan file.
- The revised plan must clearly state that implementation remains unauthorized and identify any decision that still requires the owner's explicit approval.

After publication, stop and wait. In chat, respond only with `ГОТОВО` and the direct GitHub URL to the revised plan. If publication is blocked, report only the concrete blocker.