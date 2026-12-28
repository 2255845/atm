# CLAUDE — Prepare a synchronized draft amendment package for ATM founding documents (based on Codex R52)

## 1. Assignment and role

Prepare a complete, internally consistent **draft amendment package** for the ATM founding documents, based on the Codex R52 report and the owner-approved principles A–C.

You are the document editor for this task. Do not decide unresolved architecture or security questions on the owner's behalf. Do not treat the Codex report's READY FOR OWNER APPROVAL status as owner approval of its proposed text.

The owner has already approved the following principles:
- local ATM core and GUI development may proceed before Stage 0A, strictly with synthetic data and without real agent execution or real project access;
- mandatory security admission requirements remain in force; ВР-1 = Б remains; unknown mandatory conditions mean BLOCKED; Stage 0A remains CLOSED/FROZEN;
- the existing limit of three issued Claude tasks and three launched Codex reviews per cycle remains, with the established counting semantics and no automatic retries/fallback.

This assignment authorizes preparation of draft documents only. It does not authorize their approval, publication to main, implementation, Stage 0A, environment changes or real agent execution.

## 2. Source documents

Use current `main` as the authoritative baseline for approved documents and owner decisions. Read and reconcile:
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `README.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `AI_TEAM_MANAGER_SECTION_STATUS.md`
- `ATM_DOCUMENT_REGISTER.md`
- `prototype/README.md`
- approved architecture v0.3.10, its changelog and applicable referenced documents
- Astra 6.3 initial architecture audit:
  `audits/ASTRA_6_3_INITIAL_ARCHITECTURE_AUDIT.md`
- Codex R52:
  `audits/r52.md` on branch `audit/codex-founding-documents-amendment-plan`

Respect all existing access restrictions. Do not read `_AI_TEAM` if prohibited. Verify exact current source text and revision; do not rely solely on summaries or R52 quotations.

## 3. R52 is a proposal, not an instruction to copy blindly

Use R52 as the principal amendment proposal, but independently verify every cited section, line, dependency and existing rule against the authoritative sources.

Do not copy the full R52 text mechanically. Identify:
- inaccurate or stale references;
- proposals that duplicate existing owner decisions;
- text that would create a second or conflicting rule;
- changes that unintentionally alter v0.3.10;
- technical requirements not yet proven;
- proposals that need a separate owner decision.

Preserve unresolved findings, compliance history, blocked conditions and historical reports. Do not rewrite history to make documents look consistent.

## 4. Required content

### 4.1 Separate the two lifecycles
Make the distinction explicit between:
1. development and testing of the local ATM application using synthetic data only;
2. admission and execution of real Claude/Codex tasks.

Local product development may include task management, state transitions, roles, event history, results/diffs, owner decisions, emulation, simulated quotas/errors, pause and recovery scenarios.

It must not use real agents, provider accounts, API keys, production or working project files, network adapters, Git operations, automatic transfer or real execution unless separately authorized at a later stage.

Simulated events and evidence must be persistently and visibly labelled SIMULATED and must never be treated as real execution, real quota observations, or independent reviews.

### 4.2 Preserve security admission
Retain ВР-1 = Б, mandatory independent evidence, unknown = BLOCKED, and Stage 0A CLOSED/FROZEN. Do not imply that GUI delivery, local tests, emulation, or this document package resolves any security blocker.

Do not silently approve AM1–AM5, VAR-1, a physical Linux machine, a WSL plugin, a new observer, a replacement runtime or any other security architecture.

### 4.3 Preserve cycle limits and counting semantics
Keep the existing three-Claude-task / three-launched-Codex-review limit and standard T1/R1/T2/R2/T3/R3 sequence.

Maintain the established rules:
- every issued Claude task consumes a slot, including incomplete tasks;
- every launched Codex review consumes a slot, including interrupted, failed or UNRESOLVED reviews;
- no T4/R4 without new direct owner instruction;
- no automatic retry, fallback, substitution or continuation after the cycle limit.

Do not invent a second counting system. Where R52 proposes reservations, grants, start events or lifecycle states, explain precisely how they map to the existing owner-approved counting rules. Do not alter the rule that an actual launched review consumes a slot. Distinguish:
- permission/grant issued but no start established;
- start established, but response is missing or invalid;
- start outcome cannot be established.

Do not assume that a timeout alone proves that execution did not start or that delayed execution is impossible. Do not release a slot when the outcome is unresolved.

If R52's proposed lifecycle or event model requires a technical design decision not settled in approved documents, mark it as a separate unresolved proposal rather than silently embedding it as a settled rule.

### 4.4 Quotas and safe pause
Preserve distinctions between confirmed exhaustion, suspected exhaustion and unavailable quota data. Do not invent reset times. Simulated quota states must remain distinct from real provider observations. Restart, elapsed time or a changed display value must not automatically resume paused work.

### 4.5 Technical choices remain open
Do not silently mandate Python/PySide6, SQLite, two databases, direct API integration, replacing CLI architecture, or a specific physical/virtual observer. Do not change approved architecture v0.3.10 beyond explicitly identified draft amendments.

## 5. Scope and document handling

Prepare draft versions of all documents that genuinely require synchronized changes according to the verified dependency map in R52.

At minimum, assess:
- owner decisions document;
- architecture v0.3.10 and its changelog / a narrowly scoped founding amendment;
- both team instructions;
- root README;
- prototype README;
- manager status;
- document register.

Do not modify historical audit reports or old task/review reports.

Do not change approved files in place in the working branch as if the amendments were already adopted. Prefer a clearly named draft amendment document plus draft copies/patches for each affected file, with an explicit mapping to target paths. Preserve exact baseline content and make every proposed change reviewable.

If the cleanest solution is a single founding amendment plus narrow dependent-document patches, explain and implement that draft structure. Avoid needless duplication of normative rules: define one canonical source for each rule and use references elsewhere.

For each changed file provide:
- exact baseline revision;
- exact target path;
- proposed content or patch;
- rationale;
- source owner decision / principle;
- dependencies;
- whether the change is mandatory, recommended or optional;
- unresolved questions.

Keep the approved main branch untouched.

## 6. Important R52 issues to handle explicitly

1. **Cycle accounting:** scrutinize R52's reservations/grants/start logic. Preserve current owner-approved slot semantics and avoid creating ambiguity about whether a reservation is a launched review.
2. **Evidence and trust:** do not claim that local journal/database controls prove protection against coordinated rollback. Preserve the existing unresolved risk.
3. **Historical compliance statement:** R52 states that the owner separately authorized browser automation. That authorization is not established by the available owner instruction for the earlier task. Do not repeat it as fact. Record it as an author-reported claim that remains unverified, unless an exact owner message can be located in the authorized conversation record.
4. **Independence:** Codex R52 is not a fully independent review of every Astra proposal because Codex participated in preparing the source material. Do not present R52 as the final independent verification of the draft package.
5. **Stage 0A:** no wording may imply that drafting, document approval or local application milestones reopen Stage 0A.
6. **0.5 and other admission prerequisites:** preserve UNKNOWN/BLOCKED status wherever evidence is absent. Do not invent pinned file lists, hashes, proof or test results.
7. **Existing rules:** retain O3–O17, existing owner authority, separate permissions for task issuance, CLI/API/account access, spending, PR, merge and deployment unless an exact owner-approved amendment says otherwise.

## 7. Required quality checks

Before publishing:
- verify every section reference and cross-reference against the exact baseline;
- check for contradictions and duplicated normative text;
- verify all terms and status labels are used consistently;
- verify that no proposed draft changes a rule outside the approved principles without clearly flagging it for owner decision;
- ensure simulation cannot be mistaken for real evidence;
- ensure local application progress cannot satisfy or waive security admission;
- ensure the cycle counting model is consistent with owner-approved rules;
- ensure document register entries and hashes are not fabricated. Do not put placeholder hashes in fields that look authoritative;
- preserve historical source documents and reports.

If an essential source is inaccessible or the baseline cannot be verified, mark the affected item BLOCKED rather than guessing.

## 8. Required deliverables

Publish:
1. a Russian-language main report explaining the draft package and all material decisions;
2. the draft founding amendment or amendments;
3. proposed synchronized draft files/patches for affected documents;
4. a document-by-document change map;
5. a list of unresolved owner decisions, clearly separated from already approved principles;
6. a verification checklist for the subsequent independent Codex review.

The report must include:
- executive summary;
- exact file inventory;
- baseline revisions;
- changes made and not made;
- traceability from each owner-approved principle to the proposed text;
- compatibility with v0.3.10;
- cycle-accounting analysis;
- security and evidence limitations;
- risks and unresolved issues;
- explicit statement that no owner approval or permission to implement has been inferred.

## 9. Final status

Choose one:
- DRAFT PACKAGE READY FOR INDEPENDENT REVIEW;
- CHANGES REQUIRED;
- BLOCKED.

Do not call the package approved or ready for publication to main.

## 10. Strict prohibitions

This is a documentary drafting task only.

Do not:
- modify source code;
- modify main or merge anything;
- create a PR;
- publish to main;
- open Stage 0A or any implementation stage;
- install packages or change Windows, WSL or Linux;
- create accounts or connect provider accounts;
- launch real agents or use API keys;
- access production data or working project files;
- run tests, probes or ATM applications;
- incur spending;
- use shell, CLI or terminal commands;
- use browser JavaScript, scripts, console/DevTools, extensions or automation.

Browser use for permitted research and GitHub web/API operations is authorized. Publish only this task prompt and the resulting draft documents/report on a dedicated working branch, consistent with existing publication rules. Do not publish any implementation, owner-decision, approval or status change to main.

All additional questions, requests for decisions and permissions must be presented to the owner in ordinary chat text. Do not use GitHub Issues, PRs or separate documents to seek owner authorization.
