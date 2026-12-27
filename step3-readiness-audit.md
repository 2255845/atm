# Step 3 readiness audit · first real CLI run through ATM

## 1. Overall status: NOT READY

The disabled prototype does what it claims: it refuses. The refusal does not depend on any condition that could be met today. What is missing is not another check but three things the code cannot supply: an authority that can approve a launch, an accepted boundary for the program that is started, and evidence of what a genuine CLI prints.

This is a self-audit in part: the audited code was written by Claude in the same project thread that wrote this report. R1 is the independent evidence.

**Baseline.** Source at `6532a63d2fad6949a9c72a468ace27b983c3467a`. Heads when checked: `prototype/step3-real-cli` = `7237771` (adds only `r73.md`), `review/step3-r1` = `1982ccf` (adds only `r1.md`), `main` = `59e890d`. The branch `audit/step3-readiness` already existed at exactly the baseline, without commits of its own.

**Method.** Source inspection at that SHA, comparison with `r1.md` and `r73.md`, and a small synthetic probe on Linux with the unmodified code (section 4). No test suite was run for this audit. Paths below are relative to `prototype/`; `real`, `process`, `adapters`, `validation`, `controller`, `gui` are files in `atm_proto/`.

## 2. Readiness areas

| Area | Status | Reason |
|---|---|---|
| Launch refused by default | **PASS** | The switch is a constant `False`, checked in two places (`process:21,354`, `real:393`) |
| Owner authorization | **BLOCKED** | A ticket can be made by any Python code. No owner identity exists |
| Quota: known limit blocks | **PASS** for the tested cases | Files, journal, events, claim. Independent R1 tests on Windows |
| Quota: AVAILABLE is true | **BLOCKED** | It is whatever the caller says. There is no telemetry |
| Quota: proof that no limit was lost | **BLOCKED** | Nothing can establish it, on purpose |
| One run at a time, handoff order | **PASS** for participating ATM processes | Named mutexes, tested across processes |
| Process tree, timeout, cancellation | **PARTIAL** | Tested with fake programs. Some failure modes are open (M2) |
| Filesystem and network confinement | **BLOCKED** | None is enforced |
| Executable identity | **PARTIAL** | Change during one launch is detected. Nothing says which program is the right one |
| Claude Code output contract | **NOT VERIFIED** | Only synthetic examples exist |
| Codex | **BLOCKED** | By role, in the launch check and in the history check |
| End of a block | **BLOCKED** | No supported way exists |
| Windows with Python 3.14.11 and 3.15.3 | **PASS** | Independent R1 run, 171 tests each |
| Windows with Python 3.11 (declared minimum) | **NOT VERIFIED** | Not installed there |

## 3. Findings

"Demonstrated" means shown by the source, a test or the probe. "Plausible" means not shown.

### Critical blockers

#### C1 · Nothing authenticates the owner's approval

- **Where:** `LaunchTicket` `real:133-144`, `issue_ticket` `real:375-383`, check `real:410-414`, use `real:431-435`, stored data `real:456-459`, `run_process` `process:348-359`.
- **How it works now:** the ticket is a plain object. `issue_ticket` makes one for every caller and asks for no identity. It is checked for object identity, task, role, last event and a two-minute life. One attempt uses it up. It is not stored; only its time (`ticket_at`) and the unknown-quota override go into the history. The history does not say who approved, which program, which arguments or which prompt.
- **Demonstrated:** in the probe one call of `issue_ticket` removed both owner-related reasons ("not authorized" and "unknown quota not accepted"). The switch and the missing proof still blocked.
- **Who could bypass it:**

| Way | Result at this SHA |
|---|---|
| Window | Cannot. It has only a diagnostic (`controller:109-111`, `gui:259-261`) |
| Environment variable, command-line argument, constructor | None exists for this |
| Public Python API | Can make a ticket, cannot launch |
| Test helpers | Replace the switch and set the proof, in the test process only (`tests/test_real.py:92-107`) |
| Python code in the same process, or a changed source file | Can replace the switch, set the event and call `run_process` with a gate of its own. **No check inside this process can prevent that** |

- **Consequence:** changing the constant to `True` would enable launches by any code, not by the owner.
- **Minimum required properties:** the approval is given outside the trust domain of the code that asks for it, and that code cannot create or repeat it. It is bound to one task and its text, the program file, the arguments, the quota state shown and an expiry. It is used once, and the record of who approved what survives a restart. A missing or unreadable approval means refusal.
- **Addressed by:** owner policy first, then environment, then code.

### High risks

#### H1 · The started program is not confined

- **Where:** `safe_environment` `real:79-82`, `run_process` `process:363-364`, `Job` `process:223-255`, `UNCONFINED` `validation:30`, README line 108.
- **Enforced:** a new empty working folder, a short environment without API keys, no shell, a job object that ends the process tree.
- **Not enforced:** which files the program reads or writes, network access, use of the profile folder. `USERPROFILE` and `APPDATA` are passed so that the CLI finds its own sign-in. The word "sandbox" in the code means only a working folder.
- **Demonstrated:** the source contains no restricted token, separate account, AppContainer or access rule. **Plausible, unproven:** a model or a CLI setting causes access outside the folder. The flags that should switch tools off (`adapters:231-235`) come from help text and were never confirmed.
- **Policy gap:** the approved architecture v0.3.10 places agents in a separate WSL2 distribution with service isolation. Step 3 starts them natively under the owner's own Windows account. No document accepts this difference for a first run.
- **Remediation:** an owner decision on the operating-system identity and the accepted reach of the first run. Policy and environment. More folder checks do not solve it.

