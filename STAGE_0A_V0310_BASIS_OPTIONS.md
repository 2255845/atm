# Stage 0A checks compared with approved v0.3.10

Date: 27.12.2026. Author: Claude Code. This is a document comparison only. **Stage 0A is closed and frozen. This report does not lift that restriction and authorizes no action.**

**Main result.** v0.3.10 and the frozen plan list the same 20 checks, but the plan adds many conditions. Several blockers come only from those additions. The first real choice is who may run the checks. v0.3.10 allows a procedure in which the owner enters the commands, and the owner has rejected that. Without it, a changed architecture must be approved first.

Labels: **[F]** fact in a source, **[O]** owner decision, **[R]** my recommendation, **[U]** unknown. "L" means line. "A" is the architecture, "P" the frozen 0A plan, "P11" the v0.3.11 plan, "V11" the v0.3.11 proposal.

## 1. Authority and exact baseline

Current `main`: `90727fdbfe733ed104773ba6713a6b16731696b6`. This commit fixes the exact text of every source below.

| Source | Role | SHA-256 stated in the repository |
|---|---|---|
| [README.md][readme] | canonical rules | `ac6490d569bb268e2f2cd21e7f1068d1a59005edc8974b0451484e4b0aff4be5` ([crosswalk][cross]) |
| [OWNER_DECISIONS…][od] | owner decisions, 27.12.2026 | not stated |
| [Architecture v0.3.10][A] (A) | approved | `7f43304ff0458c2be0cabaf9cfe034d49f52679b243c432812190efeefa871b7` ([P L5][P]) |
| [Section status][status], [register][reg], [checklist 1.3][check] | status and navigation | not stated for this commit |
| [Stage 0A plan][P] (P), [kit README][kit] | frozen, historical | not stated for this commit |
| [v0.3.11 proposal][V11] (V11) | not approved | `305bf3c8e49bc7f41cf38360846833ca7d3b381d12d199e5566d484c3945394a` ([r41][r41]) |
| [v0.3.11 plan][P11] (P11) | not approved | `037e512dcf97bf08324efed8edc6246170fc17119d48411b57d652a93028fd8b` ([r41][r41]) |

**Gap.** You asked for the exact SHA of every document. Calculating them needs a shell command, which this task forbids. The hashes above are quoted, not recalculated.

**State of Stage 0A [F].** "Closed and frozen; do not run" ([status L9][status]). The [register §5][reg] also forbids using its materials as a basis for the prototype without a separate owner decision.

### Documentation inconsistencies

1. **README hash.** A §1.5 L87 still names `B171C2BC…C996` and the `_AI_TEAM` folder. The README on `main` has another hash. The current README is already approved, so no new approval is requested. [R] Later, make one small correction in A §1.5 and the [checklist][check] L27 and L31: the hash and the canonical location only.
2. **Review counting.** A L3215 and check 0.29 do not count an attempt with proven absence of a valid conclusion. The [27.12 rule §2][od] counts every started review. The maximum numbers are otherwise the same. [R] Fix the wording that 0.29 must test before any new 0A plan is approved.

## 2. Scope: are the 20 checks the same?

**Yes [F].** A §16 L2596 gives 0.1–0.7, part of 0.8, 0.10A, 0.11–0.14 and 0.27–0.33. That is 7 + 1 + 1 + 4 + 7 = **20**. P L11 has the same list.

| Difference | Explanation |
|---|---|
| The kit has 21 commands | 0.1 runs twice: before and after a Windows reboot. A L2674 already requires the repeat |
| 0.8 | 0A covers only a harmless command. The real Claude part belongs to 0Б (A L2746) |
| 0.10 | 0A covers only 0.10A. 0.10B needs real agents (A L2768) |
| 0.9 | not in 0A; it needs the real Codex CLI (A L2757) |
| 0.15–0.26, 0.34–0.37 | 0Б and 0В, not 0A |

## 3. Check-by-check matrix

### 3.1. Blockers that apply to every check

