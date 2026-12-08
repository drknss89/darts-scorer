# C1 review materials (prepared 2026-12-08; NOT a PR, nothing applied)

**Purpose:** everything a reviewer needs to decide on C1, the PR that would add the credential-free emulator CI files to `main`.

**Status:** prepared under Ryan's authorization relayed in issue #10 comment 7528344781, for review only.

**Not authorized:**
- opening, merging or applying anything;
- dispatching or activating anything;
- creating environments;
- secret changes, IAM or settings changes, deployment.

**Independent consolidated source review:** still incomplete. C1 needs that review **and** a separate approval.

## 1. What C1 would change
- **Base:** `main` @ `9ce2bc5d71baef48bd255a8602c17cb8d9090172`. Re-checked 2026-12-08: still the head, and the diff applies cleanly (`git apply --check`).
- **Diff:** `proposals/infra/c1/C1-review.diff`, sha256 `14342f76297729843c02c77b3cfce0fd6cd08a84ded3f6c6857a3c4e5c62b1eb`.
- **Size:** 16 new files, 0 modified, 0 deleted.
- **Source:** the files come from `proposal/infra-automation` @ `aea3c32b0e7544e95b851ca56e2ee53ad675398a` and later (the proposal files in this table).

| Path on `main` | Proposal source (`proposals/infra/`) | sha256 |
|---|---|---|
| `.github/ci-tests/targets.json` | `ci-tests/targets.json` | `b61cfd654ec396ae2c4e69572769a311cba7c0fb1130dd0496a1a34ddab9378f` |
| `.github/ci/ci_isolation_check.py` | `ci/ci_isolation_check.py` | `5049a2e61e897431e89cddc22ff25bb334f6e2ed1c3052b193579782783f18ca` |
| `.github/ci/ci_lib.sh` | `ci/ci_lib.sh` | `becda4b8c1dcf747f7d1418b27f3d0caef300f6e7f1d0e85cdf498bac632892d` |
| `.github/ci/ci_run.sh` | `ci/ci_run.sh` | `15021b50522c2ae2e50557327d283afafbb3d0f2a79a5ea64348a3a40c3677ed` |
| `.github/ci/ci_sandbox.sh` | `ci/ci_sandbox.sh` | `7519809151ed216a2541f9ff45bcfd6f87ef65605e690838aa05e72bc9dc5d30` |
| `.github/ci/ci_targets.py` | `ci/ci_targets.py` | `f898a6a2562dcf3d068c4b24dfa687318e44907fff1522a579250b21e6665ea8` |
| `.github/ci/cleanup_verify.py` | `ci/cleanup_verify.py` | `d41deadb0873d14f85f7848dcd9fe01c208e41142b619259b4193bae68d3c19a` |
| `.github/ci/emulator_runner.py` | `ci/emulator_runner.py` | `bc6d1eaab1e135da87192590cc6b2f6338a2f6184077f35f2d9d9682db87cdf0` |
| `.github/ci/evidence_collect.py` | `ci/evidence_collect.py` | `77818a234914296930a7ff26d1e792acfbba226fa98c1a18ad02e0c8c8396c94` |
| `.github/ci/evidence_publish.py` | `ci/evidence_publish.py` | `475c7a5ccb0f3b4661601b4ab0ac1d03fb5a1acf3766462e6aa22c849cea5fb0` |
| `.github/ci/fetch_binaries.py` | `ci/fetch_binaries.py` | `b3a98bf5c4d84ee666c1f63b18101a95c02fb680af66c03b088e95f4d52a704d` |
| `.github/ci/lockfile_review.py` | `inspect/lockfile_review.py` | `b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97` |
| `.github/ci/netns_lo_up.py` | `ci/netns_lo_up.py` | `0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867` |
| `.github/ci/trusted_path.py` | `ci/trusted_path.py` | `9c0f0d665296227d3db3c82132744ddcc477585e0de8ec6783fcdb9e9e3a3ccb` |
| `.github/workflows/emulator-deps-prepare.yml` | `workflows/ci-tests/emulator-deps-prepare.yml` | `f700706a2a910f33b55a41d4fb727dc027d3a66809855ba76cac26f2134288fa` |
| `.github/workflows/emulator-tests.yml` | `workflows/ci-tests/emulator-tests.yml` | `1905af146f0af5531809001e5c1a3fc1fe7bbe85708a8ce761b15c10e4750cbf` |

`tests/test_ci_tests.py` (`C1Diff`, `C1Review`) proves that the diff adds exactly these files, byte-identical to their sources, and that this table is current.

## 2. Why merging changes nothing at run time
- **Both workflows** are `workflow_dispatch` only, with no inputs. There is no `push`, `pull_request*`, `schedule` or `workflow_call`.
- **Every job is gated.** All of these must hold:
  - repository id 1447799420;
  - `refs/heads/main`;
  - event `workflow_dispatch`;
  - `triggering_actor == drknss89`;
  - repository variable `DARTS_EMULATOR_CI == enabled`, which is **absent today**.
