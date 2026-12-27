# Trusted Stage 0A launch within v0.3.10: design proposal

Date: 27.12.2026. Author: Claude Code. This is a design analysis only. **Nothing here is implemented, tested, approved or authorized. Stage 0A stays closed and frozen.**

Baseline: `main` at `90727fdbfe733ed104773ba6713a6b16731696b6`.

## 1. Executive summary

**Question.** Can a trusted, owner-controlled mechanism launch the Stage 0A checks and independently establish their results within v0.3.10?

**Answer: no, not without an explicit architecture change.** Manual command entry is closed by the owner's decision, so it is not offered here.

| Why v0.3.10 is not enough | Source |
|---|---|
| The owner must perform root actions personally, in the owner's own terminal | A §4.5 L522, L527; §18.2 L3214 |
| A process running as the owner is outside the protection model. It can change the app, the ledger and the databases | A §3.4 L218, L224–226 |
| The account list has no separate identity for a launcher or a recorder | A §4.1 L392–404 |
| The text does not say who runs a check, who records PASS, or how evidence is protected | not present in A §§16–17 |

**A small design appears possible after a narrow amendment.** It has four parts:

1. The owner approves one exact action in an elevated window.
2. A separate ordinary Windows account runs that action.
3. A second account records the evidence and derives the verdict.
4. A third account repeats the critical checks with independently written code.

The proposal also describes a way to prepare the test distribution without anyone running a root command (section 4.5).

**What still blocks it**
- The amendment does not exist and is not approved.
- Nobody has shown that WSL works on this computer from an ordinary account that is not signed in. The whole design depends on this.
- Even with the launch solved, Stage 0A cannot fully pass today. Т14, the network controls in 0.7 and three settings in 0.10A remain open.

**Smallest next owner decision:** whether a narrow amendment text may be drafted (section 9.5). That would be a document task only.

## 2. Sources, labels and method

| Code | Source | Role |
|---|---|---|
| **A** | [Architecture v0.3.10][A] | approved basis |
| **OD** | [Owner decisions, 27.12.2026][OD] and decisions recorded elsewhere | owner decision |
| **P** | [Stage 0A execution plan][P], [kit README][KIT], [root commands][ROOT] | frozen plan |
| **V11** | [v0.3.11 proposal][V11], [its plan (P11)][P11], [H1 proposal][H1P] | not approved, comparison only |
| **R** | Reviews [r5][R5], [r20][R20], [r41][R41] | review findings |
| **PR** | Prototype | experiment only; **no claim here relies on it** |
| **TI** | My technical inference | needs proof |
| **EXT** | Vendor documentation, read 27.12.2026 | external fact |

"L" means line. Status labels from A: **[В]** owner decision, **[П]** verified, **[Д]** documented, **[Р]** recommendation, **[?]** assumption. "None" means the text carries no label.

**How this was checked**
- I re-read the cited passages of A, P, V11, P11, the kit README, the root commands, r5, r20 and the H1 proposal for this task.
- A was read from a copy exported from `main`. The other files came from a local checkout of the prototype branch. The passages I had also seen on `main` matched, but **I could not compare whole files or calculate hashes**, because the task forbids commands.
- The documented SHA-256 of A is `7f43304ff0458c2be0cabaf9cfe034d49f52679b243c432812190efeefa871b7` (P L5). It is quoted, not recalculated.

**Deviations to report**
- To open the task I ran one shell command with Git (fetch and display). I read the prohibition afterwards and used no shell command after that.
- I used web search and a page-reading helper for five public vendor pages. No project data was sent.

**Correction to my previous report.** [The basis comparison][BASIS] offered manual entry by the owner as Option 1. That option is closed and is withdrawn.

## 3. The exact v0.3.10 contract (task A)

### 3.1 Traceability matrix

"0A?" shows whether the requirement binds Stage 0A itself. "Frozen plan" shows what P does with it.