#### H2 · Quota state rests on claims, and a future proof would inherit gaps

- **Where:** `record_quota` `real:354-373`, `quota` `real:160-182`, `join` and `continuous` `process:171-204`, `_from_account` `real:190-214`, `SANDBOX_ROOT` `real:31`.
- **States stay distinct:** confirmed, suspected, unknown and available are separate. Unknown is never treated as available; it needs `accept_unknown_quota` for one launch. An AVAILABLE observation expires after five minutes and counts as unknown without the proof.
- **What R1 tested on Windows:** three processes announcing themselves at the same time, failed publication with injected faults, failed event reads, separate databases, restart. **Not tested:** real faults of Windows, sleep or hibernation, a second user or session, an elevated beside a normal process, power loss.
- **Remaining ways to a launch on wrong quota state.** All of them need the switch and the proof, so none is reachable now:

| Scenario | Basis |
|---|---|
| A caller records AVAILABLE without any basis | Demonstrated by source |
| The account is exhausted by use outside ATM: a terminal, another computer | Demonstrated by source: ATM has no view of it |
| ATM crashes during a run, the claim file is then deleted, and the proof is set again. The crashed task stays `running`, which is not read as a limit until `recover` | By source, not run. The records are in the temporary folder, where a cleanup program may delete them |
| A program of the same user sets the named event | Documented in README line 101 |

- **Limits of the mechanisms:** named events and mutexes exist only while a process holds them, only on one computer, and prove nothing about who set them. SQLite is safe per database, but nothing links the databases. The JSON files link them, without protection against deletion. The present design is safe because the proof dies with the processes, not because the records are durable.
- **Remediation:** before anything may set the proof, define who reconciles all databases, unfinished runs and the real account state, and where durable records live. Policy first, then code.

#### H3 · No contract with a genuine CLI

- **Where:** `adapters:3-4` (options from help texts of Claude Code 2.1.357 and codex-cli 0.180.0 and public documentation), field tables `adapters:50-76`, `ClaudeCode.read` `adapters:272-298`, `CodexCli.read` `adapters:319` on.
- **Evidence:** the repository has no captured output and no fixture with a version. All examples are built in `tests/test_real.py`. The adapter neither reads nor records the version of the program it starts.
- **Demonstrated in the probe:** a clean answer gives SUCCESS. The same answer becomes unresolved, which blocks the account, if an `assistant` record has a `message` field, if the `init` record has a `cwd` field, or if `usage` contains `output_tokens`. **Unproven:** which of these a genuine version prints. If it prints any, no real run can complete.
- **Also open:** exit codes, error types, the form of a limit report, the unit of `resetsAt`, and limits reported only on stderr, which is counted and discarded (`process:306-315`). A limit visible only there, beside a clean answer, would be missed.
- **Minimum contract for one exact version:** the version and the hash of the program; complete recorded stdout, stderr and exit code, with private data removed, for a normal answer, a refused request, a sign-in failure, a network failure and a timeout; the documented or observed form of a limit report; proof that the tool flags work. What cannot be observed stays unresolved in the code.
- **Remediation:** provider evidence. It needs a separate owner permission, because recording it means running a CLI.

#### H4 · The approved program is not identified, and adapters come from the caller

- **Where:** `Adapter.find` `adapters:135-139`, `identity` `real:85-88`, `approved` `real:449`, check before the start `real:470-471`, `adapters` argument `real:148-150`.
- **Demonstrated by source:** the program is what the search path gives for that name, if it is an `.exe`. Its identity (volume, file number, size, time) is taken **after** the ticket was accepted and compared before the start. This detects a replacement during the launch, not a wrong program from the beginning. No hash, publisher signature or version is checked. The caller can pass any adapter, so with launches enabled any `.exe` could run under the role `claude`; the tests use this to start Python.
- **Plausible, unproven:** a swap between the last identity check and the creation of the process, because Windows opens the file by its path again.
- **Remediation:** a fixed adapter list for real use, and a program identity that the owner approved. Code, after the decisions on C1 and H1.

### Medium gaps

#### M1 · A block has no supported end

- **Where:** `quota` `real:172-175`, `check_real_starts` `validation:120-128`, `recover` `real:581-599`, README line 101.
- **Demonstrated by source:** each suspected or confirmed limit blocks for ever, in the history and for all databases. A later real start in the same database makes it invalid. Every error of the CLI and every unknown field creates such a block.
- **Consequence:** with H3 open, the first real run is likely to end in a permanent block. The only way out would be deleting records by hand, which destroys evidence.
- **Remediation:** an owner rule for ending a block, with evidence and a record. Policy, then code.