| Code | Blocker | Source | Type |
|---|---|---|---|
| **G1** | Stage 0A is frozen | [status L9][status], [register §5][reg] | current project status |
| **G2** | No separate permission and no approved exact list of components and actions | A L2592–2596, §4.5 | **genuine v0.3.10 requirement** |
| **G3** | H1: no accepted rule for who runs a check and how a PASS is proven genuine | [r20 L25–31][r20], P L16 | open High review finding, plus an owner decision against manual commands |
| **G4** | For 0.1–0.5: an independent second check (НК), its account and author, and a register of prohibitions (Т7, Т8, Т15) | P L236–239, V11 §19.17 | direction Т1-В is an owner decision; the detailed mechanism is **unapproved** |

The matrix below lists only additional blockers.

### 3.2. Requirements compared

"Stricter" means that the plan includes the v0.3.10 requirement and adds to it.

| Check | v0.3.10 requirement (A) | Added by the plan, v0.3.11 or later decisions | Result |
|---|---|---|---|
| **0.1** `wsl.exe` transport | L2670–2678: start as `atm-orch`; Cyrillic, 800 KB, chunks; 20 runs in a row with matching hashes; every break detected; repeat after reboot; interop stays off | Three series of 20; attempts to start `cmd.exe`; 60-second hang limit; a paired independent run on each side of the reboot (P L282–285) | Stricter |
| **0.2** Windows drives | L2680–2688: every role and service × path × method is refused; no root. Needs 0.1 | `9p`, raw disk devices, four ways to gain root; a control for every case (P L301; P11 А.5) | Stricter |
| **0.3** Windows programs | L2690–2698: path, copy, format registration and interop socket all refused; no trace. Needs 0.1 | `/init`; both states of a neighbour distribution; a control for each method (P L320) | Stricter |
| **0.4** bypasses | L2700–2708: links, `/proc`, `/mnt/wsl`, `/mnt/wslg`, namespaces, foreign sockets refused; only descriptors 0, 1, 2. Needs 0.2 and 0.3 | `/run/WSL`; a fixed list of 6 sockets; a control for each case (P11 А.2) | Stricter |
| **0.5** folder rights | L2710–2718: read, create, change, delete in every folder of table 4.3; every cell matches | 14 objects, 336 cells and 8 extra reads; Т12 interprets unclear cells; needs 0.1 PASS (P L353–360) | Stricter; Т12 also **clarifies** |
| **0.6** single launch | L2722–2730: 50 connections; barriers removed one by one; one instance only | Several waves of 50; needs 0.1–0.5 PASS (P L372–377) | Stricter |
| **0.7** private network | L2732–2740: task works over the socket; internet, Windows, another distribution and outside sockets refused **in the same run** | A successful control for **every** address; 0.6 PASS; no Windows listener (decision Б) (P L391–399) | Stricter evidence rule |
| **0.8**, 0A part | L2742–2751: harmless command works in bubblewrap; extra namespace types refused; system policy not weakened | A variant without the restriction as control; needs 0.7 PASS (P L410–417) | Stricter |
| **0.10A** | L2764–2773: normal task and all applicable attempts in one run; **remove each protective parameter one by one**; removal is noticed. Needs 0.1–0.8 | For each parameter: right variant, only that setting changed, and a defined observation changed. CLI-specific attempts go to 0Б (В3) (P L434–437; [kit L153–186][kit]) | Core requirement identical; proof method stricter |
| **0.11** stop the tree | L2775–2783: cancel, break, timeout; `populated` 0; early restart refused | 10-process tree; 0.1–0.5 PASS, then 0.6 performed (P L448–455) | Stricter prerequisites |
| **0.12** hung runner | L2785–2793: time limit works; no false "cancelled"; terminate from Windows | Test limits 30 + 15 seconds, plus 10 for checking; 0.1–0.5 PASS, then 0.11 performed (P L467–474) | Stricter prerequisites |
| **0.13** project checks | L2795–2803: hostile test code cannot read, change T1 or leave traces | Needs 0.5–0.7 PASS (P L486) | Requirement identical; prerequisites stricter |
| **0.14** resource limits | L2805–2813: every limit of §10.3 works, including file-system memory | Response test every second; needs 0.13 PASS (P L505–512) | Stricter |
| **0.27** snapshots | L2941–2949: all §9.3 vectors match in **two independent implementations**; every substitution found; no hidden content in ATM | 39 counted vectors; 0.1 PASS; Т16 (P L524–531, L244) | Stricter prerequisites. **The kit's evidence is weaker** (see 3.4) |
| **0.28** names on D: | L2951–2959: accepted names return unchanged; forbidden names refused before disk access | 210 sample names; volume settings must be readable; 0.1 PASS; Т16 (P L245, L548) | Stricter |
| **0.29** counters | L2961–2969: the limit holds at every failure point | Every write point listed; 0.1 PASS; Т16 (P L562–570) | Stricter prerequisites |
| **0.30** paired copy | L2971–2979: only a complete consistent pair is accepted; interruption after each of 10 steps | More interruption points; 0.1 PASS; Т16 (P L581–588) | Stricter |
| **0.31** restore | L2981–2989: no old right or extra cycle returns. **Needs 0.29 and 0.30** | Five first-setup refusals; 0.1 PASS; Т10-Б (P L600–607) | Stricter; the 0.29/0.30 prerequisite is identical |
| **0.32** Git hooks | L2993–3001: all 28 events and all levels found; none started; correct exit codes | Seven fixed locations; direct control; trace; 0.1 PASS; 0.33 performed first; Т16 (P L619–627, L671–702) | Stricter |
| **0.33** other launch mechanisms | L3003–3011: all mechanisms of §12.3 found; nothing started or disclosed | 17 groups on five levels; an unknown key stops the operation; encoded searches; 0.1 PASS; Т16 (P L638–646, L717–777) | Stricter |