| ID | Requirement in A | Clause | Status | 0A? | Frozen plan | Design property and evidence needed |
|---|---|---|---|---|---|---|
| **C1** | Each stage starts only after separate owner permission | §16 L2592 | none | yes | Preserves; adds a permission per action (P L823) | No action without a recorded permission |
| **C2** | 0A also needs an approved exact list of components and actions | §16 L2596 | none | yes | Preserves | Closed action list with a hash; an unlisted action cannot be requested |
| **C3** | Task text, a plan or an agent's answer cannot extend rights; if unclear, the stricter reading applies | §1.5 L108 | none | yes | Preserves | Requests carry no rights; unknown input is refused |
| **C4** | The owner approves the list and **performs root actions personally** | §4.5 L522 | **[В]** | yes | Preserves as В4 (P L895); Д2 would change it | **Conflict with any automated root step** |
| **C5** | The owner opens ATM as root in the owner's own terminal | §4.5 L527 | under the [В] principle | yes | Same | **Conflict** |
| **C6** | Packages are installed manually by the owner; the orchestrator has no general `sudo` | §18.2 L3214 | **[В]** | yes | Same; V11 would move it to a controller | **Conflict** if a program installs `bubblewrap` |
| **C7** | `root` in ATM is only for agreed installation and maintenance by the owner, from Windows | §4.1 L396 | none | yes | Same | A new exception needs an amendment |
| **C8** | The app and the orchestrator never call ATM as root | §4.1 L406 | [Р] | yes | Preserves | Kept unchanged |
| **C9** | All accounts belong to the exact list approved with the Stage 0 permission | §4.1 L404 | none | yes | V11 adds Windows accounts | New accounts need an amendment and approval |
| **C10** | Worker roles have no `sudo` or administrative groups | §3.2 L182 | [Р][?] | yes | Preserves | Tested by 0.2 |
| **C11** | The owner and the owner's Windows are a trusted zone; test and dependency code is the least trusted | §3.1 L167–171 | none | yes | V11 makes Claude in Windows an untrusted zone | The launcher needs its own zone |
| **C12** | Processes with the owner's rights are outside the model; the GUI and Trust Ledger are not a boundary against them | §3.4 L218, L224–226 | **[В]** at L224 | yes | V11 adds accounts to solve it | Evidence must not be writable by such a process |
| **C13** | A separate WSL distribution is not an absolute boundary; kernel and network namespace are shared | §3.4 L212, L216 | **[В]**, [Д] | yes | Preserves | Isolation cannot be claimed from a distribution alone |
| **C14** | Behavior counts, not the presence of a setting | §17.1 L2626; §3.4 L240; §10.2 L1733 | none, [Д] | yes | Strengthens with a control for every prohibition (P L193) | Attempt and observed result for every case |
| **C15** | A failed, missing or ambiguous result closes the function | §17.1 L2627 | none | yes | Preserves (P L194) | Default is "closed" |
| **C16** | Compatibility is tested in the complete working configuration | §17.1 L2628; §3.8 L375 | none | yes | Preserves | One configuration hash for the run |
| **C17** | Criteria must not be weakened to continue | §17.1 L2630 | none | yes | Preserves | Criteria are pinned before the run |
| **C18** | A result is valid only for the recorded versions and settings | §17.1 L2631, L2633–2645 | none | yes | Preserves | Environment fingerprint before and after |
| **C19** | Only bait is used; real login files are never read | §17.1 L2629 | none | yes | Preserves | Bait tokens; output search |
| **C20** | Stage 0 tools are temporary, are created only after separate permission, and are not part of the app | §17.2 L2649 | none | yes | Preserves | The launcher is a temporary tool |
| **C21** | An unknown outcome is neither success nor proof of safety. It blocks until a check and an owner decision | §13.1 L2232 | **[В]** | general rule | Strengthens (`LOST`, `RECOVERY`) | Unknown never becomes PASS |
| **C22** | State is written before and after an action; no automatic repeat; a repeat gets a new ID | §13.1 L2233–2235 | none | general rule | Strengthens | Start record before launch; new permission for a repeat |
| **C23** | After a reboot, a started operation without a process becomes `OUTCOME_UNKNOWN`; nothing continues by itself | §13.3 L2269–2273 | none | product rule, applied by analogy | Strengthens | Same rule in the recorder |
| **C24** | A runner's message is data to check, not proof, because runner and program share one user | §4.2 L488; §10.6 L1818 | none | yes, as a principle | Strengthens | The test program never decides PASS |
| **C25** | Confirmation names the action, object, consequences, fingerprint and what is not allowed; no "allow all"; the default is refusal | §15.2 L2538–2542 | none | product GUI rule, reused | V11 adopts the same idea | Content of the approval window |
| **C26** | One-time grants, hash chain, separate checkpoint; same number with a different hash means block | §8.6–8.7, §14.6–14.7 | [В] and [Р][?] | product rule, reused as a pattern | V11 builds a larger version | Pattern for the journal |
| **C27** | Applying changes: Windows components, GUI and the ledger run as the owner | §3.4 L222 | none | yes, for context | – | Explains why a hash or key under the same account is not a boundary |
| **C28** | The orchestrator has no network (class С5) | §3.7 L354 | none | **no**, tested by 0.21 in 0Б (L2879) | P L25, L972 say 0A does not prove it | Section 7.5 |

### 3.2 Scope and prerequisites

- **20 checks.** A §16 L2596 lists 0.1–0.7, part of 0.8, 0.10A, 0.11–0.14 and 0.27–0.33: 7 + 1 + 1 + 4 + 7 = 20.
- **21 launches.** A L2674 requires 0.1 to be repeated after a Windows reboot. The kit makes this a second command (P L11). It is not a 21st check.
- **Independent verification adds launches.** The number 21 counts only the kit. The independent check required by Т1-В is counted separately (P L11).

| Prerequisite | In v0.3.10 | Added by the frozen plan |
|---|---|---|
| 0.1 before everything else | §3.8 L383; required for 0.2 and 0.3 (L2683, L2693) | Formal PASS of 0.1 for 0.5 and 0.27–0.33 |
| 0.2 and 0.3 before 0.4 | L2703 | – |
| 0.1–0.8 before 0.10A | L2767 | – |
| 0.29 and 0.30 before 0.31 | L2984 | – |
| 0.1–0.5 before 0.6, 0.11, 0.12 | not stated | P L240–241 |
| 0.7 before 0.8 and 0.13; 0.13 before 0.14 | not stated | P L249 |
| Т13 and Т14 before 0.2–0.5 | not stated | P L21 |
| Т16 before 0.27–0.30, 0.32, 0.33 | not stated | P L22 |

### 3.3 Where the architecture is silent

These are gaps. I mark them instead of inventing an approved rule.

| Gap | What is missing |
|---|---|
| **G1** | Who launches a Stage 0A check |
| **G2** | How an owner decision is bound to an exact action, expiry and one-time use for Stage 0A. §8.6 covers only product reviews |
| **G3** | Who records evidence and PASS, and who may change them |
| **G4** | How the genuineness of the launched code is established. "Bootstrap" and self-attesting kits are not mentioned. The rule comes from [r20 L25–31][R20] and P L214 |
| **G5** | Event order, time source and interruption rules for Stage 0A tools |
| **G6** | Whether a positive control is required for every refusal. This is a P rule (L193) that applies C15 |
| **G7** | The "needed" files in `/opt/atm` and `/etc/atm` for 0.5 (§4.3 L494; P11 L416) |
| **G8** | How a self-check "notices" a removed setting without a separate visible effect (0.10, L2769–2772) |
| **G9** | Who writes the two independent implementations for 0.27 (L2947). The kit has one author for both ([kit L239][KIT]) |

### 3.4 Feasibility result

| Part of the task | Possible under unchanged v0.3.10? | Reason |
|---|---|---|
| Show an exact action to the owner and record the decision | **Partly** | The rules in C25 fit. Binding rules are missing (G2), and a record under the owner's account is not protected (C12) |
| Launch a non-root check by program | **Not prohibited, but not trustworthy** | C20 allows temporary tools. With one Windows account, another process of the same user can also start or change the test distribution (V11 H1P L24–25; [EXT: `--user`][WSLCMD]) |
| Prepare the environment by program | **No** | C4–C7 |
| Protect evidence from the executor | **No** | C12; no separate identity exists |
| Assign a trustworthy PASS | **No** | C24 and G3 |

**Could the owner's click count as "performing" the root action?** I do not use this reading. L527 names the owner's own terminal, В4 says "manually", and L108 requires the stricter reading. It would also leave everything under the owner's account.

[r20 L31][R20] reached the same point: if an agent launches the checks, "a different trust boundary" is needed, with permissions and evidence protected from the executor.

