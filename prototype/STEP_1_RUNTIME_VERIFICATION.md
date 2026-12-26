# ATM prototype Step 1 · Independent runtime verification

**PASS — the R51 runtime verification condition is satisfied for the tested revision.**

I checked out [595cb37bb2cecd255756bede01c03f53e4bfd1ca](https://github.com/2255845/atm/commit/595cb37bb2cecd255756bede01c03f53e4bfd1ca) from the public prototype/step1-r47-fixes branch in a detached checkout. Before testing, git rev-parse HEAD returned exactly that SHA. The disposable checkout remains at %TEMP%\ATM_STEP1_R51_VERIFY. I ran the tests from its prototype directory.

## Commands and results

I used each installed interpreter below in place of python in all three commands. The verbose run identifies the individual quota tests.

~~~powershell
python -B -m unittest discover -s tests -t .
python -B -m unittest discover -s tests -t . -p "test_quota_safety.py"
python -B -m unittest discover -s tests -t . -p "test_quota_safety.py" -v
~~~

| Interpreter | Full suite | Quota suite | Quota suite, verbose |
|---|---|---|---|
| Python 3.14.11 | Ran 40 tests in 1.305s, OK | Ran 19 tests in 0.389s, OK | Ran 19 tests in 0.301s, OK |
| Python 3.15.3 | Ran 40 tests in 1.214s, OK | Ran 19 tests in 0.281s, OK | Ran 19 tests in 0.349s, OK |

- Python 3.14.11 — C:\Users\AI User\AppData\Local\Programs\Python\Python314\python.exe
- Python 3.15.3 — C:\Python315\python.exe

Each full run passed 40/40. Each focused run passed 19/19, a subset of the full suite. All six runs had zero failures, errors or skips. Both requested versions were available.

## Timezone regression

The verbose output listed all seven TimezoneTest methods as ok on both interpreters. The stale-availability test rejected the older observation across the repeated hour, retained the exhaustion observation, paused dispatch with CONFIRMED_EXHAUSTED and recorded zero calls to either emulator. The countdown test confirmed 20 minutes remaining in both local and UTC representations. The expired-reset test confirmed zero remaining and continued blocking. [Assertions at the tested revision](https://github.com/2255845/atm/blob/595cb37bb2cecd255756bede01c03f53e4bfd1ca/prototype/tests/test_quota_safety.py#L160-L217)

## Execution note and boundaries

The initial PowerShell directory change failed on the shortened Windows profile path. The shell continued in its previous directory, where all three commands on both interpreters stopped during discovery with ImportError: Start directory is not importable: 'tests'. No tests ran in that attempt. I used the full path, verified the working directory, test file and HEAD, and repeated all commands with the results above.

The disposable checkout was clean after testing. I changed no source files, installed no packages and performed no Step 2, real-agent, provider API or Stage 0A work. This report is the only repository change.