No check is absent from v0.3.10. **Order:** A L383 says to run 0.1 "before everything else". It does not say that 0.27–0.33 need 0.2–0.5.

### 3.3. Additional blockers and valid evidence

| Check | Additional blocker | Type of blocker | Evidence and control needed |
|---|---|---|---|
| **0.1** | Tests Г-07 and Г-71 of the trusted system (P L236) | Unapproved addition | 20 consecutive runs with hashes; each break; the same after a recorded reboot; proof that interop was off |
| **0.2** | Т13 (cannot confine root in the control distribution); Т14 (no equivalent control for some cases) (P L21, L929–930) | Unapproved additions under the Т1-В direction | Full role × path × method table; mount list; proof that each target exists |
| **0.3** | Т13, Т14 | same | Same table; proof that the harmless Windows program leaves a trace when it does start |
| **0.4** | 0.2 and 0.3 not passed | **Genuine v0.3.10** | Bait readable by its owner; refusal by each route; descriptor list |
| | Т13, Т14 | Unapproved additions | |
| **0.5** | v0.3.10 does not list the "needed" files in `/opt/atm` and `/etc/atm` (A L494; P11 L416) | **Genuine gap in v0.3.10** | Approved file list; full matrix with allowed **and** refused actions |
| | Т13 for 54 cells | Unapproved addition | |
| **0.6** | 0.1–0.5 PASS (P L240) | Plan addition | Launch log with times and `INVOCATION_ID`; each barrier tested alone |
| **0.7** | Decision Б: no listener or firewall change. The plan needs a control for every address (P L391–399, L902) | Owner decision applied through a plan evidence rule | Working exchange and all refusals in one `INVOCATION_ID`; proof that each target could answer |
| **0.8** | 0.7 PASS (P L410) | Plan addition; **not in v0.3.10** | Namespace type × variant table; system policy before and after |
| **0.10A** | 0.1–0.8 not passed | **Genuine v0.3.10** | One final configuration with its hash; one run; a result for each removed parameter |
| | Н1: three parameters have no reliable observation (P L925, L940) | Consequence of a v0.3.10 requirement; the exact criterion is a kit choice | |
| **0.11** | 0.1–0.5 PASS (P L241) | Plan addition | Process list before and after; `populated` over time, read by `atm-orch` |
| **0.12** | 0.1–0.5 PASS (P L241) | Plan addition | Monotonic times; state log; no process after termination |
| **0.13** | 0.5–0.7 PASS (P L486) | Plan addition | Attempt table; T1 fingerprints before and after; next run finds nothing |
| **0.14** | 0.13 PASS (P L505) | Plan addition | Cause of stop for each limit; proof that Windows and ATM kept responding |
| **0.27** | Т16 (P L244, L932) | Unapproved addition | Vector table from two **independent** implementations; search for bait |
| **0.28** | Т16; possible administrator rights to read volume settings (P L548) | Unapproved addition; test method | Input, rule decision, returned name and file ID on the real D: volume |
| **0.29** | Т16 | Unapproved addition | Result at every write point; counters before and after |
| **0.30** | Т16 | Unapproved addition | Result for every step and every distorted pair |
| **0.31** | 0.29 and 0.30 not passed | **Genuine v0.3.10** | State before and after every case, including lost replies and changed hashes |
| | Т9 and Т10: the kit's highest result for 0.29 and 0.30 is `REPORTED`, not PASS (P L248) | Unapproved addition | |
| **0.32** | Т16; 0.33 performed first (P L243) | Unapproved additions | Event × location table; proof that control hooks leave traces when started directly |
| **0.33** | Т16 (P L242) | Unapproved addition | Mechanism × level table; the same direct control; search of all outputs for bait |

