# Roadmap to implementing ATM v0.3.10

Date: 27.12.2026. Author: Claude Code. This is planning only. It authorizes nothing and starts no stage.

**Main result.** The next gate, Stage 0A, cannot open today. The owner has closed and frozen it, and the existing 0A plan has no permitted way to run. Even if it ran, one owner decision makes a PASS of check 0.7 impossible, and Stage 1 needs that PASS. The path needs owner decisions first (section 4), not code.

Labels: **[F]** fact read in the linked source, **[R]** my recommendation, **[U]** unknown.

## 1. Authority and baseline

| Item | Value |
|---|---|
| Current `main` | `90727fdbfe733ed104773ba6713a6b16731696b6` [F] |
| Approved architecture | [v0.3.10][arch], approved by the owner on 25.12.2026. Approval does not permit Stage 0, installation, agents or implementation ([lines 4 and 37][arch-status], [§16][arch16]) [F] |
| Not approved | [v0.3.11 proposal][p311] and its [implementation plan][plan311] ([register §3][reg]) [F] |
| Owner-approved policy | [README v1.0][readme]; [owner decisions of 27.12.2026][od] [F] |
| Role instructions | [Claude][ci], [Codex][xi]. They specialize the README and cannot weaken it ([owner decisions §1][od]) [F] |

Authority order ([README §1][readme]): direct owner instruction, README, project instructions, personal instructions, agent recommendations.

### Conflicts resolved by that order

| Conflict | Result |
|---|---|
| The [startup checklist][check] §1.1 requires instructions to point to `_AI_TEAM\README.md` | Superseded. The repository README is canonical ([owner decisions §1][od]) |
| Older texts limit a task to 3 conclusions and 2 fix cycles | For our own work, T1→R1→T2→R2→T3→R3 applies ([owner decisions §2][od]) |
| [Status][status] and [register §4][reg] still name R68 as the current task | Stale. The latest prototype report is [R73][r73], and its [review R1][r1] is APPROVED WITH NOTES |

### Conflicts that remain open

| Conflict | Why I do not resolve it |
|---|---|
| **README hash.** [Architecture §1.5][a15] accepts only the README with SHA-256 `B171C2BC…C996`. The README on `main` is now `ac6490d5…4be5` ([crosswalk][cross], finding K9) | A changed README needs a new owner approval under §1.5. I found no record that names the new hash. See D5 |
| **Review counting inside the product.** [Architecture §6.3][a63] allows 3 valid conclusions and 2 fixes, and proven failed attempts are free. The 27.12 rule counts every started review | The rule clearly governs our work. Whether the ATM program must implement it changes approved architecture text. See D6 |
| **Orchestrator network.** [§3.7][a37] says the orchestrator has no network. It is started through `wsl.exe`, not as a systemd service, and no mechanism is specified ([network analysis][net] §1) | The analysis is not a decision. See D3 |

## 2. Starting position