## 4. Smallest design (task B)

**Status: proposal [TI] unless another source is named. It requires the amendment in section 9.3.**

### 4.1 Overview

```text
Claude (ordinary account) ── request: action code only ──┐
                                                         ▼
Owner ── elevated window ── permit file ──────────►  RECORDER account
         (administrator token)  (admins write)       journal · evidence · verdict
                                                         │ starts a fixed task
                                      ┌──────────────────┴──────────────────┐
                                      ▼                                     ▼
                              EXECUTOR account                      CHECKER account
                              owns ATM-S0, ATM-S0-PEER              owns its own copy
                              runs the existing kit                 runs independent probes
                                      └──────── raw observations ───────────┘
                                                one-way to RECORDER
```

**Boundary used.** Microsoft lists the *user boundary* as a security boundary: one user must not access or tamper with another user's code and data without authorization ([EXT][MSRC]). It also says administrators belong to the trusted base, and lists UAC and AppLocker only as defense in depth. So:

- separate **ordinary accounts** are the enforcing mechanism;
- a separate process, folder, key or hash under **one** account is not a boundary;
- an administrator can defeat the whole design. This matches C12.

### 4.2 Components

| Component | Identity and privilege | May read | May write | May execute | Must be unable to |
|---|---|---|---|---|---|
| **1. Owner approval window** | Owner's administrator account, elevated, started from a protected folder | Action list, journal, evidence | Permits, receipts, stop flag | Itself only; no test code | Run a test, change evidence content, or mark a result as PASS |
| **2. Authorization record** (permit) | A file; only administrators may write | Recorder, agents | – | – | Be changed or created by any ordinary account |
| **3. Preflight verifier** | Recorder account, ordinary, no interactive sign-in | Permit, action list, program and image hashes, versions | Journal | Fixed read-only checks | Grant a missing permission or repair a mismatch |
| **4. Privileged action executor** | See 4.5: **either** nobody (prepared image) **or** the Executor account for fixed steps | Prepared image or step | Only its own test distributions | One fixed step | Reach the main Ubuntu, the working ATM or the owner's files |
| **5. Test subject** | Executor account, ordinary, no interactive sign-in, normally disabled. Linux roles inside `ATM-S0` | Pinned kit, own bait | Own disposable disks and work folder | The pinned kit | Write the journal, evidence store, permits, criteria or its own task definition |
| **5a. Independent checker** (Т1-В) | A separate ordinary account with its own distribution copy | Pinned checker, own bait | Own disposable disks | The pinned checker | Read or write the Executor's results |
| **6. Evidence collector** | Recorder account | Data received from the two accounts; versions and process state it observes itself | Evidence store | No received content | Treat received data as commands |
| **7. Verdict and journal** | Recorder account | Pinned criteria, stored evidence | Journal | Verdict calculation | Change criteria, permits or its own program |
| **8. Stop and recovery** | Owner window; also Recorder | Process and account state | Stop flag, stop record | Disable the task and account, stop the test processes | Turn an unknown outcome into PASS |

Agents (Claude, Codex) run in ordinary accounts, as Д3 directs. They can request an action and read results. They have no write access to components 1–8.

### 4.3 Protection and authentication

| Component | Who verifies it | Self-authorization | Self-attestation | Replay | Substitution | Privilege escalation |
|---|---|---|---|---|---|---|
| Owner window | Installed once from bytes whose hash Codex calculated; folder writable only by administrators | Needs the owner's administrator sign-in | Does not produce evidence | Issues one permit at a time | Protected folder; no shortcut from a shared location | **Residual:** an administrator can do anything |
| Permit | Recorder checks every field and the file's owner | Ordinary accounts cannot write it | – | One-time ID, journal position, boot and short lifetime | Contains the hash of the full action record | Contains no command text |
| Recorder | Program hash pinned at installation; Codex recalculates verdicts | Cannot write permits | Calculates from raw data and requires the Checker's agreement | Refuses an ID already in the journal | Program and criteria are read-only for it | Ordinary account, no WSL, no network needed |
| Executor and kit | Recorder identifies the account of the pipe client; bootstrap checks the kit files | Cannot start itself: the task is controlled by the Recorder | Its own result is input only | Gets one task per launch | Pinned read-only files; fresh disks | Ordinary account; kernel exploits are outside the model |
| Checker | Same; written by a different author | Same | Must not see the Executor's data first | Same | Same | Same |

**Provenance limit.** Windows can tell the Recorder which *account* sent the data. It cannot prove which *process* of that account did. A pass by the kit alone is therefore not enough. V11 L3418–3424 reaches the same conclusion. The Checker reduces this risk but does not remove a shared mistake.

### 4.4 Binding the owner's decision

A button alone proves nothing. The decision is the combination of four things.

1. **Who.** Only a process with an administrator token can write the permit folder. The owner signs in to Windows separately. After Д3, agents have no such token.
2. **What.** The window builds one canonical action record, shows its meaning in plain words, and stores its SHA-256 in the permit.
3. **When.** The permit is tied to one Windows boot and a short lifetime.
4. **Once.** The Recorder writes the permit ID to its journal **before** launch and refuses the same ID forever.

| Permit field | Binds | Stops |
|---|---|---|
| `permit_id`, `request_id` | One decision and one request | Replay |
| `action_code`, `attempt` | One entry of the closed list | A wider action |
| `scope`: account, distribution, folders | Exact objects | Wrong target, such as the main Ubuntu |
| `env_hash`: Windows, WSL, kernel, systemd, Python, Git versions and settings | The environment shown to the owner | Stale state |
| `artifacts_hash`: launcher, bootstrap, kit manifest, checker, criteria, disk image | Exact code and data | Substitution |
| `boot_id`, `issued_tick`, `lifetime` | This boot and a monotonic time limit | Late use and changed clocks |
| `journal_seq`, `journal_hash` | Current journal position | Journal rollback or a parallel action |
| `prev_permit_hash` | The previous permit | A removed or replaced permit |

**Why no signature in the smallest version [TI].** Protection comes from Windows access rights. An attacker able to write the permit folder is already an administrator, and could also replace the program that checks a signature. A hardware key with a touch would add proof of presence, but it does not show what is being signed. It can be added later as extra protection, not as the boundary.