A failed, missing or ambiguous result closes the function under v0.3.10 itself (A L35, L2627). This is not a plan addition.

### 3.4. Evidence problem not listed as a blocker

A L2947 requires two **independent** implementations for 0.27. The kit README says that one author wrote both, and that their agreement is weaker than an independent check ([kit L239][kit]). [R] A new plan should name separate authors.

## 4. Focused analysis of D1–D4

### D1. Earlier owner decisions

**Documented as accepted on 26.12.2026 [O].** None of them approves v0.3.11 or permits work (V11 L3281, L4822; P L846–848).

| Decision | Recorded content | Source |
|---|---|---|
| **Д1** | separate protected context for the log and evidence, out of reach of the tested code | V11 L3275 |
| **Д2** | a controller performs prepared root steps, only in `ATM-S0` and `ATM-S0-PEER`, each with separate permission | V11 L3276 |
| **Д3** | Claude Code runs from an ordinary account; the administrator account stays with the owner | V11 L3277 |
| **Д4** | implementation is a separate task after the specification is agreed | V11 L3278 |
| **Т1-В** | the kit stays; a separate independent check confirms critical properties; disagreement or missing proof blocks | V11 L3279 |
| **Т11** | one fixed control program may run as root only in isolated `ATM-S0-VERCTL`, confirmed before each run | P L846 |
| **Т12** | interpretation of folder rights for `atm-orch` and `atm-env` | P L848 |

**Two limits on this evidence**
- These decisions are recorded in the frozen plan and the unapproved v0.3.11 documents. They are not in the [27.12 decision file][od].
- Д1 and Д3 are recorded more generally, or differently, than the [questions first offered][h1p] (L284–287). For example, Д3 offered to leave Claude in the administrator account for 0A. I use the later recorded text and do not interpret it further.

**The central conflict [F]**
- A §4.5 L522 is an owner decision in v0.3.10: the **owner** performs root actions. В4 confirms this and applies fully until v0.3.11 is approved (P L895).
- r20 describes a procedure that fits v0.3.10: the owner enters all commands and keeps an independent record ([r20 L31][r20]). The H1 proposal calls it the only compatible one (L31).
- The owner rejected manual command entry (P L16). Д2 replaces it, but only after v0.3.11 is approved.

**Genuinely undecided:** whether that rejection still stands if the aim is to use v0.3.10 without a new architecture. If manual entry is accepted, the owner must also say whether Д1, Д3 and Т1-В apply to that route.

This corrects my [roadmap][road], D1 option C. A smaller v0.3.10-only plan is possible only if the owner accepts manual entry.

