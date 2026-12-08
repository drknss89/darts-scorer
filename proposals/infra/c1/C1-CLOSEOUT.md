# C1 closeout: credential-free emulator CI (issue #10)

**Status: C1 COMPLETE.** The CI is merged but **disabled**. **Activation is not authorized.**
This file is a record only, kept on the proposal branch. Nothing in `main` or production changed while writing it.

## Merged change
| Item | Value |
|---|---|
| PR | #17 `c1/emulator-ci-r30` → `main`. Merged by the owner at 2026-12-08T20:57:12Z, after an owner (CODEOWNERS) APPROVED review on the head |
| Merge commit (`main`) | `17943c79166289b8d3bad39ec0be99b4abd87632` |
| Parents | base `9ce2bc5d71baef48bd255a8602c17cb8d9090172`, approved head `e83fc9bf57023f9d358a84f5969c9cc52e008b90` |
| Reviewed source | R30 `ff9d26f86fc24d05f864a6587c9d83d271a74616`, frozen C1 patch sha256 `08fe9db70472958ab21d0233ea29b77967e37f6581f8639532ecdfe9c7354826` |
| Diff vs base | 16 files, all added, +1,992 / −0 |
| Tree | `main` tree = approved head tree `4b736b2d8bf5f920d254694ab89a442b27b9598e`. All 16/16 file sha256 match `C1-REVIEW.md` |

## Post-merge verification
| Check | Result | Observed by |
|---|---|---|
| Pages rebuild run 48159621379 (`17943c7`) | completed / success | Claude (Actions API) |
| `.github/ci/ci_run.sh` | **404** | owner, manual check with Windows PowerShell, 2026-12-08 |
| `.github/workflows/emulator-tests.yml` | **404** | owner, manual check with Windows PowerShell |
| `.github/ci-tests/targets.json` | **404** | owner, manual check with Windows PowerShell |
| `index.html` | **200** | owner, manual check with Windows PowerShell |
| Both workflows `workflow_dispatch` only, top-level `{}`, job `contents: read`, no environment, no OIDC, no secrets | confirmed on `main` | Claude |
| Job gate: repo id, `refs/heads/main`, dispatch, `triggering_actor == drknss89`, `vars.DARTS_EMULATOR_CI == 'enabled'` | present on both | Claude |
| Runs of `emulator-deps-prepare` (446079993) and `emulator-tests` (446079994) | 0 and 0 | Claude |
| Unexpected Actions runs | none. Total 73; the only new run is the Pages build for `17943c7` | Claude |
| Repository variables absent (`DARTS_EMULATOR_CI`, `DARTS_SCHEDULED_CHECKS`) | absent | **owner only**: the variables API returns 403 from Claude's session |

All four public HTTP results match the expected outcomes. The `.github` files are not published because the Pages Jekyll build has no `.nojekyll`.

## Activation state
- **Disabled.** Both jobs are skipped unless `DARTS_EMULATOR_CI` is `enabled`, and the owner confirms that variable is absent.
- The workflows show "active" in GitHub, which only means the files are registered.
- **Activation is not authorized.** Activation means:
  - setting the variable;
  - dispatching either workflow;
  - creating an environment;
  - changing IAM, settings or secrets.

  Each needs separate, explicit owner approval.

## Outstanding items and prerequisites for the next phase
1. **Hosted CI is untested.** The workflows have never run on GitHub-hosted runners. A first activation should be a single owner-approved dispatch of `emulator-deps-prepare`. Its outputs and evidence class should be reviewed before `emulator-tests` is dispatched.
2. **Activation plan approval:** who sets `DARTS_EMULATOR_CI`, for how long, and how it is turned off again afterwards (recommendation: set the variable only for the run window, then delete it).
3. **Variable absence** is owner-attested only. Claude's session cannot read Actions variables (403).
4. **Follow-up test gap:** `env_isolation_check.py` has no fixture-based unit test in a clean environment; `test_ci.py` `Isolation.test_on_real_builds_if_present` skips without a local staging build.
5. **Accepted residual limitations**, still tracked:
   - the archive check-to-rename window under a concurrent writer (single-workload assumption);
   - best-effort cleanup after a filesystem failure;
   - binaries with provenance `none` under risk acceptance issue-10#7523748811.
6. **C2 has not started.** It requires its own scope, review and explicit approval.
7. **Unrelated to C1, carried over:**
   - real-device and live Firebase tests from the earlier app releases;
   - independent verification of the Firebase security rules.

## Not done
No activation, dispatch, variable change, environment creation, IAM/settings/secret change, Firebase deployment, production change, or C2 work.
