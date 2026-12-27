# Read-Only Planning Task: v0.3.10 Implementation Roadmap

## Objective
Prepare a concise, evidence-based roadmap for moving ATM toward implementation of the owner-approved v0.3.10 architecture. This is planning only; do not begin any architecture stage.

## Required sources
Read the current `main` versions of:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md`
- `AI_TEAM_MANAGER_SECTION_STATUS.md`
- `ATM_DOCUMENT_REGISTER.md`
- relevant Claude/Codex team instructions

Also inspect the completed prototype/v0.3.10 crosswalk and the Step 3 readiness audit plus Codex's independent review. Use their exact report refs/commits where available; do not treat prototype implementation as approved v0.3.10 implementation.

## Deliverable
Create `V0310_IMPLEMENTATION_ROADMAP.md` containing:

1. **Authority and baseline:** identify the exact current `main` commit, approved architecture version/status, and current owner-approved policy documents. Resolve apparent conflicts by applying the current authority hierarchy; flag genuine unresolved conflicts rather than guessing.
2. **Starting position:** summarize what is actually complete, what remains unstarted, and which prototype components are reusable evidence versus non-transferable implementation.
3. **Gate-by-gate path:** list the prerequisite checks/stages in their correct order before implementation, including applicable 0A/0B checks, environment/identity/isolation decisions, agent-specific admission, launch/key/spending permissions, and any architecture reconciliation required. For each gate state: purpose, required evidence, who performs it, owner approval required, and explicit exit criteria.
4. **Open owner decisions:** list only decisions that genuinely require the owner; phrase each as a precise decision with its consequences. Do not silently decide for the owner.
5. **First safe next action:** recommend one smallest read-only or documentation-only action that can advance the path without starting Stage 0A/0B or changing the approved architecture.
6. **Stop conditions and prohibitions:** clearly preserve that no real CLI launch, provider account/profile use, secrets access, package installation, environment changes, production project access, source implementation, merge, or deployment is authorized by this planning task.

## Constraints
- READ ONLY apart from adding this report.
- Do not modify source code or existing policy/architecture documents.
- Do not run tests, shell commands, CLI probes, or real agents.
- Do not start Stage 0A, Stage 0B, or any implementation stage.
- Do not infer that approval to move toward v0.3.10 grants approval for any individual gate or real-agent launch.
- Distinguish verified facts from recommendations and unknowns.
- Keep the report concise and actionable; link every material conclusion to exact repository paths, sections, commits, or reports.
- Do not rewrite historical reports.

The report must end with a short status: `ROADMAP COMPLETE` or `ROADMAP BLOCKED`, with the precise reason.