**Smallest decision:** see section 6.

### D2. Decision Б

- **Origin [F]:** review [r5][r5], M3 (L55–63), asked the owner to permit an exact listener or accept the block. On 26.12.2026 the owner chose the prohibition (P L902).
- **Scope [F]:** it forbids a Windows listener, firewall changes and network workarounds. It records the result: without a positive control, 0.7 is ambiguous, and 0.8 and 0.10A are blocked.
- **Relation to v0.3.10:** Б limits a **test method**. It does not change the requirement that the service cannot reach Windows. The text of 0.7 does not name a positive control. That rule comes from P L193, but it applies the v0.3.10 principle that an ambiguous result is not a pass.
- **Wider problem [F]:** controls are missing for **three** targets: Windows, the neighbour distribution and `127.0.0.1` (P L396). Allowing only a Windows listener would therefore not be enough.
- **Later effect [U]:** 0.21 in Stage 0Б explicitly needs a local Windows service (A L2880). No document says whether Б also applies there.

**Smallest decision:** none is needed to choose the planning route. Before a new plan is approved: keep Б, or commission a document-only search for a control method for all three targets. While Б stays without a valid method, Stage 1 stays closed.

### D3. Orchestrator without network

- **Architecture requirement [F]:** the orchestrator has no network (A §3.7 L354). Check 0.21, in Stage **0Б**, confirms it (A L2879–2883).
- **Not a Stage 0A requirement [F]:** no 0A check tests it, and a 0A PASS does not prove it (P L972).
- **Unapproved proposal:** a systemd service with `PrivateNetwork` and a small relay ([network analysis §§3–4][net]). It is a candidate, not a decision.
- **Exact open design choice:** which mechanism removes the network from a process started by `wsl.exe`, and how the Windows connection then reaches it. The proposed variant would change A §§4.2, 4.6 and 7.1. Also open is whether a real orchestrator may run in Stage 1 before 0.21 ([r5 L85][r5]).

**Smallest decision:** whether to commission that architecture proposal before or after 0A. It does not block 0A planning. If the relay design is chosen after 0A, 0.1, 0.6 and 0.11 must be repeated ([analysis §6][net]).

### D4. The three systemd parameters

| Parameter | In v0.3.10? | Why the kit cannot show its effect |
|---|---|---|
| `NoNewPrivileges` | Yes: A L514 and L1744 | other settings probably cause the same restriction |
| `KeyringMode=private` | Yes: A L1747, for project checks | it is already the default |
| `SystemCallArchitectures` | The measure is there ("native architecture only", A L1745), but not this name | refusal cannot be separated from missing kernel support |

- **Required by v0.3.10 [F]:** remove each protective parameter one by one, and the self-check must notice (A L2769–2772). Behavior must be tested, not the presence of a setting (A L240, L1733, L2626).
- **Introduced by the kit [F]:** the exact three-part proof, the chosen observation for each parameter, and the result "ambiguous" when none exists ([kit L153–186][kit]).
- **Scope difference:** A §10.2 lists the last two measures for the project-check service. The plan also applies them to the agent services (P L146–148 and the kit).
- **Unclear in v0.3.10 [U]:** it does not define how a self-check "notices" a removed parameter that has no separate visible effect.

So the dispute is not only a plan addition. Dropping the frozen plan would not remove it.

**Smallest decision:** none now, because 0.10A comes after 0.1–0.8. Before a new plan is approved, commission a document-only search for a valid observation of each parameter. If none exists, 0.10A and Stage 1 stay closed unless the owner approves an architecture change.

## 5. Options for the next planning step

Both options produce documents only. **Neither lifts the freeze or authorizes a run.** Lifting the freeze and permitting each action are later, separate decisions.