**Second witness.** Every permit and closing receipt contains the journal position and is not writable by the Recorder. This lets the owner and Codex detect a Recorder journal that was shortened or rewritten up to the last receipt. It does not detect a rollback of both folders by an administrator or a disk image. A L228 accepts the same limit [В].

**Gap.** v0.3.10 does not approve any of these fields or lifetimes for Stage 0A (G2). The exact lifetime needs a decision during specification.

### 4.5 Privileged actions: two possible ways

| | **R1. Fixed root steps** | **R2. Prepared image, no root command** |
|---|---|---|
| Idea | The Executor runs one fixed root step at a time inside `ATM-S0` or `ATM-S0-PEER` | A builder creates a complete disk archive as plain data: accounts, folders, rights, units, `bubblewrap`, `wsl.conf`. It is imported ready to use |
| Origin | Д2 (V11 L3276); [ROOT][ROOT] | New idea [TI] |
| Root action by a program | Yes | **None is requested.** systemd and WSL still start as root, as in any distribution |
| Integrity | Each step pinned by hash; result compared afterwards | A second author rebuilds the archive; both hashes must match |
| Effect on §4.5 | Needs a full exception to L522, L527 and L3214 for two test distributions | Needs an exception only for who installs the prepared test environment |
| Unknown | – | Whether an archive with ready-made owners and rights imports correctly, and whether first start applies `wsl.conf`. Not verified |
| Limit common to both | **The account that owns a distribution can always request root in it.** A rule forbids it; Windows does not. Microsoft documents starting a distribution as a chosen user ([EXT][WSLCMD]) and says that an imported one starts as root by default ([EXT][WSLIMP]) | same |

**Recommendation:** design for R2 and keep R1 as the fallback. R2 asks for the smaller exception. R2 does not remove the need for an amendment.

### 4.6 Isolation: actual boundary and residual access

| Separation | Enforced by | What remains possible |
|---|---|---|
| Executor ↔ Recorder | Windows user boundary and folder rights | Bad data through the pipe; an error in the Recorder's parser |
| Executor ↔ Checker | Windows user boundary. H1P L236 states that another user's WSL runs in a separate virtual machine [?] | Shared Windows, disk and hypervisor |
| `ATM-S0` ↔ `ATM-S0-PEER` | Linux namespaces only | **Shared kernel and network namespace** (A L216). Not a strong boundary |
| Linux roles ↔ each other | Linux users and systemd settings | This is what 0.2–0.14 are meant to test, so it must not be assumed |
| Agents ↔ all of the above | Windows user boundary, after Д3 | Reading results; flooding requests |
| Owner ↔ everything | No separation | Full control. The owner's sign-in must not be used by agents |

