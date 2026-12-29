# ATM autonomous platform, cycle 2, T3: report on the plan

Task: `development/PROMPT_CLAUDE_AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md` (on `main`). Date: 2026-12-29.
Status: **plan ready for review. Nothing is implemented. The release hold stays in force.**

Plan: [`AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md`](https://github.com/2255845/atm/blob/development/autonomous-atm-cycle2-t1/development/AUTONOMOUS_PLATFORM_CYCLE2_T3_PLAN.md)

## 1. Summary

| Finding | Proposal |
|---|---|
| R2-01 | Each window keeps the exact phase of its operation. "Not saved" is said only where it is proved |
| R2-02 | The store acknowledges only lines that were read back from the screen, not bare tokens |
| R2-03 | The complete report is compared before anything is unlocked; every line carries its operation number |
| R2-05 | Triggers of the connection compare all 28 columns of the written rows. The file format does not change, so databases of T2 stay usable |
| R2-06 | One result (success, failed, unknown) for everything after the backup exists, always with its path and its present condition |
| R2-07, R2-09 | Damaged text is named by record and field, without its content. README claims are narrowed |
| R2-08 | Keep the original, correct the wording now. Any recovery is the owner's decision |
| C2R1-05 | **Open.** The four Windows link cases are NOT RUN |

The plan also covers four related weaknesses found while reading the code (its section 2). One matters for the wording of R2-08: a database that the unreleased build created new has no version 1 backup at all, but the present message points to one.

## 2. Target

- Branch `development/autonomous-atm-cycle2-t1`, start `58453cdd7be7aff4bcd586664c6ec744567182f8`, equal to the remote, clean tree.
- Code `f90fd66b5249cf0a971c0db67a3399adb0758560` is its parent. The R2 report `ae72524dbf992154be762931b8f048964345211b` is its direct child on `review/autonomous-atm-cycle2-r2`. No movement.

## 3. What was read

- On `main`: root `README.md`, `OWNER_DECISIONS_AND_INSTRUCTION_CLARIFICATIONS.md`, the prompts of T2 and T3. The two governance files have not changed since they were read for the earlier tasks of this cycle. Of the decisions document its sections 5 to 7 were read again, and the README was not read again in full.
- Reports: T2 plan and report, R1 review, R2 review.
- Code: `app/atm_app/` (`model.py`, `store.py`, `service.py`, `gui.py`), `app/README.md`, and the tests of the affected parts. Of the other tests only the names were listed again.
- The directory `_AI_TEAM` was not read.

## 4. What was executed

No application test was run. Two short scripts ran outside the repository, on a copy of `58453cd` and synthetic databases in a temporary folder (Linux ext4, Python 3.11.18 and 3.13.18, the same results on both). They confirmed

- three observations of R2: the state after a failed ROLLBACK (R2-01), the lost path of the backup (R2-06), stored text in an error (R2-07);
- one related fault: the outcome of a simulation is shown as recorded while the COMMIT of its start is unknown;
- the basis of two proposals: `TEMP` triggers see complete rows and leave the file unchanged; undecodable text can be named by record and field.

R2-02 and R2-03 were confirmed by reading only. **Not checked:** `TEMP` triggers on Windows. The plan makes this the first step of that part and names a fallback.

## 5. Decisions of the owner

| No. | Question | Recommendation |
|---|---|---|
| D-1 | Does a database made by the build before T2 exist, and is its content needed? | Keep it untouched. A read-only export only as a separate task, if needed |
| D-2 | In which already authorized Windows environment may the four link cases run? | One that already has the right; otherwise the hold stays |
| D-3 | May the plan be implemented? T3 was the last Claude task of this cycle | Yes, by a new direct instruction |

## 6. Confirmation

- Only the plan and this report were added. Source, tests, application README, schema, database files, governance documents and earlier reports are unchanged.
- No implementation, no operation on a real or user database, no real Claude Code or Codex run.
- No pull request, merge, deployment, release, force push, other branch, installation, elevated right, ACL, Developer Mode or system setting.

## 7. Next step

Stop and wait for the review by ChatGPT and the owner.