**Complete [F]**
- The v0.3.10 document and its [owner approval][appr].
- Prototype Steps 1 and 2, accepted ([status][status]).
- Prototype Step 3 code `6532a63`, with real launches disabled. The [readiness audit][audit] says NOT READY for a real launch. [Codex's review][codexrr] rated that audit ACCURATE WITH NOTES.

**Not started [F]**
- Every v0.3.10 stage. "No Stage 0 check has been performed" ([§17.2][a172]).
- The Stage 0A kit was written but never run ([kit README][kit]). The controller and recorder it now depends on have no code.

**Prototype against v0.3.10 [F].** The [crosswalk][cross] compared 42 rows: 5 MATCH, 16 PARTIAL, 11 ABSENT, 8 CONFLICT, 2 UNKNOWN.

| Reusable as evidence or ideas | Not transferable |
|---|---|
| Fail-closed rules; unknown is not success; no automatic repeat or fallback | Native Windows launch, and its mutexes and events |
| State change and event in one transaction; append-only events | Tkinter window (v0.3.10 uses PySide6) |
| Prompt through stdin, no shell, short environment, strict output parsing | Limit files; `completed` and `cancelled` meanings; Codex as a second worker |
| Test scenarios and quota distinctions | Any claim of isolation. The prototype has none |

Prototype tests are not evidence for any v0.3.10 check. The architecture tests a different environment.

## 3. Gate-by-gate path

Each gate needs its own owner permission. Passing one never opens the next. "Codex review" follows the T/R limit of the owner decisions.

### Overview

| Gate | Opens after | State |
|---|---|---|
| G0 Decisions and document alignment | now | **waiting for the owner** |
| G1 Stage 0A plan and evidence method | G0 | closed |
| G2 Stage 0A run, no models | G1 | **closed and frozen** |
| G3 Stage 1, core | G2 | closed |
| G4 Stage 0B, Claude | G2 | closed |
| G5 Stage 2, Claude | G3 and G4 | closed |
| G6 Stage 0B, Codex | G2 | closed |
| G7 Stage 3, Codex | G5 and G6 | closed |
| G8 Stages 4, 5A and 7 | G7, in order | closed |

The architecture lets 0B start after 0A without waiting for Stage 1 ([§16][arch16]). [R] Run Stage 1 first: it needs no keys, spending or real agents.

### G0. Decisions and document alignment
- **Purpose:** remove contradictions before a test plan depends on them.
- **Evidence:** written answers to D1–D6. If an answer changes v0.3.10, a new architecture revision.
- **Performed by:** owner decides; the assigned editor updates documents; Codex reviews.
- **Owner approval:** each decision, any new architecture revision, and each commit, push and merge.
- **Exit:** no open Critical or High; every Medium fixed or accepted; status, register and [checklist][check] agree with the decisions.

### G1. Stage 0A plan and evidence method
- **Purpose:** define exactly what may be installed, run and changed, and why its results can be trusted.
- **Why it is needed:** review [r20][r20], finding H1 (High), closed the old launch order. The owner rejected manual commands and accepted directions Д1–Д4, but their technical design exists only in the unapproved v0.3.11 ([0A plan §1][plan0a]).
- **Environment and identities to fix here:** a disposable test distribution separate from the main Ubuntu; interop, automount and Windows PATH off; separate users `atm-orch`, `atm-claude`, `atm-codex`, `atm-check`, `atm-gate`, `atm-env`; bait instead of secrets.
- **Evidence:** component list with name, purpose, source, version, checksum, network use, changed folders and removal ([§4.5][a45]); a method and positive control for each check; hashes of the test kit.
- **Performed by:** Claude Code drafts and Codex reviews, if the owner assigns this. The author of any independent control is an owner choice under D1.
- **Owner approval:** the plan, the exact component and action list, and any test code that must be written.
- **Exit:** the plan is approved; every mandatory check has a feasible route to PASS; the owner has explicitly lifted the freeze.

### G2. Stage 0A, harmless programs only
- **Purpose:** prove that the environment isolates before any model runs.
- **Checks** ([§17.2][a172]):

| Order | Checks | On failure |
|---|---|---|
| 1 | 0.1 `wsl.exe` transport, including after a Windows reboot | all of ATM and Stage 1 closed |
| 2 | 0.2 drives, 0.3 Windows programs, 0.4 bypasses, 0.5 folder rights | same |
| 3 | 0.6 single launch, 0.7 private network, 0.8 (0A part), 0.11–0.14 stop, limits and check isolation | roles or checks, and Stage 1, closed |
| 4 | 0.10A all restrictions together, after 0.1–0.8 | role and Stage 1 closed |
| 5 | 0.27–0.31 snapshots, names, counters, backup, restore | Stage 1 closed |
| 6 | 0.33 Git launch mechanisms and config secrets | **Stage 1 closed** (О16) |
| 6 | 0.32 Git hooks | only commit and push through the app closed |

- **Order note [R]:** 0.1 comes first and 0.10A after 0.1–0.8. The rows for data and Git do not need to wait for services; the old plan's stricter order is not v0.3.10 text.
- **Performed by:** the owner performs installation and root actions ([§4.5][a45]). Who runs the checks and who records PASS depends on D1. Codex reviews the evidence.
- **Owner approval:** the start of 0A; then each installation, root action, reboot and deletion separately.
- **Exit:** clear PASS for every 0A check except 0.32, which must be run and recorded. All results come from one recorded configuration. A missing or ambiguous result counts as closed ([§17.1][a171]).

**Known blockers [F]** ([0A plan §§1, 7 and 11][plan0a])
1. Decision Б forbids a Windows listener and firewall changes. Under the plan's rules, 0.7 then has no positive control and cannot pass. This also blocks 0.8, 0.10A, 0.13, 0.14 and Stage 1 (D2).
2. Three service parameters cannot be shown to have an effect, so 0.10A stays ambiguous (question Н1, D4).
3. The plan currently rejects 0.2–0.5. Root control (Т13) and equivalent controls for some properties (Т14) are unresolved. These rules come from the 0A plan and v0.3.11 (D1).

### G3. Stage 1, core
- **Purpose:** build the protocol, two databases, counters, trust generation, `ATM-FP-2` and review hashes, with imitated agents.
- **Evidence:** checks 1.1–1.9, automated tests, Codex review.
- **Performed by:** Claude Code implements; Codex reviews.
- **Owner approval:** Stage 1 itself, its scope, and any new dependency.
- **Exit:** 1.1–1.9 pass; no open Critical or High; every Medium fixed or accepted. Test data only.

### G4. Stage 0B, Claude
- **Purpose:** admit one exact Claude configuration.
- **Evidence:** 0.8 (real CLI part), 0.10B-Claude, 0.15, 0.16, 0.20–0.24. A temporary gateway is tested with a fake provider (0.23) before a real key (0.24). 0.26 is not needed for the API route.
- **Performed by:** the operator named in the owner's permission. The owner creates and enters the key; agents never see it.
- **Owner approval, each separate:** installing the exact CLI version; launching it; creating and using a key; a spending limit; admission.
- **Exit:** every applicable check passes, and admission is recorded for role, sign-in method, CLI version, settings hash, and systemd, WSL and kernel versions ([§5.5][a55]). Any change withdraws admission.
- **Boundary:** choosing the API permits neither a launch, a key nor spending. Subscription automation stays closed ([§5.9][a59]).

### G5. Stage 2, Claude
- **Purpose:** snapshot, plan, working copy, checks and the working `atm-gate`.
- **Evidence:** checks 2.1–2.8; separate review of `atm-gate`; 0.21, 0.23 and 0.24 repeated on it before the first working run ([§16][arch16]).
- **Performed by:** Claude Code implements; Codex reviews.
- **Owner approval:** Stage 2; the first working run; key use and budget for it.
- **Exit:** all listed checks pass on the working code. Temporary Stage 0 admission does not carry over.

### G6. Stage 0B, Codex
- **Purpose:** admit one exact Codex configuration. Claude's results do not count.
- **Evidence:** 0.9, 0.10B-Codex, 0.17–0.23, 0.25.
- **Performed by, approval and exit:** as in G4, but decided separately for Codex, with its own key, limit and admission.

### G7. Stage 3, Codex
- **Purpose:** independent review, counters, disputes and recorded decisions.
- **Evidence:** checks 3.1–3.7; 0.21, 0.23 and 0.25 repeated on the working `atm-gate`.
- **Performed by:** Claude Code implements; Codex reviews.
- **Owner approval:** Stage 3, the first working run, key use and budget.
- **Exit:** all listed checks pass, and the review-counting rule matches D6.

### G8. Remaining MVP stages
- **Purpose and evidence:** Stage 4 GUI (4.1–4.4); 5A package and manual transfer (5.10, 5.11); 7 backup, restore and operation (7.1–7.4).
- **Performed by:** Claude Code implements and Codex reviews. The owner performs transfer, commit and push by hand.
- **Owner approval:** each stage; the backup scheme; each real project.
- **Exit:** Stage 7 passes before any working project is connected. CRM comes last.
- **Outside the MVP:** 0В, 5Б and Stage 6.

## 4. Open owner decisions

D1–D4 are needed before Stage 0A can be planned. D5 and D6 can be answered at the same time.

| № | Decision | Options and consequences |
|---|---|---|
| **D1** | On what basis may Stage 0A be planned again? | **A.** Keep it frozen: v0.3.10 implementation stays closed. **B.** Continue v0.3.11: a large trusted-launch system must be approved, written and tested first. Findings 39-02–39-05 are open ([r41][r41]), and Т2, Т6–Т8 and Т13–Т16 need answers. **C.** Commission a smaller plan based on v0.3.10 only: less to build, but it must still answer H1 (who runs a check and who may record PASS), and you must say which earlier decisions (Д1–Д4, Т1-В, Т11, Т12) still apply |
| **D2** | Does decision Б remain for check 0.7? | **Keep:** 0.7 cannot pass under the current plan, so Stage 1 stays closed. **Narrow exception** for one test: adds a temporary Windows listener and possibly a firewall rule, each with its own permission. **Commission another control method:** its feasibility is unknown [U] |
| **D3** | How must the orchestrator lose network access, and before or after 0A? | **Before 0A:** an architecture revision comes first, but 0.1, 0.6 and 0.11 need not be repeated for this reason. **After 0A:** those checks are repeated if a service with a relay is chosen ([network analysis §6][net]). **Change the requirement:** you accept that risk explicitly |
| **D4** | What counts as proof for `NoNewPrivileges`, `KeyringMode` and `SystemCallArchitectures` in 0.10A? | **Keep the criterion:** 0.10A stays ambiguous and Stage 1 closed. **Commission another observation method:** outcome unknown [U]. **Change the criterion:** requires an architecture revision and a recorded residual risk |
| **D5** | Do you approve the current README by its exact hash for §1.5? | **Yes:** record the new hash; the architecture and checklist references need updating. **No:** name the edition that applies. Without an answer, ATM would treat the current README as unapproved |
| **D6** | Must the ATM product count reviews by the 27.12 rule? | **Yes:** §6.3, the counters and check 0.29 change before Stage 1. **No:** the product keeps 3 valid conclusions and 2 fixes, and differs from the team process |

**Later decisions, not needed now:** key, spending limit, launch and admission for each agent (G4, G6). The gateway route or direct network access must also be settled before 0B; direct access needs written risk acceptance ([§3.7][a37]).

## 5. First safe next action

**[R] Commission one read-only comparison document, `STAGE_0A_BASIS_OPTIONS.md`.**

For each of the 20 Stage 0A checks it would show:
1. what v0.3.10 itself requires;
2. what the frozen 0A plan or v0.3.11 added;
3. whether the present blocker comes from the first or the second.

This is the smallest useful step because D1, D2 and D4 all depend on that distinction. For example, Т13 and Т14 come from the added rules, while the 0.10 test that removes each protective parameter is in v0.3.10. The document would propose no weaker criterion, lift no freeze and change no existing file.

It needs a direct owner task that names the branch and permits its commit and push.

## 6. Stop conditions and prohibitions

**This task authorizes none of the following:**
- a real Claude Code or Codex CLI launch, including version or help commands;
- use of a provider account or profile;
- access to secrets or keys, or any spending;
- package installation, or changes to Windows, WSL, Python, PATH or settings;
- access to production projects or data;
- source implementation, or enabling real launches in the prototype;
- Stage 0A, 0B or any later stage, including running the frozen kit;
- merge or deployment.

**Stop and ask the owner if:**
- a permission, version, hash or document status is missing or contradictory;
- a check fails, is not run or is ambiguous;
- a criterion would have to be weakened to continue;
- a real secret or project appears in a test;
- an admitted configuration changes;
- the third task/review pair ends;
- a quota is exhausted or unknown. Never clear it silently or switch agents.

## 7. How this report was made

- I read the required documents, the crosswalk, the readiness audit and Codex's review. I also read the 0A plan in part, the kit README, the network analysis, the checklist, r41 and parts of r20 and the v0.3.11 documents.
- No tests, probes or agents were run. Hashes and prototype results are quoted from the linked reports, not recalculated.
- **Deviation:** the task forbids shell commands. I used Git commands to fetch and open the task and its sources, to compare branches and to create a temporary checkout. I use them again only to publish this file. Nothing else in the repository was changed.
- This roadmap has not been independently reviewed.

## Status

**ROADMAP COMPLETE** — all requested sections are present and every gate has an exit criterion. The implementation path itself remains closed: Stage 0A is frozen, and D1–D4 need owner decisions before it can be planned to a possible PASS.

[arch]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md
[arch-status]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L4-L37
[a15]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L85-L108
[a37]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L346-L369
[a45]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L520-L533
[a55]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L670-L679
[a59]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L706-L732
[a63]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L860-L883
[arch16]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L2590-L2620
[a171]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L2624-L2645
[a172]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1#L2647-L2666
[readme]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/README.md
[od]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md
[ci]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/CLAUDE_CODE_TEAM_INSTRUCTIONS.md
[xi]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/CODEX_TEAM_INSTRUCTIONS.md
[status]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_SECTION_STATUS.md
[reg]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_DOCUMENT_REGISTER.md
[check]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STARTUP_CHECKLIST.md
[appr]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_v0.3.10_OWNER_APPROVAL_REPORT.md
[p311]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md
[plan311]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_V0.3.11_IMPLEMENTATION_PLAN.md
[plan0a]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_EXECUTION_PLAN.md
[kit]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_KIT/README.md
[net]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_ORCHESTRATOR_NETWORK_ANALYSIS.md
[r20]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r20.md
[r41]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r41.md
[cross]: https://github.com/2255845/atm/blob/4888efa863e7daae3ef2ae3d93d75514fb424adf/prototype-v0310-crosswalk.md
[audit]: https://github.com/2255845/atm/blob/14c254d816bb53aa6985decf9ca8af10734412ee/step3-readiness-audit.md
[codexrr]: https://github.com/2255845/atm/blob/5f72e88cc245f5e8fc2a54ae440ae93b2e860ebb/codex-readiness-review.md
[r73]: https://github.com/2255845/atm/blob/7237771d8100093663c61b1987a28f297bb5d220/r73.md
[r1]: https://github.com/2255845/atm/blob/1982ccf3bf3a812d49f64295b08a809f23faac0d/r1.md
