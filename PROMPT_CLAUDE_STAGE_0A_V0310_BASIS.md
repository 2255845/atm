# Read-Only Comparison: Stage 0A Checks vs Approved v0.3.10

## Objective
Prepare an evidence-based comparison of every Stage 0A check against the owner-approved ATM v0.3.10 architecture. This is a document-only research task. It must not open or execute Stage 0A.

## Baseline and authority
- Work from the exact current `main` commit when this task begins; record its SHA.
- Read the canonical root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, the approved `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`, current section status, document register, startup checklist, and the frozen Stage 0A execution plan and kit README.
- Read the existing v0.3.10/prototype crosswalk, Step 3 readiness audit and Codex review only where relevant.
- Apply current authority hierarchy. Owner decisions dated 27.12.2026 override stale policy wording. Do not treat v0.3.11 proposal text or frozen Stage 0A additions as approved v0.3.10 requirements.
- The owner-approved merge of synchronized policy documents on 27.12.2026 is already recorded. Do not reopen README approval as D5 or ask the owner to approve the same README again. If architecture §1.5 still contains an obsolete README hash, report the exact documentation inconsistency and recommend a narrowly scoped reconciliation; do not modify architecture.

## Deliverable
Prepare `STAGE_0A_V0310_BASIS_OPTIONS.md` with:

1. **Authority and exact baseline**
   - Current `main` SHA and exact source document SHAs.
   - State clearly that Stage 0A is closed/frozen and this task does not lift that restriction.

2. **Check-by-check matrix**
   - Cover every check listed as Stage 0A in v0.3.10 §17.2 and the frozen plan, including partial checks and 0.10A.
   - For each check, record:
     a. exact v0.3.10 requirement and section/line reference;
     b. extra requirements or criteria introduced only by the frozen plan, v0.3.11, or later decisions;
     c. whether the requirement is identical, stricter, different, or absent in v0.3.10;
     d. current blocker and its documentary source;
     e. whether the blocker is a genuine v0.3.10 requirement, a later owner decision, or an unapproved plan addition;
     f. evidence/control needed for a valid result, without proposing weaker substitutes.
   - Do not assume the frozen plan's list of 20 logical checks is identical to v0.3.10's Stage 0A scope. Reconcile numbering and scope carefully.

3. **Focused analysis of D1–D4**
   - D1: identify which earlier owner decisions (Д1–Д4, Т1-В, Т11, Т12) are documented and what is still genuinely undecided. Do not invent or reinterpret owner decisions.
   - D2: establish the exact provenance and scope of decision Б and whether it applies to the v0.3.10 requirement or only to a particular test method.
   - D3: distinguish the architecture's no-network requirement from the unapproved implementation proposal; identify the precise unresolved design choice.
   - D4: determine whether the disputed systemd property observations are required by v0.3.10 itself or introduced by the frozen plan.
   - For each, provide the smallest precise owner decision still needed, if any.

4. **Options**
   - Offer no more than two viable, architecture-compliant paths for the next planning step.
   - Explain prerequisites, evidence, and consequences. Do not recommend weakening security controls.
   - Clearly distinguish a document-only planning action from lifting the Stage 0A freeze or authorizing execution.

5. **Conclusion**
   - State what is already decided, what is genuinely open, and the single smallest next owner decision.
   - End with `BASIS COMPARISON COMPLETE` or `BASIS COMPARISON BLOCKED`.

## Constraints
- READ ONLY apart from preparing this new report.
- Do not modify source code, architecture, README, status, register, checklist, or frozen plan.
- Do not run shell commands, tests, scripts, probes, installers, CLI commands, or real agents.
- Do not read secrets or access production projects/data.
- Do not start Stage 0A/0B or any implementation stage; do not run the frozen kit.
- Do not create commits or push. Prepare the report as a local artifact and provide its complete path and content summary to the owner; request separate permission before any publication.
- Distinguish facts, owner decisions, recommendations, and unknowns. Cite exact document sections and line ranges wherever possible.
- Keep the report concise enough to support owner decisions, but complete enough to cover every check.
