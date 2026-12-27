# Prototype Steps 1–3 compared with architecture v0.3.10

**CROSSWALK COMPLETE.** The prototype is a useful learning experiment, but it is not a partial implementation of v0.3.10. It shares several safe rules with the architecture. It has almost none of the components that make those rules enforceable.

- **Prototype baseline:** `6532a63d2fad6949a9c72a468ace27b983c3467a` (R73, reviewed APPROVED WITH NOTES).
- **Architecture baseline:** `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md` at `main` `90727fdbfe733ed104773ba6713a6b16731696b6`, read in full.
- **Date and author:** 2026-12-27, Claude Code. Read-only task. I also wrote the prototype code, so an independent check of this report is advisable.

## 1. Executive conclusion

**What the prototype proves,** within its tests and with emulated or fake agents only:

- A small task state machine with an append-only history works, and a status and its event are saved together.
- Missing or unknown information blocks work. Nothing is retried, resumed or moved to the other agent by itself.
- On Windows, a fake program can be started suspended, placed in a job object, limited in time and output, and ended with its children.
- Real launches are refused at two separate points while `REAL_LAUNCHES_AVAILABLE` is `False`.

**What it does not prove:**

- Anything about a genuine Claude Code or Codex CLI. None was run, and no genuine output was checked.
- Any isolation of an agent. A job object ends programs; it does not limit files or network access.
- That an owner approved a launch.
- Any of the 87 acceptance checks of v0.3.10. The document says none was performed, and the 171 prototype tests do not replace any of them.

**Is it a useful foundation?** For rules, test ideas and small pure functions, yes. For the execution, identity, storage and transfer parts, no: v0.3.10 needs a different design there. Continued work on real native launches would move away from the approved architecture, not towards it.

Of the 42 rows below, 5 are MATCH, 16 PARTIAL, 11 ABSENT, 8 CONFLICT and 2 UNKNOWN. The count gives no weight to importance: the matches are mostly rules, and the gaps are mostly boundaries.

## 2. Crosswalk

**Classes.** MATCH: the same rule is visible in code. It does not mean accepted under v0.3.10. PARTIAL: part of the requirement exists. ABSENT: nothing exists. CONFLICT: the prototype does something that v0.3.10 excludes or defines differently. UNKNOWN: evidence is missing, and the row says which.

**Reuse.** *As-is*: the idea or code can be carried over, still subject to review and v0.3.10 tests. *Adapt*: useful after redesign. *Experimental*: keep only in the prototype.