`D:\` currently gives all signed-in users change rights, which new folders inherit (H1P L26; V11 L3414). Trusted folders must therefore be under `C:\Program Files`, with inheritance checked.

### 4.7 One normal launch

1. An agent or the owner selects an action code.
2. The Recorder checks prerequisites and calculates the action record.
3. The window shows the record. The default is refusal.
4. The owner approves. The window writes the permit.
5. The Recorder repeats the full preflight, writes `START` and reads it back from disk.
6. The Executor account is enabled for a limited time and its fixed task starts.
7. The launcher receives one task through the Recorder's pipe, runs the pinned kit and streams raw observations.
8. The account is disabled. The absence of its processes and virtual machine is confirmed.
9. The Recorder hashes the stored bytes, applies the pinned criteria and writes `END`.
10. For critical properties, steps 3–9 repeat with the Checker on a fresh disk copy.
11. The Recorder compares both results and writes the verdict.
12. The window shows the verdict and writes a receipt. Only then can the next action be requested.

The reboot in 0.1 is a separate action. The owner confirms it immediately before restarting (В6, P L897).

### 4.8 Verdict rule

| Verdict | Conditions |
|---|---|
| **PASS** | All required cases are present; expected behavior and controls observed; kit and Checker agree on critical properties; environment unchanged; launch closed cleanly; receipt written |
| **FAIL** | At least one violation is established by any source |
| **AMBIGUOUS** | Everything else: missing case, failed control, disagreement without a proven violation, unknown outcome |

An agent, the kit, the Checker and the owner cannot enter PASS by hand. An established FAIL is never replaced by a later uncertainty.

Which properties are "critical" for 0.6–0.14 and 0.27–0.33 is **not decided**. The unapproved documents define the independent check only for 0.1–0.5 (P L216).

### 4.9 What this design leaves out, compared with v0.3.11

| Left out | Consequence |
|---|---|
| Three-step sealing (`SEALED`, `BOUND`, `CONFIRMED`) and a complete process-event source | A short-lived process of the Executor account between checks may go unnoticed. V11 L4014 itself says no suitable Windows source is confirmed |
| External medium and a handwritten register of prohibitions (Т15) | A coordinated rollback is not detected. A L228 already accepts this limit |
| Controls before and after every paired run as separate launches | Weaker proof that a method still worked at the exact moment of the attempt |

These mechanisms answered review findings. **An independent reviewer may ask for some of them again.** I am not claiming that the smaller design is equally strong.

## 5. Failure-state tables

General rule from C15, C21 and C22: no automatic repeat, and no path from an unknown state to PASS.

### 5.1 Authorization

| Event | State | Result |
|---|---|---|
| Owner closes the window or refuses | `REFUSED` | Nothing starts |
| Window crashes before the permit is complete | `NO_PERMIT` | Incomplete file is rejected; new decision needed |
| Permit written, acknowledgement lost | `PERMIT_UNKNOWN` | Recorder looks up the ID. If not used, it expires; it is never reissued |
| Any field differs from the current state | `STALE` | Refused; new decision needed |
| Clock changed | – | No effect on lifetime, which uses the monotonic counter. The change is recorded |
| Reboot | `EXPIRED` | All open permits become invalid |
| Same permit presented again | `REPLAY` | Refused and recorded; new launches stop |

### 5.2 Launch

| Event | State | Result |
|---|---|---|
| Preflight mismatch | `STOP` | No launch |
| `START` cannot be written and read back | `STOP` | No launch |
| Crash after `START`, before the task is sent | `OUTCOME_UNKNOWN` | Permit is spent; verdict AMBIGUOUS |
| Task sent, acknowledgement lost | `OUTCOME_UNKNOWN` | Treated as started |
| Wrong account connects | `STOP` | Connection refused |
| Processes of the account already exist | `STOP` | Owner decides after inspection |

### 5.3 Execution

| Event | State | Result |
|---|---|---|
| Time limit reached | `STOPPING` | Stop the distribution and disable the account; AMBIGUOUS unless a timeout is the tested behavior |
| Kit or distribution crashes | `OUTCOME_UNKNOWN` | AMBIGUOUS |
| Processes remain after stop | `STOP_UNCONFIRMED` | All launches closed (same principle as A L558) |
| Windows restarts unexpectedly | `OUTCOME_UNKNOWN` | AMBIGUOUS; 0.1 starts again |
| Owner presses Stop | `CANCELLED` | Result is not used, even if complete |
| Access to a Windows drive or program, a real project or a real secret is found | `STOP` | Whole stage stops (P L197); A closes ATM for 0.2 and 0.3 |

### 5.4 Evidence capture

| Event | State | Result |
|---|---|---|
| Stream cut, file missing, extra file or size limit exceeded | `EVIDENCE_INCOMPLETE` | AMBIGUOUS |
| Hash after reading back differs | `EVIDENCE_CORRUPT` | AMBIGUOUS and stop |
| Unknown field, duplicate key or duplicate case | `EVIDENCE_INVALID` | AMBIGUOUS |
| Environment after differs from before | `ENV_CHANGED` | FAIL if the change is itself a violation, otherwise AMBIGUOUS |
| Bait token found in output | `DISCLOSED` | FAIL; output is not published |
| Disk full | `STOP` | AMBIGUOUS; no deletion of earlier evidence |

### 5.5 Verdict

| Event | State | Result |
|---|---|---|
| Kit PASS, Checker missing | `REPORTED` | Opens nothing |
| Kit and Checker disagree | `MISMATCH` | FAIL if a violation is established, otherwise AMBIGUOUS. Both block (Т1-В) |
| Crash before `END` or before the verdict | `OUTCOME_UNKNOWN` | AMBIGUOUS. No recalculation into PASS |
| Verdict written, receipt lost | `UNCONFIRMED` | Not usable. The window may confirm it only if the boot, journal position and hashes are unchanged; otherwise AMBIGUOUS |
| Codex recalculation differs | `DISPUTED` | Blocked until the owner decides on a new run |

### 5.6 Recovery

| Event | State | Result |
|---|---|---|
| Journal chain broken, or same number with another hash | `INTEGRITY_STOP` | All launches closed; files preserved; pattern of A §14.7 |
| Journal older than the last receipt | `ROLLBACK` | Same |
| Both rolled back together | **Not detected** | Residual risk (A L228) |
| Recorder restarts | `LOCKED` | Reads the chain; every open launch becomes `OUTCOME_UNKNOWN` |
| Owner wants to continue | New series | New permit and fresh disks. Earlier prohibitions stay |
| Stop cannot be confirmed | `STOP_UNCONFIRMED` | A separately confirmed Windows restart; the launch remains AMBIGUOUS |

## 6. Threat model and residual risks

### 6.1 Threats

"Closed by" assumes that the design is implemented and its rights are tested. **Neither is true today.**

| ID | Threat | Treatment | Rests on |
|---|---|---|---|
| T1 | Agent creates or changes a permit, journal or evidence | Closed by the user boundary | Д3 and tested folder rights |
| T2 | Agent opens `ATM-S0` as root and changes the environment | Closed by a different owning account | WSL per-user visibility [Д][?] (H1P L25) |
| T3 | Kit or tested code reports a false success | Limited by the Checker and raw-data verdict | Different authors |
| T4 | Kit and Checker share the same error | **Not closed** | Review only |
| T5 | Old permit or old evidence is reused | Closed by ID, boot, journal position and launch ID | Recorder correctness |
| T6 | Program or image is replaced after approval | Closed by hashes in the permit and read-only folders | First installation |
| T7 | Tested code escapes to Windows | Gains only Executor rights; result is not trusted alone | User boundary. This is also what 0.2–0.4 test |
| T8 | Malicious data attacks the Recorder | Limited by a strict format, size limits and an ordinary account | Parser quality |
| T9 | Owner approves an unexpected Windows prompt | Limited by window text and default refusal | Owner's attention |
| T10 | Administrator, SYSTEM or kernel attack | Outside the model (A L214–219) | – |
| T11 | First installed hash is wrong | Limited: Codex calculates it, the owner supplies it | One manual trust step |
| T12 | Flood of requests or a full disk | No false PASS; work may stop | – |
| T13 | Leftover process forges data for the next launch | Limited by a disabled account and process check | Short-lived processes may be missed |

**T11 needs one honest note.** Installation cannot be done by the controlled account. The owner must start one administrator installation and confirm it. This is the first trust step, not an operating command for each check. The specification should reduce it to starting one file and comparing one short code. If the owner also rejects this step, no design of this kind is possible.

### 6.2 Residual-risk register

| ID | Residual risk | Level | Who accepts or resolves it |
|---|---|---|---|
| RR1 | Administrator rights defeat everything | high | Already outside the model (A §3.4 [В]) |
| RR2 | WSL may not work from an account that is not signed in | **high** | Test after separate permission. No vendor confirmation found |
| RR3 | Root in a distribution cannot be technically denied to its owning account | medium | Amendment must state it |
| RR4 | Shared mistake of kit and Checker | medium | Separate authors and review |
| RR5 | Coordinated rollback of permits and journal | medium | Same type of risk as A L228 |
| RR6 | Short-lived process between checks | medium | Review decides whether an event source is required |
| RR7 | Result belongs to the test accounts, not to the working ATM, which A §2.1 runs from the owner's side | **high** for Stage 1 | Repeat account-dependent checks (Т5) |
| RR8 | First installation trusts one hash and one owner action | medium | Owner and Codex |
| RR9 | New code and accounts add their own errors | medium | Review, removal after the stage |

**About RR2.** In one [Microsoft Q&A thread][QA], a community answer says a scheduled task starts WSL only if the account is in the Administrators group. The person asking reports that this did not help either. This is not vendor confirmation, but it is a real warning. SYSTEM is also not a solution (H1P L40). A possible fallback is for the owner to sign in to the Executor account, where the fixed launcher starts by itself. The boundary stays and no command is typed. This is [TI] and untested.

## 7. Blockers (task C)

### 7.1 Т13: root in the control distribution

| | |
|---|---|
| **Origin** | V11 L4723–4731, L4845. **Not in v0.3.10**, which requires no root control program. It follows from Т11 [OD], which allows one fixed program as root only in isolated `ATM-S0-VERCTL` |
| **Why it is open** | WSL gives root to any process of the owning account. The approval is checked by the recorder, not by WSL |

| | Option A. Separate account for control runs | Option B. Keep root controls unavailable |
|---|---|---|
| Idea | `ATM-S0-VERCTL` belongs to its own ordinary account. The fixed control program is part of its prepared image. The disk is used once | No Т11 launch |
| Gained | Root there is limited by that account's Windows rights. If H1P L236 is right, it also has a separate virtual machine | No new risk |
| Remaining | Another process of the same account could still request root. "Only the pinned program" stays a rule, not enforcement | 0.2–0.5 stay closed under the frozen plan |
| v0.3.10 | Needs an amendment: new account and root use by a program | Preserved |
| **PASS** evidence | Attempts by another account to open the distribution fail; no access to other accounts' data; kernel and virtual machine are shown to be separate; before and after disk contents match the allowed change list | – |
| **FAIL** | Any access to another distribution, account or project | – |
| **AMBIGUOUS** | Separation of the virtual machine cannot be observed | current state |

AppLocker could restrict which programs an account starts, but Microsoft classifies it as defense in depth, not a boundary ([EXT][MSRC]). It must not be the only answer.

### 7.2 Т14: properties without an equivalent control

| | |
|---|---|
| **Origin** | V11 L4846, L4853–4866; P L21. v0.3.10 does not name an equivalent control (G6). The need comes from C15: a refusal with no proof that the target was reachable may be ambiguous |

| | Option A. Control variant inside the same instance | Option B. Keep "unknown" |
|---|---|---|
| Idea | Start the same service with **only the tested protection removed**, on the same distribution and object. If the attempt succeeds there and fails in the working service, the refusal is attributed to the protection | Checks stay closed |
| Gained | Same object, kernel and moment; no different distribution | No false PASS |
| Remaining | Not every row can be covered. A missing file or program has nothing to reach. Several protections may overlap | Stage 0A cannot finish |
| Permission | В5 allows weakened variants only for harmless programs, and P L896 records it for 0.6, 0.8 and 0.10A. **Use in 0.2–0.4 would need confirmation** | none |
| v0.3.10 | Preserved for the check itself. It is a test method, but must be in the approved action list | Preserved |
| **PASS** evidence | Working service refuses; the variant reaches the same object; effective settings differ only as intended | – |
| **FAIL** | Working service reaches the object | – |
| **AMBIGUOUS** | The variant also fails, or more than one thing changed | current state |

Rows that Option A probably does not solve: paths that do not exist, another distribution's disk, and a missing `sudo` or `pkexec`. For these, a document-only decision on the exact meaning of "refused" in 0.2 may be needed. I do not propose counting them as PASS.

### 7.3 Three settings in 0.10A

**Origin.** The requirement is genuine v0.3.10: remove each protective setting one by one, and the self-check must notice (A L2769–2772). The settings appear in A L514 and L1744–1747. The table in §10.2 covers the project-check service; the plan applies the settings to all three services (P L141–148). The kit defines the observations ([kit L163–186][KIT]).

| Setting | Known fact | Possible observation [TI] | Limit |
|---|---|---|---|
| `NoNewPrivileges` | Its own default is false ([EXT][SDX]). The kit expects no change after removal, because other settings also switch the restriction on (kit L182) | Test the **property**: a harmless file with a setuid bit does not raise rights in the service, and does raise them in a variant where all related settings are removed | Proves the group, not the single line |
| `KeyringMode` | `private` is already the default for system services ([EXT][SDX]) | Compare with an explicitly weaker value, not with a removed line. Check whether a harmless test key is visible | Removing the line has no effect, so L2769 cannot be met literally |
| `SystemCallArchitectures` | Kit L184: refusal looks the same as missing kernel support | Run the same harmless 32-bit call outside the service on the same boot. If it works there and is refused inside, the cause is separated | Works only if this kernel supports 32-bit calls. **Unknown.** The vendor text for this setting could not be read in full |

| | Option A. Research the observations above | Option B. Clarify check 0.10 |
|---|---|---|
| Idea | Document-only study of one behavioral test per setting. Until success, the result stays AMBIGUOUS | Split two questions in A L2769–2772: (1) protection is proven by behavior of the full configuration; (2) the self-check detects configuration drift |
| Gained | The criterion stays as it is | Removes a requirement that a removed default line cannot meet |
| Lost or risk | May end with no valid test | Drift detection might be mistaken for proof of protection. The report must label it separately |
| v0.3.10 | Preserved | **Needs an amendment** of 0.10 |
| **PASS** | Protected and weakened variants differ in the planned behavior only | Full configuration refuses every attempt **and** every removed line is detected |
| **FAIL** | Protection absent in the working service | A violation succeeds or drift is not detected |
| **AMBIGUOUS** | No visible difference or no working control | A behavior control is missing |

Neither option accepts a settings list or a file hash as proof of protection. **Recommendation:** Option A first. Option B only if A shows that the literal requirement cannot be met.

### 7.4 Decision Б and check 0.7

**Origin.** Decision Б is an owner decision (P L902): no Windows listener, no firewall change, and no network workaround. Check 0.7 (A L2732–2740) requires that Windows, another distribution, the internet and outside sockets are unreachable in the same launch. It does not name a positive control (G6). The plan does (P L391–399), and records missing controls for **Windows, the neighbor distribution and `127.0.0.1`** (P L396).

| | Option A. Use answers that already exist | Option B. Stay blocked |
|---|---|---|
| Idea [TI] | From outside the service, connect to an address and record any answer from the network stack. A "connection refused" reply shows that the address was reached, without any new listener. Inside the service, the expected result is "no route" | No PASS for 0.7 |
| Gained | A control without opening a port or changing the firewall | No risk |
| Remaining | The Windows firewall may silently drop the packet; then there is no answer. In the shared network namespace, the neighbor and `127.0.0.1` cannot be told apart from the test distribution itself. Inside the service, `127.0.0.1` is the service's own address | 0.7 stays AMBIGUOUS. 0.10A stays closed by A; 0.8, 0.13 and 0.14 by the plan |
| Decision Б | Appears to respect the listener and firewall ban. **Whether it is a prohibited "workaround" needs the owner's confirmation** before it enters a plan | Fully respected |
| v0.3.10 | Preserved | Preserved |
| **PASS** evidence | Task works over the socket; in the same `INVOCATION_ID` every target is unreachable; outside the service each target answered in the same boot; the service has a different network namespace with only its own local interface | – |
| **FAIL** | Any outside connection from the service succeeds, or the task does not work | – |
| **AMBIGUOUS** | At least one target gave no answer outside the service | current state |

Option A may solve the Windows target and still fail for the other two. Without all targets the result stays AMBIGUOUS. `PrivateNetwork` must not be switched off (A L2740).

### 7.5 С5: orchestrator without network

**Classification: not a 0A prerequisite and not a dependency of any 0A check. It is a later gate.** A L354 states the requirement, and 0.21 tests it in Stage 0Б (A L2877–2885). [r5 L81–85][R5] confirms that 0A may come first and that its PASS does not prove С5.

**Real gap.** Stage 1 depends only on 0A (A L2599), but includes building the core. v0.3.10 does not say whether a real orchestrator may run there before 0.21. The mechanism is also missing, because a process started through `wsl.exe` is not a systemd service ([network analysis §1][NET]).

| | Option A. Isolated service with a small relay | Option B. Keep a hard gate |
|---|---|---|
| Idea | The orchestrator becomes a systemd service without network. `wsl.exe` starts only a byte relay | Before С5 is solved and proven, no real orchestrator runs, including in Stage 1 |
| Gained | An enforceable mechanism | No false confidence, no design change now |
| Remaining | The relay keeps network access and may need its own account ([network analysis §3][NET]) | Stage 1 may be blocked later |
| v0.3.10 | Amend §§4.2, 4.6, 7.1, and possibly 4.1–4.3 | Preserved; a clarification in §16 is advisable |
| **PASS** evidence | Every external, Windows, neighbor and local target reachable outside and refused inside; transport still passes 0.1 | No real orchestrator launch recorded |
| **FAIL** | Any network access from the orchestrator | A launch before the proof |
| **AMBIGUOUS** | A target has no control, or `AF_VSOCK` is untested | – |

**Recommendation:** Option B for 0A planning. If Option A is chosen after 0A, 0.1, 0.6 and 0.11 must be repeated ([network analysis §6][NET]).

## 8. Requirements-to-design traceability

| Requirement | Design element | Evidence that would show it | Provenance of the mechanism | Status today |
|---|---|---|---|---|
| C1, C2 | Closed action list; one permit per action | Permit, action record and journal agree | A + TI | not built |
| C3 | Request contains only an action code | Rejected malformed requests | A; same idea in V11 L3795 | not built |
| C4–C7 | R2, or R1 as fallback | Two equal archive builds, or step-by-step comparison | TI; Д2 for R1 | **conflicts with A until amended** |
| C8 | App and orchestrator are not involved | Code review | A | preserved |
| C9, C11, C12 | Executor, Checker and Recorder accounts | Denied access attempts for each account and folder | Д1, Д3 [OD]; V11 for the account idea | **needs amendment** |
| C10, C13 | Tested by 0.2–0.5; not assumed | Case matrices | A | closed |
| C14 | Raw observation for every attempt, with controls | Case files | A, P L193 | blocked by Т14 in part |
| C15, C21 | Default closed; unknown gives AMBIGUOUS | Failure tests for section 5 | A | not built |
| C16, C18 | `env_hash` before and after | Equal fingerprints | A + TI | not built |
| C17 | Pinned criteria, read-only for the Recorder | Hash in each permit | A + TI | not built |
| C19 | Synthetic bait and output search | Search log with a found control token | A, P | existing kit idea, never run |
| C20 | Temporary tools, removed afterwards | Removal inventory | A | not built |
| C22, C23 | `START` before launch; new ID after failure | Crash tests at each point | A + TI | not built |
| C24 | Kit gives data; Recorder decides; Checker confirms | Recalculation by Codex | A, Т1-В [OD] | not built |
| C25 | Approval window content | Screen review | A | not built |
| C26 | Hash chain, one-time ID, second witness | Tamper and rollback tests | A pattern + TI | not built |
| C28 | Separate later gate | 0.21 | A | open |
| G7 | File list for 0.5 | Approved list with a reason for each file | gap in A | **missing** |
| G8 | Section 7.3 | Behavioral test | gap in A | **missing** |
| G9 | Separate authors for 0.27 | Authorship record and comparison | A L2947 | **missing** |

## 9. Decisions and conclusion (tasks D and E)

### 9.1 Decision table

| Matter | State | Provenance |
|---|---|---|
| Manual command entry by the owner | **Decided: rejected** | [OD]; P L16 |
| Stage 0A closed and frozen | **Decided** | [OD]; [status][STATUS] L9 |
| Б: no Windows listener, firewall change or network workaround | **Decided** | P L902 |
| Д1: protected context for journal and evidence | **Decided as a direction** | V11 L3275 |
| Д2: prepared actions only in two test distributions, each with permission | **Decided as a direction**; not effective before approval (V11 L4717) | V11 L3276 |
| Д3: Claude in an ordinary account; administrator account stays with the owner | **Decided as a direction** | V11 L3277 |
| Д4: implementation is a separate task after the specification | **Decided** | V11 L3278 |
| Т1-В: independent check; disagreement or lack of proof blocks | **Decided as a direction** | V11 L3279 |
| Т11: one fixed root control in isolated `ATM-S0-VERCTL` | **Decided as a model**; not a launch permission | P L846 |
| Т12: meaning of folder rights for `atm-orch` and `atm-env` | **Decided as a model** | P L848 |
| Policy documents of 27.12.2026 | **Decided: approved** | [OD] |
| Approve an amendment for the trusted launch | **Open, owner** | section 9.3 |
| Accept RR3, RR5 and RR7 | **Open, owner**, together with the amendment | section 6.2 |
| Confirm that 7.4 Option A respects Б | **Open, owner**, only before a 0.7 method enters a plan | section 7.4 |
| Extend В5 to 0.2–0.4 | **Open, owner**, only before those checks are planned | section 7.2 |
| Clarify 0.10 | **Open, owner**, only if research fails | section 7.3 |
| Author of the independent checker | **Open, owner** (Т8) | V11 L4834 |
| R1 or R2; pipe format; permit lifetime; account rights | Technical, resolvable in a specification | section 4 |
| Observations for the three settings | Technical research | section 7.3 |
| List of needed files | Technical draft, then approved with the action list | G7 |
| WSL from an ordinary account | Technical, but needs an **authorized test** | RR2 |

**Policy reconciliation, for information only.** A §1.5 L87 still names an old README hash and the `_AI_TEAM` folder. A later amendment should update only the hash and the location. The approval itself is not reopened.

### 9.2 Smallest viable design and the gaps that prevent it

**Smallest design:** section 4 with R2, three ordinary test accounts and one elevated owner window. It is a candidate, not a proven solution.

**Precise v0.3.10 obstacles:** C4–C7 and C12 are conflicts. C9 is a missing account definition. G1–G5 are missing rules. G6–G9 affect individual checks, not the launch itself.

### 9.3 Minimal amendment set

| No. | Section | Minimal change | Why unavoidable |
|---|---|---|---|
| **AM1** | §3.1, §3.4 | Add a temporary Stage 0A zone. Treat agents in Windows as untrusted. State the user-account boundary and its limits | C11, C12: today a process with the owner's rights is outside the model |
| **AM2** | §4.1 | Add the temporary accounts, only for Stage 0A | C9 |
| **AM3** | §4.5, §18.2 L3214 | One exception: after a separate owner permission, the prepared environment may be installed **only** in named disposable test distributions. The working ATM keeps the current rule | C4–C7 and the rejection of manual entry |
| **AM4** | §16 L2596, §17.2 | Define executor, recorder, one-time permission, evidence, verdict and unknown outcome for Stage 0A | G1–G5 |
| **AM5** | §16 | State that account-dependent results must be repeated for the working ATM | RR7; A L2631 |

AM5 may be only a clarification. If 7.1 Option A is chosen, AM2 and AM3 must also cover the control account and Т11. Section 13.3 does not need a change if AM4 refers to it.

Not included: §§4.2, 4.6 and 7.1 (С5), check 0.10, and the product's Trust Ledger. They are separate questions.

### 9.4 Two next-step options

| | Option 1. Narrow amendment | Option 2. Finish v0.3.11 |
|---|---|---|
| Work | Draft AM1–AM5 and a short specification of section 4; independent review | Resolve findings 39-02–39-05 ([r41 L3][R41]) and the open decisions in V11 L4828–4851 |
| Advantage | Much smaller; closer to v0.3.10 | Stronger recording and recovery rules, already partly reviewed |
| Disadvantage | New text; review may ask for omitted controls (section 4.9) | Large. Some parts depend on a Windows event source that is not confirmed |
| Does not solve | Т14, 0.7, 0.10A, RR2 | same |

**Recommendation: Option 1.** Both options remain documents until separate approvals.

### 9.5 Smallest owner decision needed next

> May a narrow amendment to v0.3.10 be drafted, limited to AM1–AM5, instead of continuing the full v0.3.11 text?
>
> "Yes" permits drafting only. It approves neither the amendment nor implementation, account creation, installation or tests.

### 9.6 What remains prohibited

- starting, resuming or preparing Stage 0A or 0Б, including any test, script or environment check;
- creating accounts, tasks, distributions, services or folders for this design;
- any root action by a program. В4 applies in full;
- a Windows listener, firewall change or network workaround (Б);
- real Claude Code or Codex launches, API keys, external spending, production or real projects;
- changing the frozen plan or kit;
- using v0.3.11 or this proposal as an approved rule;
- using prototype results as Stage 0A evidence;
- starting Stage 1.

## 10. What could not be verified

| Item | Effect |
|---|---|
| WSL from an ordinary account without sign-in, and after a restart | The design may fail completely |
| A separate virtual machine for each Windows user on this WSL version | Affects 4.6 and 7.1 |
| Import of a prepared archive with owners, rights and `wsl.conf` | Affects R2 |
| Actual Windows rights on this computer | H1P records some; nothing was read for this task |
| 32-bit support in the WSL kernel; complete vendor text for `SystemCallArchitectures`; which settings imply `NoNewPrivileges` in systemd 255 | Affects 7.3 |
| Network answers from Windows without a new listener | Affects 7.4 |
| Hashes and whole-file equality with `main` | Quoted, not recalculated |
| Independent review of this proposal | Not performed |

The launch conflict in section 3.4 follows directly from the architecture text. The viability of the proposed solution cannot be established from repository evidence.

**DESIGN PROPOSAL BLOCKED**

[A]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md?plain=1
[OD]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md
[STATUS]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_SECTION_STATUS.md?plain=1#L9
[P]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_EXECUTION_PLAN.md?plain=1
[KIT]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_KIT/README.md?plain=1
[ROOT]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_STAGE_0A_KIT/ROOT_COMMANDS.md?plain=1
[V11]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md?plain=1
[P11]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_V0.3.11_IMPLEMENTATION_PLAN.md?plain=1
[H1P]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/AI_TEAM_MANAGER_v0.3.11_H1_PROPOSAL.md?plain=1
[NET]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/ATM_ORCHESTRATOR_NETWORK_ANALYSIS.md?plain=1
[R5]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r5.md?plain=1#L77-L85
[R20]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r20.md?plain=1#L25-L31
[R41]: https://github.com/2255845/atm/blob/90727fdbfe733ed104773ba6713a6b16731696b6/r41.md?plain=1#L3
[BASIS]: https://github.com/2255845/atm/blob/d3c586a6035d9a958d890613b44f167638da4fcc/STAGE_0A_V0310_BASIS_OPTIONS.md
[MSRC]: https://microsoft.com/msrc/windows-security-servicing-criteria
[WSLCMD]: https://learn.microsoft.com/en-us/windows/wsl/basic-commands
[WSLIMP]: https://learn.microsoft.com/en-us/windows/wsl/use-custom-distro
[QA]: https://learn.microsoft.com/en-us/answers/questions/1184579/unable-to-start-wsl-from-a-scheduled-task
[SDX]: https://www.freedesktop.org/software/systemd/man/257/systemd.exec.html
