# R31-D06-A Rev3.1: Claude contributor evidence (evidence only; orphan; never merge)

- Candidate `qa/acceptance/r31-probe-d06a` = `dcd6ecef2f632d1c6824946d29ef5fd88dc270e8` (parent `e2200468ec4656d2204aa552bbac618ab295c952`).
- Delivery report: https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7881551759
- Contributor-executed, offline, preinstalled tools (`python3 -I -W error::ResourceWarning`). Not independent execution, not a hosted run.

## Files
- `logs/pre-baseline-190.log`: the 190 existing tests on `e2200468` before any edit.
- `logs/existing190-on-candidate-run1.log`: the 190 existing tests on the candidate probe before any new test existed.
- `logs/new49-run1.log` … `new49-run3.log`: the preserved FAILED iterations of the new tests (test defects, see the delivery report). `new49-run4.log`: 49 OK.
- `logs/full239-final.log`: the final full suite, 239 OK.
- `controls/control-M1.log` … `M6.log`: mutation controls (each mutation applied to a temp copy; the named test must fail).
- `controls/control-baseline-rev6i.log`: the 49 new tests against the Rev6i probe (44 fail/error, 5 preservation tests pass).
- `controls/controls.json`: the summary of mutations, baseline and the 100-schedule simulation comparison vs Rev6i (0 differences). `controls/controls.stderr`: its stderr.
- `tools/controls.py`: the control runner. `tools/d06a_tests_as_first_written.py`: the new tests as first written (before the run 1–3 fixes; the final versions are in the candidate's `acceptance/test_r31.py`).
- `identity-and-environment.txt`: candidate identity, clean tree, blobs and sha256 at delivery, Python version and kernel.

## Redactions
None. The string `ghp_SECRETTOKEN1234567890` and the other entries of `SECRETS` in the tests are SYNTHETIC canaries planted by the tests to prove they never reach report output; they are not credentials (the M2 mutation log shows them because that mutation deliberately leaks). No credentials, tokens or personal data. Browser stderr is never captured by these tests (fake browsers only).