File references are to [`prototype/atm_proto/`](https://github.com/2255845/atm/tree/6532a63d2fad6949a9c72a468ace27b983c3467a/prototype/atm_proto) at the baseline, written as `file:line`. "§" means v0.3.10.

### Application and platform

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 1 | §1.4, §2.1, §18.2: Python with a PySide6 window | Python with Tkinter: `gui:3-7`, `App` `gui:27` | CONFLICT | Different window toolkit. `Controller` has no window code, so the rules do not depend on Tkinter | Window: experimental. Split between window and controller: adapt |
| 2 | §2.1, §7: Windows app and a separate WSL2 distribution, joined by hidden `wsl.exe` and JSON Lines | One Windows process that calls the core directly: `controller:59-75`. No WSL or protocol code | ABSENT | No `hello`, `op_id`, `seq`, heartbeat or reconnect. A key trust boundary is missing | Nothing to reuse |
| 3 | §2.2, §4.2: agents run only as fixed systemd services started over Unix sockets | `run_process` starts a native Windows program: `process:348-385`. Windows only: `process:356-357` | CONFLICT | The approved design has no path that starts an agent directly on the owner's Windows | Experimental |
| 4 | §16, §18.2: exact component list approved by the owner; Python on both sides | Python 3.11+ standard library, no packages (`README.md`). Tested on Windows with 3.14.11 and 3.15.3 | PARTIAL | No component list, PySide6 version or ATM-side Python. 3.11 to 3.13 not tested on Windows | As-is for the no-package habit |

### Task lifecycle

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 5 | §6.1: states for snapshot, plan, work, checks, review, transfer, commit, push | Six states: `Status` `models:14`, `TRANSITIONS` `models:23-30`; `test_every_transition` | PARTIAL | No plan approval, checks, review, transfer or closing by the owner with a reason | Table-driven transitions: adapt |
| 6 | §6.1: ЗАВЕРШЕНА only after transfer and all planned operations are confirmed | `completed` as soon as the agent returns valid text: `store:100-106`, `orchestrator:68` | CONFLICT | The same word means "answered", not "delivered". `failed` is also final here, while a failure in v0.3.10 still needs the owner to close the task | Adapt |
| 7 | §6.1: the next task starts only after the previous one is in a final state, and only one agent task runs at a time | `dispatch` checks only the given task: `orchestrator:44-46`. Probe: task B completed while A was paused, and a second connection completed a task during another run | CONFLICT | The rule is not enforced. The computer-wide lock `only_run` (`process:68-83`) covers real runs only | Adapt |
| 8 | §1.2, §6.1, §8.2: tasks belong to projects, with project blocks | No project field: `SCHEMA` `store:14-32` | ABSENT | Several projects and project blocks cannot be represented | Nothing to reuse |
| 9 | §4.6, §7.9: "cancelled" only after the process group is confirmed empty; otherwise `STOP_UNCONFIRMED` | `cancel` writes `cancelled` at once: `store:97-98`. The running loop notices later: `process:371-382`. Probe: status was `cancelled` while the emulator was still executing | CONFLICT | The status can claim a stop that has not happened. If ending the program then fails, "cancelled" hides that problem: `process:384-385` | Adapt |
| 10 | §7.6, §13.1, §13.3: no automatic repeat; unknown outcome is not success; nothing resumes by itself | A crashed run stays `running`; `recover` pauses it as `INTERRUPTED`: `real:581-599`; `test_interrupted_run_stays_unfinished_until_the_owner_acts`, `test_restart_needs_the_owner_and_repeats_nothing` | MATCH | The rule matches. The mechanism is thinner: no `op_id`, no `OUTCOME_UNKNOWN`, and any caller can requeue | Rule and tests: as-is |

### Agents and review

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 11 | §1.1, §2.2: Claude works on files in its own copy | Claude is asked for text only, with no tools: `adapters:231-235`; empty folder `real:91-106` | PARTIAL | No plan mode, edits, `delete_paths` or result files. More restrictive, but it cannot do the MVP work | Experimental |
| 12 | §3.5, §18.2: Codex is an independent read-only reviewer | Codex is a second worker for the same kind of task: `Role` `models:9-11`, README "Limitations". Probe: an emulated answer "REJECTED: critical finding" ended as `completed` | CONFLICT | The role that v0.3.10 depends on does not exist. An agent's verdict has no effect | Redesign |
| 13 | §6.3–6.8, §8.6: verdicts, valid conclusion rules, counters, grants, owner decision per finding | None. Searched the schema, `models` and `store` | ABSENT | No limit can be enforced, and REJECTED cannot stop a task | Nothing to reuse |
| 14 | §9.6: three review hashes that tie a review to exact input | None | ABSENT | A review could not be shown to belong to the reviewed files | Nothing to reuse |
| 15 | §3.5: `--restricted`, exact tool list, all extensions disabled together, tool list compared at every start | `--safe-mode`, `--tools ""`, `--strict-mcp-config` and others: `adapters:231-235`. A `system` record with a tool list is refused as unknown, not compared: `SYSTEM_FIELDS` `adapters:71` | PARTIAL | `--restricted`, `enableArtifact: false`, `disableAllHooks`, the environment switches and the trial start are missing | Adapt |
| 16 | §3.5: Codex needs a permission profile, because `read-only` does not stop reading secrets | Uses `--sandbox read-only`: `adapters:304-307`. Every real Codex run is refused for that reason: `UNCONFINED` `validation:30`, `real:398-399`; `test_codex_is_blocked_whatever_adapter_is_used` | PARTIAL | The refusal agrees with v0.3.10. The configuration itself would not be acceptable | Refusal rule: as-is. Arguments: experimental |
| 17 | §3.5, §5.5: behavior proven on the exact installed CLI version | Options come from help text for Claude Code 2.1.357 and codex-cli 0.180.0, and output examples are synthetic: `adapters:3-4`. §App. B names 2.1.358 | UNKNOWN | Missing: genuine output, exit codes, limit reports and accepted options for one exact version. The prototype does not check the version | Strict refusal of unknown output: adapt |

### Files, fingerprints and transfer

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 18 | §9.1–9.3, §9.7: Git snapshot, T0 and T1, `ATM-FP-2`, path rules | None. The run folder is always new and empty: `check_sandbox` `real:66-76` | ABSENT | No project content can be processed or compared. The unexecuted Stage 0A kit on `main` has separate fingerprint files, but that kit is frozen and not a basis for the prototype | Nothing to reuse |
| 19 | §4.3, §9.1: working copy without `.git`, separate frozen copy for review | New folder outside any Git repository, checked for links and replacement: `check_root` `real:54-63`, `identity` `real:85-88`; `SandboxTest` | PARTIAL | The checks protect the folder choice only. There is no input, result or frozen copy | Tests and checks as ideas: adapt |
| 20 | §11.1–11.3: package of full files, preview, check of the manual transfer against T1 | None | ABSENT | The owner has nothing to transfer or verify | Nothing to reuse |
| 21 | §1.2, §2.2, §11.1, §12.1: no automatic transfer, commit or push in the MVP | No such code or button. Searched all ten modules for Git calls: only the test for a `.git` folder, `real:60` | MATCH | It matches because the functions do not exist. "Check my commit" and "Confirm my push" are also missing | As-is as a boundary |

### Security boundaries

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 22 | §3.2, §4.1: agents cannot reach Windows drives; each role has its own user | A started program would inherit the identity that runs ATM: `Popen` `process:363-364`. `process:3-5` says a job does not limit files | CONFLICT | If that is the owner's account, the program could reach whatever the owner can. A folder and a job object do not change this | Experimental |
| 23 | §3.7: network limited per class of process; CLI only through the gateway | No network control in `process.py` or `real.py`. ATM code itself opens no connection | ABSENT | A real CLI would have the network access of the account | Nothing to reuse |
| 24 | §5.4, §5.5, §5.9: API for both agents, key held only by the gateway; options 2 and 4 closed | API keys are not passed on, but profile folders are, so the CLI finds the existing sign-in: `ENVIRONMENT` `real:32-34`, `safe_environment` `real:79-82` | CONFLICT | This relies on an existing profile sign-in, possibly a subscription. v0.3.10 selected API and closed the others | Redesign |
| 25 | §4.2, §4.4: text passed as data; no shell; short new environment | Prompt through stdin, argument list without a shell, short environment: `process:297-304`, `process:363-364`, `real:79-82`; `test_program_gets_its_own_folder_and_a_small_environment` | MATCH | Only this narrow point. The profile variables fall under row 24 | As-is as a rule |
| 26 | §3.6, §5.8: hidden files, secret search, no secrets in stored data | Patterns remove text that looks like a secret; error output is discarded: `SECRETS` `adapters:18-23`, `clean` `adapters:85-88`, `process:306-315` | PARTIAL | Patterns can miss secrets. There is no file classification. Task text is stored without this filter | Adapt as an extra measure |
| 27 | §5.5: admission per role, sign-in type, CLI version, settings and platform; any change withdraws it | One constant blocks everything: `process:21`, checked at `real:393` and `process:354`; `test_unavailable_without_the_test_patch` | PARTIAL | Closed by default agrees with v0.3.10, but no admission record exists. The constant is an off switch, not admission | Closed default: as-is. Mechanism: redesign |

### Decisions, limits and quota

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 28 | §8.6, §12.2, §14.6: permission recorded in the ledger, for one object, one use, tied to the trust generation | `LaunchTicket`: one task, one launch, two minutes, used up first: `real:133-144`, `real:375-383`, `real:431-433` | PARTIAL | Any code can request a ticket. It names no program, version, prompt or cost, and the grant is not stored | One-use and expiry rules: adapt |
| 29 | §15.1: official source for every quota value; "Нет данных" when there is none; API cost separate | Unknown is the default and is never estimated: `orchestrator:35-37`, `real:160-182`; countdown only with a reliable reset time `models:105-109` | PARTIAL | Values are typed by a caller, not read from an official source. No plan, day or week values and no cost view | Unknown state and no guessing: as-is. Rest: adapt |
| 30 | §13.2: an exhausted limit or budget puts the task in "Ждёт владельца" and work continues manually | Block kept in history and in a file for the account: `real:184-214`, `real:230-261`; pause reasons `models:33-38` | PARTIAL | The prototype is stricter: it has no supported end of a block. v0.3.10 lets the owner continue. Limits here are subscription-style; under API the question becomes budget and rate errors | Distinction of confirmed, suspected and unknown: adapt |
| 31 | §5.9: separate key, spending limit, budget per run | None | ABSENT | Money cannot be limited | Nothing to reuse |
| 32 | §13.1, §3.5: no fallback, and no start without protection | Work never moves to the other agent: `orchestrator:52-54`, `real:392`; `test_no_fallback_to_the_other_agent`, `test_missing_program_never_moves_the_task_to_the_other_agent` | MATCH | None within the prototype's scope | As-is |

### Running and stopping programs

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 33 | §4.2: fixed operations; program, path, arguments and user are not chosen by the caller | Arguments are fixed in the adapter, and ATM chooses the folder. The caller may pass other adapters and a timeout: `real:148-150`. The program is found through `PATH`: `adapters:135-139` | PARTIAL | A caller can supply another program. File identity is checked, publisher, version and content are not | Fixed arguments: adapt |
| 34 | §4.2: four barriers against two runs of a role | One named Windows mutex for all real runs: `process:68-83`; `test_one_real_run_at_a_time_whatever_the_folder` | PARTIAL | One barrier for real runs, none for emulated ones. No database rule and no check that the previous group is empty | Refuse instead of queue: adapt |
| 35 | §4.6, §7.8: staged stop, time limit independent of the runner, all descendants ended | Time and output limits and job termination: `process:223-255`, `process:334-345`; `test_program_ends_when_atm_is_killed`, `test_cancelling_the_task_ends_the_program_and_its_children_only` | PARTIAL | ATM itself is the timer, so a hung ATM has no outer limit. An empty job is not verified. A crash before the job is assigned can leave a suspended program | Test scenarios: adapt. Windows code: experimental |
| 36 | §10: project checks in a disposable environment without network, with limits and honest results | None. Agent runs and checks are not separated | ABSENT | No "Не проверено" or "Сбой проверки". The code never runs project code | Nothing to reuse |

### Storage and recovery

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 37 | §8.4: events are not edited; state and event in one transaction | SQL triggers and one transaction: `store:26-32`, `store:59-67`, `store:108-128`; `test_events_are_append_only`, `test_failed_event_write_undoes_the_status_change` | MATCH | Within one database only. A person who can edit the file can remove the triggers | As-is |
| 38 | §8.1–8.3, §8.5, §8.7: Trust Ledger and ATM DB, with delivery, identities, hash chain and checkpoint | One database with `tasks` and `events`: `store:14-32` | ABSENT | Decisions and work data are not separated. A consistent change or a rollback of the file is not detected | Nothing to reuse |
| 39 | §8.5, §13.3, §17.3 check 1.9: damage is found and actions stay closed | Schema, SQLite integrity, event numbering and each task's history are checked before opening: `validation:73-108`; `test_validation.py` | PARTIAL | It finds contradictions, not a consistent forgery. The file is refused; there is no read-only recovery mode | Checking the history against the state machine: adapt |
| 40 | §14: paired backups, restore procedure, new trust generation | None | ABSENT | The owner must copy the file by hand. A restored old copy would be accepted if it is consistent | Nothing to reuse |

### Window, reports and evidence

| # | v0.3.10 requirement | Prototype and evidence | Class | Gap or risk | Reuse |
|---|---|---|---|---|---|
| 41 | §15.1–15.2: screens for decisions, task, transfer, projects, environment, backups; clear buttons, refusal by default | List, details, history, quota form; cancel names the task and defaults to "no": `gui:267-272`. No button approves a real launch: `gui:259-262`. Banner says simulation: `gui:12-14` | PARTIAL | The confirmation style of §15.2 is similar. Most §15.1 screens and the README §10 report are missing | Style and "why is this blocked" idea: as-is |
| 42 | §17: acceptance by behavior in the full configuration | 171 tests passed on each of Python 3.14.11 and 3.15.3 on Windows 11 build 26300 (R73), reproduced in the R1 review | UNKNOWN | Missing: any run of checks 0.1–7.4. The passes concern another design and give no stage credit | Test ideas: adapt |

## 3. What can be kept and what needs a new design

**Can be carried over as rules or small pieces,** with a new review:

- closed by default, unknown is never success, no fallback, no automatic repeat (rows 10, 27, 32);
- state change and event in one transaction, and append-only events (row 37);
- text through stdin, no shell, short environment (row 25);
- strict reading of agent output, where any unknown field is refused (row 17);
- the separation of confirmed, suspected and unknown limits (rows 29, 30);
- test scenarios for cancellation races, crashes, damaged output and lost records.

**Needs a new design:** execution and identity, sign-in, owner decisions, the review workflow, storage as two databases, stopping with confirmation, files and transfer. Changing the prototype step by step would not produce these.

**Should stay experimental:** native Windows launch code, named mutexes and events, the shared limit files in the temporary folder, and the Tkinter window. They solve problems of a native single-computer design that v0.3.10 does not use.

## 4. Conflicts and missing gates by severity

Severity means the risk if someone treated the prototype as a v0.3.10 component. **It is not a live defect:** real execution is disabled.

### Critical

- **K1. No execution boundary** (rows 3, 22, 23). An agent would run natively with the identity of ATM, without file or network limits.
- **K2. No admission** (rows 17, 27, 42). §5.5 requires a passed 0А, the agent's own part of 0Б and a separate admission. None exists. Setting the constant to `True` would bypass all of it on paper, although other checks would still block a launch.
- **K3. No reliable owner decision** (row 28). A ticket shows only that some code asked. One limit applies to v0.3.10 too: §3.4 says its Trust Ledger is not protected from a program with the owner's rights. The ledger adds exact binding, one use and a second check. It does not add proof of a person.

### High

- **K4. Sign-in path conflicts with О4 and О6** (row 24). The API choice does not permit the use of an existing profile subscription, and it does not permit a launch either.
- **K5. Codex is not a reviewer** (rows 12–14). Verdicts, limits and evidence for a review are missing.
- **K6. No snapshot, T1 or package** (rows 18, 20). There is no basis for a review or a manual transfer.
- **K7. The current review limit differs from v0.3.10.** §6.3 and §18.2 count up to three *valid* conclusions and two fix cycles, and a proven failed attempt is free. `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md` §2 (27.12.2026) and README line 349 allow three Claude tasks and three *started* reviews, and failed ones count. It says it replaces the older wording. Counters built from v0.3.10 today would follow the older rule.
- **K8. One task at a time and confirmed stopping are not enforced** (rows 7, 9).

### Medium

- **K9. The approved README has changed.** §1.5 names one approved SHA-256 and says that a changed README is not approved until the owner approves it again. That hash equals the README at commit `43329d4`. The current file was changed in `199c8bc` and has another hash; both are in section 7. Its header still gives the approval date 25.12.2026. The owner approved the decisions behind the change, but I found no approval of the new README hash. §18.3 (О3) ties Stage 2 to the README decision.
- **K10. The same words have different meanings** (rows 6, 9): `completed`, `failed` and `cancelled`. Reports could mislead a reader.
- **K11. No supported end of a limit block** (row 30). It is safe, but unusable, and it differs from §13.2.
- **K12. No outer time limit and no proof of an empty process group** (row 35).

### Low

- **K13. Different window toolkit** (row 1).
- **K14. Status documents are behind.** `AI_TEAM_MANAGER_SECTION_STATUS.md` still names R68 as the current task, and `ATM_DOCUMENT_REGISTER.md` still describes the cycle after R67. This report uses the code and the R73 review instead.

### Gates that are missing before any v0.3.10 implementation

1. The owner reopens Stage 0А, which is closed and frozen now, with separate permission and an exact approved list of components and actions (§4.5, §16).
2. 0А passes, including check 0.33, whose failure blocks Stage 1 (О16).
3. Separate permission for Stage 1, and its checks pass.
4. For each agent separately: permission for its part of 0Б, plus launch, key and spending permission, then the tests and admission (§5.5, §5.9).
5. Separate permission for Stage 2 and later stages. The working gateway needs its own review and repeated tests (§16).
6. Until Stage 7 is complete, test data only (§16).

## 5. Staged recommendation

The three kinds of work must keep separate names, branches and permissions. A result from one does not count in another.

| Track | What it is | Allowed now | Needs first |
|---|---|---|---|
| **A. Evidence** | Reading, comparing, documenting. This report | Only by a direct task of the owner | Running a genuine CLI, even for its version or help, is **not** track A today. It needs its own permission |
| **B. Learning prototype** | Native code outside the v0.3.10 stages, with emulators and test data | Nothing further without a new task | Written purpose, limits and an end point. Real launches stay disabled |
| **C. v0.3.10** | Implementation by stages 0–7 | Nothing. Stage 0А is closed | The gates in section 4, in order |

**Recommended order:**

1. **Freeze Step 3 at `6532a63` as a reference.** Do not extend native launch code. This keeps the work and its tests.
2. **Settle the documents** (track A): K7 and K9 first, because they decide which rules a future implementation must follow.
3. **Choose B or C.** My recommendation: use B only if there is a clear learning question that emulators can answer. An example is the review workflow with verdicts and counters, which is the largest gap in the task logic. It must be labelled as an experiment. Stage 1 depends on a passed 0А, so such work cannot be accepted as Stage 1 and must not be used to avoid 0А.
4. **If C is chosen,** start with a decision about reopening 0А, not with code. Reuse from the prototype is decided part by part inside the stage that needs it, with that stage's tests.

This is not a migration plan and does not accept the prototype as v0.3.10.

## 6. Decisions for the owner

Nothing here is decided by this report.

1. **Track:** stop after Step 3, continue the learning prototype (B), or prepare the v0.3.10 stages (C)?
2. **Review limit:** which rule must the product follow, §6.3 of v0.3.10 or the 27.12.2026 cycle? The second needs an architecture change.
3. **README:** approve the current edition and its hash for §1.5?
4. **Identity:** which account or accounts may an agent use? A separate account alone does not prove confinement; tests must show it.
5. **Files:** what may each agent read and write, and which data is allowed?
6. **Network:** which destinations are allowed, and is direct access ever acceptable (§3.7 requires a written decision for option Б)?
7. **Credentials:** confirm that only the API options are in scope. If a profile subscription is wanted, §5.5 needs a new separate decision and written acceptance of the remaining risk.
8. **Spending:** the limit per run and in total, and who creates the key.
9. **Stop criteria:** which event ends an experiment at once? Examples: access outside the allowed files, an unknown tool, an unconfirmed stop, a reached limit.

## 7. Baseline, method and limits

**Commits**

| Item | Commit |
|---|---|
| Prototype source | `6532a63d2fad6949a9c72a468ace27b983c3467a` |
| `main` (architecture, rules, status) | `90727fdbfe733ed104773ba6713a6b16731696b6` |
| This branch before the report | `e0f7c451cb0b468e3890d193d65aaf7dc4c779e1` |
| Claude readiness audit | `14c254d816bb53aa6985decf9ca8af10734412ee` |
| Codex readiness review | `5f72e88cc245f5e8fc2a54ae440ae93b2e860ebb` |
| Codex review of R73 (R1) | `1982ccf3bf3a812d49f64295b08a809f23faac0d` |

README SHA-256, line feeds as stored in Git:

- approved in §1.5: `b171c2bc510c4f280ada1c8d7f1f741cf73697328b6569a1a1bfd45bdee5c996`, equal to the file at `43329d4`;
- current `main`: `ac6490d569bb268e2f2cd21e7f1068d1a59005edc8974b0451484e4b0aff4be5`.

**Files inspected.** Architecture v0.3.10 in full, all 3362 lines. On `main`: `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`; relevant parts of `README.md`, `AI_TEAM_MANAGER_SECTION_STATUS.md`, `ATM_DOCUMENT_REGISTER.md` and the Stage 0A kit's README. At `6532a63`: all ten modules named in section 2, `__main__.py`, `prototype/README.md`, `STEP_1_REPORT.md`, and the names of all tests with selected bodies. Also the prototype commit history from Step 1 (`95d1390`) to R73, both readiness reports and the R73 review.

**How the readiness reports were used.** Their claims were checked in the code again. The NOT READY verdict stands. The Codex review corrected my audit on two points that matter here, and this report follows the corrections:

- a started program inherits the *launching* identity, which is not necessarily the owner's;
- my audit left out the choice between a learning task and v0.3.10 work, which is now section 5.

**Commands run.** `git fetch`, `show`, `log`, `diff`, `ls-tree`, `grep` and `sha256sum`. One small probe ran in a temporary copy on Linux, Python 3.13.18, with emulators and a disposable database. It did not create a real dispatcher, and the switch stayed `False`:

| Probe | Result |
|---|---|
| Dispatch B while A is paused | B `completed` |
| Dispatch another task from a second connection during a run | `completed` |
| Cancel from a second connection while the emulator executes | `cancelled` at once; the late answer was refused |
| Emulated Codex answer "REJECTED: critical finding" | `completed` |
| `validate` on this history | accepted |

**Test evidence was not produced here.** No test suite was run. The 171 passes come from R73 and were reproduced in the R1 review, both on Windows 11 with Python 3.14.11 and 3.15.3. Agents and their output were fake.

**Limits**

- ABSENT means not found in the listed files at this commit.
- Windows-only code was read, not executed.
- §1.5 names README copies under `D:\gh\projects\_AI_TEAM\`. They were not read. The approved hash was compared with the repository only.
- The changelogs v0.3.2 to v0.3.6 named by the architecture are not in the repository. The register says so. They were not needed for a row.
- v0.3.11 is an unapproved proposal and was not used as a baseline.
- The architecture's own external sources were not checked again.

**Safety.** No Claude Code, Codex CLI or other real agent was started or probed. No source, test, architecture, status or register file was changed. Stage 0А and 0Б were not started. The commit with this report contains only this file and was needed to publish it.

## Status

**CROSSWALK COMPLETE.** Every area named in the task was compared, and all required inputs were available at exact commits. The two UNKNOWN rows need genuine CLI evidence or v0.3.10 stage tests, which this task does not permit.
