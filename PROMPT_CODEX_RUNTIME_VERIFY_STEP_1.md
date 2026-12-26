# Codex Task — Independent Runtime Verification of ATM Prototype Step 1

## Objective

Independently execute the existing Step 1 test suite on the exact revision accepted with conditions by R51. This is a verification-only task, not a code review cycle and not authorization for Step 2.

## Exact target

- Repository: `https://github.com/2255845/atm.git`
- Branch: `prototype/step1-r47-fixes`
- Required commit: `595cb37bb2cecd255756bede01c03f53e4bfd1ca`
- R51 report: `https://github.com/2255845/atm/blob/main/r51.md`

The target commit must match exactly. Do not test a newer or different revision.

## Isolation and allowed actions

1. Use a disposable checkout at exactly `%TEMP%\\ATM_STEP1_R51_VERIFY`.
2. If that path already exists, STOP. Do not inspect, reuse, overwrite, or delete it.
3. Clone/fetch only the public ATM repository into that disposable path, then check out the exact target commit.
4. Verify `git rev-parse HEAD` equals the required SHA and record it.
5. Run tests only from the disposable checkout.
6. Use already-installed Python interpreters only. Do not install or update packages or software.
7. Do not modify the source repository, the existing working copy `D:\\gh\\projects\\ATM`, any sibling folder, `_AI_TEAM`, Windows settings, WSL, PATH, registry, security settings, or credentials.
8. Do not run real agents, provider APIs, Stage 0A, demos that create databases, or any project workload.
9. Do not change source files. Do not commit, push, merge, or create branches.
10. After testing, leave the disposable checkout in place for inspection; do not clean it up.

## Required verification

From the checkout's `prototype` directory, use the documented commands:

```powershell
python -B -m unittest discover -s tests -t .
```

Also run the focused quota safety tests:

```powershell
python -B -m unittest discover -s tests -t . -p "test_quota_safety.py"
```

Run both commands with each already-installed interpreter available among Python 3.14 and Python 3.15. If one version is unavailable, state that plainly; do not install it. Record the exact interpreter executable/version and exact command/output summary for each run.

Confirm the total test count and pass/fail/error counts from actual output. Do not infer success from exit codes alone. If a command fails, preserve the failure details and do not alter code to make it pass.

For the timezone regression, inspect the focused test output and report whether the fold-aware stale-observation, retained-exhaustion, blocked-dispatch/zero-emulator-call, and correct-countdown assertions execute and pass. Do not claim these assertions passed unless the test runner actually ran them.

## Report

Publish a concise English report at:

`prototype/STEP_1_RUNTIME_VERIFICATION.md`

The report must include:
- exact target commit and confirmation it was checked out;
- disposable checkout path;
- Python versions actually tested;
- exact commands and actual test counts/results;
- focused timezone regression result;
- any unavailable interpreter, failure, or environmental limitation;
- explicit statement that no source files were changed and no Step 2/real-agent work was performed.

The report is the only permitted repository change. Publish it directly to the default branch using the GitHub contents API only if the test results are complete and the target SHA was verified. If unable to publish safely, provide the report in the agent response and explain why.

## Stop conditions

Stop immediately if the disposable path exists, the exact commit cannot be obtained, the working environment is not the expected Windows environment, or any action would require changing protected files/settings or installing software.

Do not fix defects, create follow-up tasks, start Step 2, connect real CLI agents, or initiate another review cycle. Stop after publishing the verification report.