| | Option 1. Plan on v0.3.10 with the owner as operator | Option 2. Finish the trusted-launch design |
|---|---|---|
| **Idea** | The owner enters commands and keeps an independent record. Agents stay stopped during tests and only analyze results later | A controller and a separate recorder run and record the checks |
| **Architecture** | Fits the current §4.5 | Fits only after the owner approves a new revision; until then v0.3.10 applies |
| **Prerequisites** | Owner accepts manual entry and says how Д1, Д3 and Т1-В apply. A new exact component and action list, a revised test kit and a Codex review | Close findings 39-02–39-05 ([r41 L3][r41]). Decide У (approval), Т2, Т6–Т8 and Т15. Resolve Т13 and Т14 before 0.2. Then write, review and test the system before 0A |
| **Evidence of a genuine PASS** | Owner's own record of the check, run ID, final output, exit code and hashes ([r20 L31][r20]) | Protected log, independent second check and registered result |
| **Consequences** | Less to build. More work for the owner, and protection depends on the owner's care. A process with the owner's rights stays outside the protection model (A L212–218) | Less typing, but much more code, accounts and approvals. Its isolation is untested |
| **Not solved** | D2, D3, D4 and the file list for 0.5 | the same |

**[R]** Choose Option 1 only if you are willing to enter the commands yourself. It uses the approved architecture and needs less new code. If you are not, Option 2 is the remaining documented route. No security control should be weakened in either option.

## 6. Conclusion

**Already decided**
- v0.3.10 is the approved basis; v0.3.11 is not approved.
- Stage 0A stays closed and frozen.
- Decision Б, directions Д1–Д4 and Т1-В, and the models Т11 and Т12 are recorded, within the limits in section 4.
- The current README is approved. Only the old hash in A §1.5 needs a later correction.

**Genuinely open**
- Who may run Stage 0A, and how evidence is protected (D1).
- A valid control for three network targets in 0.7 (D2).
- The list of needed files for 0.5, and independent authors for 0.27.
- How to observe three parameters in 0.10A (D4).
- The orchestrator network design (D3). This is not a 0A blocker.

**Single smallest next owner decision**

> For a new Stage 0A **plan** only: do you agree to enter the test and root commands yourself and keep an independent record, as r20 describes?
>
> **Yes** → Option 1 may be drafted. **No** → the earlier refusal stands, and Option 2 is the route.
>
> Neither answer opens Stage 0A.

## 7. Method and limits

- I read the architecture from a copy of `main` exported earlier. I read the frozen plan, kit README, checklist, status, register, r41 and the v0.3.11 plan header from `main` in the previous task.
- The middle part of the frozen plan, the v0.3.11 texts, r5, r20 and the H1 documents came from my local checkout of the prototype branch. Passages that I had also seen from `main` matched, but I could not compare whole files without a shell command.
- **Deviation:** to open this task I ran one shell command with Git: it fetched the repository and displayed the prompt, commits and changed files. After reading the prohibition I used only file reading, searching and writing.
- No test, probe, kit, installer or agent was run. No secret or project data was read. Nothing was committed or pushed, and no repository file was changed.
- This comparison has not been independently reviewed.

**BASIS COMPARISON COMPLETE**

[readme]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/README.md
[od]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md
[A]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1
[status]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_SECTION_STATUS.md?plain=1#L9
[reg]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_DOCUMENT_REGISTER.md?plain=1#L41-L49
[check]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STARTUP_CHECKLIST.md?plain=1
[P]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_EXECUTION_PLAN.md?plain=1
[kit]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_KIT/README.md?plain=1
[V11]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md?plain=1
[P11]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_V0.3.11_IMPLEMENTATION_PLAN.md?plain=1
[h1p]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_v0.3.11_H1_PROPOSAL.md?plain=1#L280-L287
[net]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_ORCHESTRATOR_NETWORK_ANALYSIS.md
[r5]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r5.md?plain=1#L55-L87
[r20]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r20.md?plain=1#L25-L31
[r41]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r41.md?plain=1#L3
[cross]: https://github.com/2255845/atm/blob/4888efa863e7daae3ef2ae3d93d75514fb424adf/prototype-v0310-crosswalk.md
[road]: https://github.com/2255845/atm/blob/8385c9f90b07662b41f50647726745ba49d249da/V0310_IMPLEMENTATION_ROADMAP.md
