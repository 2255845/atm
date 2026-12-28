# CODEX — Independent review and amendment plan for ATM founding documents

## Role
Act as an independent architecture and governance reviewer. Review the Astra 6.3 initial architecture audit and prepare a precise, internally consistent amendment plan for the ATM founding documents. You are the reviewer, not the implementation agent.

## 1. Authoritative sources
Use current `main` as the source of truth for approved documents and owner decisions. Review:
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `README.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `AI_TEAM_MANAGER_SECTION_STATUS.md`
- `ATM_DOCUMENT_REGISTER.md`
- `prototype/README.md`
- Approved architecture v0.3.10 and relevant referenced documents
- `audits/ASTRA_6_3_INITIAL_ARCHITECTURE_AUDIT.md`

Respect existing access restrictions. Do not read `_AI_TEAM` if current project rules prohibit access. Verify the current document versions and do not rely solely on historical summaries.

## 2. Owner-approved principles to incorporate

### A. Develop the autonomous local core and GUI before Stage 0A
ATM may develop its local application core and GUI before Stage 0A is passed, strictly isolated from real agent execution.

The initial local product may include task management, task states and lifecycle, roles and permissions, event history, results and diffs, owner decisions, agent emulation, error handling, quota simulation, pause, recovery and blocking scenarios.

Until separately authorized, use synthetic data only. Do not use real Claude or Codex agents, provider accounts, API keys, production projects, real project files, network adapters, Git operations, automatic file transfer or real agent execution.

Simulated tasks, results, errors, quotas and reviews must always be visibly labelled as simulated. They must never be represented as real execution, real quota observations or independent verification.

### B. Preserve mandatory security admission requirements
Local application development does not waive, replace or satisfy any security requirements for real agent execution.

The owner-approved threat model remains ВР-1 = Б. Unknown or unverified mandatory security conditions mean BLOCKED. Stage 0A remains CLOSED/FROZEN unless the owner separately changes that status.

No GUI milestone, successful simulation, prototype test or architecture document can be interpreted as permission to launch real agents. All mandatory admission requirements must be independently evidenced and explicitly accepted before real execution.

### C. Preserve the existing agent-cycle limit
Retain:
- maximum three Claude tasks per cycle;
- maximum three launched Codex reviews per cycle;
- standard sequence T1 → R1 → T2 → R2 → T3 → R3;
- every issued Claude task consumes a slot, including an incomplete task;
- every launched Codex review consumes a slot, including an interrupted, failed or UNRESOLVED review;
- no T4/R4 without a new direct owner instruction;
- no automatic retries, fallback, agent substitution or continuation after the cycle limit.

Do not weaken or silently reinterpret these rules.

## 3. Additional clarifications
1. Separate the local application development lifecycle from the real-agent admission lifecycle.
2. Define explicit boundaries between simulation, emulation, local application testing, real agent execution and independent review of real execution.
3. Ensure simulated evidence cannot be promoted or mistaken for real evidence.
4. A successful local application milestone must not automatically open Stage 0A or authorize the next stage.
5. Every implementation stage, environment change, installation, real agent launch, account connection, use of API keys, access to working project files, spending, PR, merge and deployment remains subject to its own applicable authorization requirements.
6. Preserve owner authority. A roadmap, technical recommendation, positive review or general direction toward implementation is not authorization for an individual action.
7. Keep existing quota exhaustion, unavailable quota data, safe pause, state persistence and prohibition of automatic fallback rules.
8. Distinguish real provider quota information from simulated quota data. Do not invent reset times or treat unavailable quota information as confirmed exhaustion.
9. Keep technical implementation choices open unless explicitly approved. Do not silently make Python/PySide6, SQLite, two databases, direct API integration or replacement of existing CLI architecture mandatory.
10. Preserve v0.3.10 as the currently approved architecture unless a specific amendment is separately approved.

## 4. Required amendment analysis
For every proposed amendment:
- identify the exact existing document and section;
- quote or precisely identify the existing rule;
- explain why it needs modification;
- provide proposed replacement or insertion text;
- identify dependent documents requiring synchronization;
- identify conflicts with v0.3.10 or existing owner decisions;
- classify the change as mandatory, recommended or optional.

Do not modify historical reports to make them appear consistent with new decisions. Do not erase unresolved findings, compliance deviations, blocked conditions or historical evidence. Do not treat all of Astra report section 16 as approved.

## 5. Cycle-limit reconciliation
Pay particular attention to existing cycle rules and Astra's proposed wording. Do not create a second, conflicting counting system. Existing rules for counting issued Claude tasks and launched Codex reviews remain authoritative unless the owner explicitly approves a change.

If the application needs internal counters or additional states, explain how they implement the existing rules rather than replacing them.

## 6. Architecture and security boundaries
Make clear that:
- local application development may proceed independently of real-agent admission;
- security admission remains mandatory;
- ВР-1 = Б remains unchanged;
- unknown means BLOCKED;
- Stage 0A remains CLOSED/FROZEN;
- prototype and simulations do not constitute implementation or admission of v0.3.10;
- the local application must not acquire permissions to real projects, agents, accounts or networks merely because those features are planned for later.

Do not claim that the security problem has been solved.

## 7. Scope restrictions
This is a documentary review and amendment-planning task only.

Do not:
- modify source code;
- modify approved architecture documents directly;
- modify README, owner decisions, document register or status files;
- create or modify implementation plans as if they were approved;
- open Stage 0A;
- install packages or change Windows, WSL or Linux environments;
- create accounts or connect provider accounts;
- launch real agents;
- use API keys or incur spending;
- access production data or working project files;
- create a PR, merge or deploy.

You may create a dedicated working branch and publish only the Codex task prompt and final review report, in accordance with existing publication rules.

Browser use for permitted research and GitHub web/API operations is authorized. Do not use browser JavaScript, scripts, console/DevTools, extensions or automation. Do not use shell, CLI or terminal commands.

## 8. Required deliverables
Publish a Markdown report containing:
1. Executive conclusion.
2. Exact list of documents requiring amendments.
3. Amendment matrix: document, section, current rule, proposed change, rationale and dependencies.
4. Full proposed replacement/insertion text for every change.
5. Synchronization map for dependent documents.
6. Compatibility assessment against v0.3.10.
7. Explicit list of Astra section 16 proposals that must NOT be accepted automatically.
8. Unresolved questions requiring an owner decision.
9. Risks of conflicting or duplicated rules.
10. Proposed order of document updates and subsequent independent verification.
11. Confirmation of scope restrictions and any compliance deviations.

## 9. Required final status
Choose one:
- READY FOR OWNER APPROVAL — amendment plan is internally consistent and complete;
- CHANGES REQUIRED — specific unresolved problems remain;
- BLOCKED — a necessary source or decision is unavailable.

Do not implement the amendments. READY FOR OWNER APPROVAL is not permission to modify founding documents.

All additional questions, decisions and permission requests must be presented to the owner in ordinary chat text, not through GitHub Issues, PRs or separate documents. The owner alone decides whether to approve the amendment plan and authorize its implementation.