#### M2 · Lifecycle failure modes that are not covered

| Point | Where | Status |
|---|---|---|
| ATM ends between creating the program and `job.adopt` | `process:363-366` | A suspended process can remain. It has run no code. By source |
| `NtResumeProcess` is undocumented | `process:258-261` | Works on the tested build. No guarantee for others |
| Processes started through a service or the task scheduler are outside the job | `process:223-255` | Plausible, not tested |
| Result of `ReleaseMutex` is ignored | `process:113` | By source. A failure would block others, not admit them |
| Repeated genuine contention waits without a limit | `process:120-131` | By source. The caller can hang |
| A reader thread can still be alive after ten seconds | `process:317-331` | The output counts as lost, so it blocks |

Timeout, cancellation, output limit, cleanup and the crash of ATM are covered by tests with fake programs on Windows. After a crash the task stays `running` until `recover` or a cancellation; nothing is repeated. **Remediation:** accept in writing or correct before unattended use. Code and policy.

#### M3 · Platform evidence is narrow

- **Verified:** `r1.md` reports an independent Windows run: NT 10.0.26300, Python 3.14.11 and 3.15.3, 171 tests in the full suite and 102 for Step 3, without failures or skips. `r73.md` reports the same counts. The source at the SHA contains 171 test methods, 102 of them in `test_real.py`.
- **What kind of evidence it is:** processes, pipes, job objects, mutexes and events were real Windows objects. The programs were Python scripts and the output was synthetic. File, journal, event and wait faults were injected. The Linux stand-in and the deliberate-fault runs in `r73.md` are supporting evidence only.
- **Gaps:** Windows with Python 3.11 is untested; `r73.md` reports only a Linux run, where the Windows tests are skipped. The coordination tests use names under `Local\`. The production name is under `Global\` (`process:22`); only the window test touches it, in one process, because it creates a normal dispatcher (`tests/test_gui.py:82-91`).
- **Tests that block a first launch:** output of a genuine CLI (H3), and coordination under the production names in the chosen user setting. A test for the approval cannot exist before its design (C1). Python 3.11 blocks only if the first run would use it.
- **Remediation:** environment and tests, or an owner decision to raise the minimum version.

### Low notes

| Note | Finding |
|---|---|
| **L1 · R1 note on the window** | **Still inaccurate.** README line 101 says that opening a second window is enough to withdraw the proof. `Controller.open` (`controller:59-75`) creates no dispatcher; only `check_real` does (`controller:109-111`). `r73.md` repeats the error. The behaviour is safe, because a window alone cannot report a limit of a real CLI |
| **L2 · R1 note on the injected guard failure** | **Confirmed.** The test (`tests/test_real.py:1264-1305`) replaces `process.account_guard`. `real.py` has its own reference (`real:26`), used at `real:238` and `real:306`. So only the wait for the handoff fails. The statement in `r73.md` "with the account guard failing too" is too broad. The other path has its own test (`tests/test_real.py:1570-1574`); both together are not tested. The protection by the earlier announcement does not depend on it |
| **L3 · Documents on `main`** | `AI_TEAM_MANAGER_SECTION_STATUS.md` and `ATM_DOCUMENT_REGISTER.md` still name R68 as the current task. `prototype/README.md` on `main` describes Step 1 and says that an `available` observation does not expire, which is not true for real launches |

All three can be corrected in documentation or tests. None was corrected here.

## 4. Probe

Run on Linux, from an export of the exact SHA in a temporary folder, with a disposable database and `REAL_LAUNCHES_AVAILABLE` unchanged at `False`. It called `RealDispatcher.blocks`, `issue_ticket` and `ClaudeCode().interpret` only, never `launch`, and started no program. To repeat it: compare `blocks(task)` before and after `issue_ticket(task, Role.CLAUDE, True)`, and interpret the clean `result` record of `tests/test_real.py:33` alone and with one of the three fields named in H3.

## 5. Smallest safe next step

**One owner decision, no code: under which operating-system identity, and with what accepted reach, may the first real program run?** The two basic answers are:

1. an isolated environment, as in the approved architecture v0.3.10 (separate WSL2 distribution), or another separate account;
2. the owner's own Windows account, with a written acceptance that the program can read what the owner can read.

This decision comes first because the others depend on it. It determines where a trustworthy approval can live (C1), what isolation is needed (H1), where durable quota records belong (H2) and on which system CLI evidence must be recorded (H3). With the first answer, much of the present Windows-specific code would not be used.

**More code is not justified now.** Another correction cycle on this prototype would not remove any Critical or High item.

## 6. Launch boundary

- Real execution remains disabled: `REAL_LAUNCHES_AVAILABLE = False` at the audited SHA, unchanged.
- ATM started no Claude Code or Codex CLI, and neither was run to collect evidence for this audit, not even for version or help. No real task was launched.
- No source, test, README, policy document, setting, pull request or other branch was changed. The audit branch adds only this file.
- **This audit gives no permission to enable or use real agents, and none to begin another stage.** Such a permission needs a separate decision of the owner.
