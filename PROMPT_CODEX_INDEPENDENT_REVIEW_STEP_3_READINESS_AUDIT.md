# PROMPT_CODEX_INDEPENDENT_REVIEW_STEP_3_READINESS_AUDIT.md

## Task

Independently review Claude's read-only Step 3 readiness audit. This is a review of the audit's factual accuracy, source references, reasoning and prioritization—not a new implementation review.

Audit report:
- Branch: `audit/step3-readiness`
- File: `step3-readiness-audit.md`
- Exact source baseline: `6532a63d2fad6949a9c72a468ace27b983c3467a`
- Implementation branch at audit time: `prototype/step3-real-cli`
- R1 review report: `review/step3-r1/r1.md`

Read current owner policy on `main` first:
- `README.md`
- `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`
- `CLAUDE_CODE_TEAM_INSTRUCTIONS.md`
- `CODEX_TEAM_INSTRUCTIONS.md`
- `AI_TEAM_MANAGER_SECTION_STATUS.md`
- `ATM_DOCUMENT_REGISTER.md`
- `prototype/README.md`

The audit report itself is the subject of review. Independently inspect the actual source at the exact baseline SHA, not merely Claude's report. Verify all material claims and line references. Treat current `main` policy as authoritative where policy matters.

## Review questions

1. Is the overall `NOT READY` conclusion justified by the evidence?
2. Are C1 (owner authorization), H1 (confinement), H2 (quota integrity), H3 (provider contract), H4 (program identity), M1 (block recovery), M2 (process lifecycle), M3 (platform evidence) accurately described and correctly prioritized?
3. For each finding, distinguish:
   - demonstrated facts;
   - source-level implications;
   - plausible but unproven scenarios;
   - conclusions that are overstated, incomplete or unsupported.
4. Verify the exact source paths, functions and line references at the stated SHA. Identify wrong or stale references.
5. Check the probe description and whether its conclusions follow from the described operations. Do not execute a real CLI.
6. Verify test counts/version evidence against R1 and R73 reports. Distinguish genuine Windows primitives with synthetic child programs from real provider execution.
7. Independently assess the R1 Low notes:
   - README's second-window trigger description;
   - the fault-injection test's actual coverage.
8. Check the audit's statement that more code is not justified now and that the smallest safe next step is an owner decision about OS identity and accepted reach. Is any prerequisite missing or should a different decision come first?
9. Look for important omissions in the report that could change the decision to permit a controlled pilot.

## Safety boundary

- Do not invoke Claude Code or Codex CLI executables, including version/help/probe.
- Do not launch any real task through ATM.
- Do not modify source, tests, settings, environment, credentials, branches or existing reports.
- Do not enable `REAL_LAUNCHES_AVAILABLE`.
- Do not use production projects or data.
- No merge, PR, deployment or implementation task.

## Required output

Create one concise but technically specific English review report named `codex-readiness-review.md` containing:

- Verdict: `ACCURATE`, `ACCURATE WITH NOTES`, or `CHANGES REQUIRED`.
- A short assessment of the overall conclusion.
- Findings by severity (Critical / High / Medium / Low), with exact source evidence and audit-report line/section references.
- Explicit corrections to any unsupported or overstated claim.
- Any missing blocker that materially affects first-pilot readiness.
- Your recommended smallest next step, separating owner decisions from code work.
- Explicit confirmation that no CLI was invoked and no real task was launched.

Be independent. Do not assume the audit is correct because it is detailed. If a claim cannot be verified from source or reports, say so.

## Git discipline

- Create no source changes.
- Publish only `codex-readiness-review.md` on this branch: `review/step3-readiness-r1`.
- Create that branch from the exact audit branch head.
- The review branch must contain exactly one report-only commit and exactly one changed file relative to the audit branch.
- Do not alter the audit branch or any existing branch.
- Stop after publishing the report and provide its link.