- **Permissions:** top level `{}`; job `contents: read`. No `id-token`, no `environment`, no `secrets.`, no cloud authentication, no deployment step.
- **On merge:** only Pages rebuilds `main` (unchanged site content). `.github/` is not served: the step 5 owner check returned 404 for `.github/CODEOWNERS` and `.github/`.
- **Files:** the `.github/ci/*` tools and `targets.json` are data until a gated job runs. `targets.json` has `binaries: null` and `i4_test_sha: null`, so the **tests** workflow would refuse even if dispatched.

## 3. Draft PR text (for the separately approved C1 PR; not opened)
> **Title:** C1: add credential-free emulator CI (inactive; dispatch-only, owner-gated)
>
> **What it adds:** `emulator-deps-prepare.yml`, `emulator-tests.yml`, the trusted tools under `.github/ci/`, and `.github/ci-tests/targets.json`. Every file is byte-identical to `proposals/infra/` @ <commit>; see `proposals/infra/c1/C1-REVIEW.md`.
>
> **Why nothing runs:** dispatch only; every job requires `main`, the owner as triggering actor, and repository variable `DARTS_EMULATOR_CI=enabled` (not set). Permissions are `contents: read` only. There is no OIDC, no secret, no environment and no deployment.
>
> **Review:** issue #10. Independent source review: <link>. Owner approval: <link>.
>
> **Rollback:** revert this PR.
>
> 🤖 Generated with [Claude Code](https://claude.com/claude-code)

## 4. Code-owner review checklist
- [ ] The diff is exactly the 16 files above (sha256 match) and modifies or deletes nothing on `main`.
- [ ] **Workflows:**
  - triggers `workflow_dispatch: {}` only;
  - the gate string matches §2;
  - `permissions: {}`, and the job has `contents: read`;
  - only two actions, pinned by full SHA: `actions/checkout@3d3c42e…` (v7.0.1), `actions/upload-artifact@cf430e0…` (v7.0.2);
  - every checkout has `persist-credentials: false`.
- [ ] **Sandbox commands:** every one goes through `/opt/darts-ci/ci_run.sh`. Package code runs only offline, with the in-namespace isolation check first.
- [ ] **Order and upload conditions:** cleanup verification (`clean`) comes before publish and upload, and both require `!cancelled()` and a successful `clean`.
- [ ] **`targets.json`:** `binaries: null`, `i4_test_sha: null`.
- [ ] **Ownership:** `CODEOWNERS` (`* @drknss89`) covers all new paths, and ruleset 28885379 (PR, code-owner review, last-push approval, no bypass) is active.

## 5. Checks around a future C1 merge (owner and Claude, read-only)
**Before the merge:**
- `main` still at the base, or the diff re-checked against the new head;
- ruleset unchanged;
- Actions run count noted;
- `DARTS_EMULATOR_CI` absent (`verifier_envs.py` V5 already checks this).

**After the merge:**
- **Runs:** no workflow run other than the Pages build appears. The new workflows show **no runs**.
- **Pages:** the site returns 200, and new paths return 404:
  - `/.github/ci/ci_run.sh`
  - `/.github/workflows/emulator-tests.yml`
  - `/.github/ci-tests/targets.json`

  Use `inspect/owner_r22.py pages`, extended with these paths in the C1 PR, or `curl -s -o /dev/null -w '%{http_code}\n' <url>`.
- **Settings:** the variable is still absent; no environment was created.

**Rollback:** revert the PR. The files are inert, so a revert has no runtime effect beyond a Pages rebuild.

## 6. Conditions that apply after C1 (not to C1 itself)
- **Before C2/C3 (activation, first prepare run):** the independent consolidated source review, and a separate approval.
- **Evidence-acceptance concerns retained** (ChatGPT, comment 7528344781):
  - **E1 runner timeout:** if a hosted job reaches its `timeout-minutes` or is cancelled, publish and upload are skipped (`!cancelled()`). Whether `always()` cleanup steps run after a job timeout is **unverified** on hosted runners. **No evidence is accepted from a run that timed out or was cancelled.** Only runs where every step completed and `clean` succeeded count.
  - **E2 positive audit summary:** the `audits` suite is judged only by exit 0 and the absence of failure text (`judge_totals(..., expected=None)`). It has no positive summary. **Until a positive audit summary exists, audit results are reported as informational and do not count as passing evidence.** The rules suites, client suites and P3 do require positive summaries.
- **Before C5:**
  - Ryan's Chromium decision: option B comparison evidence, then a risk acceptance, or a separately approved substitution;
  - the binaries' sha256 values (option B procedure, plan §46).
- **I4** after C1 (P3 runs from C1). **P5/A7:** `sec-verify`/`stg-verify` must be created and pass `verifier_envs.py` before any `env-verify` run. That creation is a separately approved settings change.
