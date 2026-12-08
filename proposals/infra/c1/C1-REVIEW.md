# C1 review materials (prepared 2026-12-08; NOT a PR, nothing applied)

> **C1.1 (2026-12-08).** C1 was merged by PR #17 (`main` @ `17943c79166289b8d3bad39ec0be99b4abd87632`). Its first
> owner dispatch (run 48165005558) failed closed on the hosted runner (`/opt` is 0777). C1.1 implements the
> incident-1 correction P1-P5 on `proposal/infra-automation`. **The change to review for `main` is the
> incremental `c1/C1.1-review.diff` (base `17943c7`, 12 files: 10 modified, 2 added).** `C1-review.diff` below is
> kept as the cumulative full-file snapshot against the original base and is updated to the same content.
> `c1/C1.1-review.diff` sha256 `0d45354f37e20540a0175282aea30772ec5edcec3fcd7a16e323821dcfc026d1`.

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
- **Diff:** `proposals/infra/c1/C1-review.diff`, sha256 `410c206804be98f070349f184af861bc562016ad93637d6cc4576a9dc788002a`.
- **Size:** 18 new files, 0 modified, 0 deleted (cumulative snapshot; C1 as merged had 16).
- **Source:** the files come from `proposal/infra-automation` at the commit reported with this version (revision 30; the proposal files in this table).

| Path on `main` | Proposal source (`proposals/infra/`) | sha256 |
|---|---|---|
| `.github/ci-tests/targets.json` | `ci-tests/targets.json` | `b61cfd654ec396ae2c4e69572769a311cba7c0fb1130dd0496a1a34ddab9378f` |
| `.github/ci/ci_isolation_check.py` | `ci/ci_isolation_check.py` | `a86666f9bef63a2129c7300a92efba8f1aeca6d4e885c346e39eb6dd78414a00` |
| `.github/ci/ci_lib.sh` | `ci/ci_lib.sh` | `1cd4a4b467e29bc43c3fd3125bd88f85ec3b20ce6a3eb8acb8b48c9f24017c51` |
| `.github/ci/ci_run.sh` | `ci/ci_run.sh` | `e2eb9975f4b9c74d24de4d2957669eb88ae79c1247ea445187890c0eec7ebf16` |
| `.github/ci/ci_sandbox.sh` | `ci/ci_sandbox.sh` | `e3d1c16ef16b53dcd418bbe60728a7f90a46fd7c65b71883ee3dba8f5ee0a71f` |
| `.github/ci/ci_targets.py` | `ci/ci_targets.py` | `f898a6a2562dcf3d068c4b24dfa687318e44907fff1522a579250b21e6665ea8` |
| `.github/ci/cleanup_verify.py` | `ci/cleanup_verify.py` | `7d8514e7a67432898dc6ccef977db5518a42d53963d18205a71e53d6246ff46d` |
| `.github/ci/emulator_runner.py` | `ci/emulator_runner.py` | `89210efe22e210b11e4d6abbc137a1b70b0fc8dee9a7d3fbb6eeedb0d59bcd60` |
| `.github/ci/exec_trust.py` | `ci/exec_trust.py` | `0fe7f04b07fb55aae097639a95d15b2f3b023f5432cc90c00a62cc7e4f634dfd` |
| `.github/ci/evidence_collect.py` | `ci/evidence_collect.py` | `c215ac0072644faae4a6cac4233613273f0f2a7a04e8a18a1866c9ef2c15e22c` |
| `.github/ci/evidence_publish.py` | `ci/evidence_publish.py` | `77550050a4cb303adc770658c3e3384d8154111d26f2f472a6bfaf147484e5e3` |
| `.github/ci/fetch_binaries.py` | `ci/fetch_binaries.py` | `468b77a8ad0295484d00624b41467abc6fc3647edfed3c05273d3f482e982d09` |
| `.github/ci/lockfile_review.py` | `inspect/lockfile_review.py` | `b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97` |
| `.github/ci/netns_lo_up.py` | `ci/netns_lo_up.py` | `0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867` |
| `.github/ci/sandbox_fs.py` | `ci/sandbox_fs.py` | `9c9cda32c23a49e9323c61441b760b88dd74703383c4b0e22754dcf28d8dc698` |
| `.github/ci/trusted_path.py` | `ci/trusted_path.py` | `181d567dc98af472c0049b72522e16d498718af29758404c947c0e9ab61ab432` |
| `.github/workflows/emulator-deps-prepare.yml` | `workflows/ci-tests/emulator-deps-prepare.yml` | `2b8a30772136e57d1814d27904fcc7ce642342b1da4766d1dba290cdbfb7ca20` |
| `.github/workflows/emulator-tests.yml` | `workflows/ci-tests/emulator-tests.yml` | `30e2027a95d8aae450259b86dbe2f0c2bef12d0a897aa3b77edf9da78113685c` |

`tests/test_ci_tests.py` (`C1Diff`, `C1Review`) proves that the diff adds exactly these files, byte-identical to their sources, and that this table is current.

## 2. Why merging changes nothing at run time
- **Both workflows** are `workflow_dispatch` only, with no inputs. There is no `push`, `pull_request*`, `schedule` or `workflow_call`.
- **Every job is gated.** All of these must hold:
  - repository id 1447799420;
  - `refs/heads/main`;
  - event `workflow_dispatch`;
  - `triggering_actor == drknss89`;
  - repository variable `DARTS_EMULATOR_CI == enabled`. Its absence still needs **fresh owner evidence** (§5): Claude's account cannot read Actions variables (HTTP 403 through its proxy, 2026-12-08).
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
- [ ] **Order and upload conditions:** cleanup verification (`clean`) comes before publish and upload, and both require `!cancelled()` and a successful `clean`. Revision 28: the artifact name and `status.json` state the evidence class (`pass` / `diagnostic`). Timed-out or interrupted runs publish nothing.
- [ ] **`targets.json`:** `binaries: null`, `i4_test_sha: null`.
- [ ] **Ownership:** `CODEOWNERS` (`* @drknss89`) covers all new paths, and ruleset 28885379 (PR, code-owner review, last-push approval, no bypass) is active.

## 5. Checks around a future C1 merge (read-only)
*Checklist clarification, 2026-12-08 (ChatGPT comment 7528986063). Revision 29 changed only `.github/ci/evidence_publish.py` (summary consistency); revision 30 changes only `.github/ci/fetch_binaries.py` (cross-filesystem-safe installation, ChatGPT comment 7530375746). The patch sha256 is in §1. Owner variable evidence was accepted on 2026-12-08 ("This repository has no variables"); **re-check before any merge** with the check below.*

**Before the merge:**
1. `main` is still at the base, or the diff is re-checked against the new head (`git apply --check`).
2. Ruleset 28885379 is unchanged and active. Note the Actions run count.
3. **`DARTS_EMULATOR_CI` is absent.** This is **not** covered by `verifier_envs.py`, whose V5 checks only `DARTS_SCHEDULED_CHECKS`. Claude cannot read Actions variables (403), so this is an **owner read-only check**. Use a read-only fine-grained token (Variables: read), as in step 4, and print variable **names** only, never values:
   ```
   gh api repos/drknss89/darts-scorer/actions/variables --paginate --jq '.variables[].name' > "$HOME/darts-vars.txt"; echo "exit=$?"
   ```
   ```
   grep -cx DARTS_EMULATOR_CI "$HOME/darts-vars.txt"; grep -cx DARTS_SCHEDULED_CHECKS "$HOME/darts-vars.txt"
   ```
   **Required:** `exit=0`, then `0` and `0`. Any non-zero exit, or any count other than 0, means **stop**. Afterwards run `gh auth logout`, revoke the token, and delete the file yourself. Post only the three lines.

   UI alternative: Settings → Secrets and variables → Actions → **Variables** tab. No repository variable named `DARTS_EMULATOR_CI` should exist. The jobs use no environment, so environment variables do not apply.

**After the merge:** read-only `curl`. Nothing is added to the C1 patch for this.
```
for p in .github/ci/ci_run.sh .github/workflows/emulator-tests.yml .github/ci-tests/targets.json index.html; do printf '%s ' "$p"; curl -s -o /dev/null -w '%{http_code}\n' "https://drknss89.github.io/darts-scorer/$p"; done
```
- **Required:** `404 404 404 200`. Anything else means stop and report.
- **Runs:** no workflow run other than the Pages build. The two new workflows show **no runs**.
- **Settings:** the variable is still absent (repeat the check above); no environment created.

**Rollback:** revert the PR. The files are inert, so a revert only rebuilds Pages.

**Accepting hosted evidence later (C3, C6), all required:**
1. The run's final Actions **conclusion is `success`**: the job and every step, not cancelled, not timed out.
2. A **PASS artifact**: its name contains `-pass-`, and its `status.json` has `"evidence_class": "PASS"`. `diagnostic` artifacts and runs without an artifact are **never** accepted.
3. For C6, `status.json` records audits as informational unless a positive audit summary exists (§6, E2).

## 6. Conditions that apply after C1 (not to C1 itself)
- **Before C2/C3 (activation, first prepare run):** the independent consolidated source review, and a separate approval.
- **Evidence-acceptance rules: implemented in revision 28** (were the retained concerns E1/E2):
  - **E1, timeouts and cancellation:** a cancelled job publishes nothing (`!cancelled()`). Any workload step that ended in a time limit or an interruption (exit 124/3/137, recorded by `ci_run.sh` after verified cleanup) makes `evidence_publish.py` **exclude** the run: nothing is written or uploaded. Whether `always()` steps run after a **job-level** timeout is still unverified on hosted runners; either way no passing evidence can result.
  - **E2, audits:** `r0-audits` is PASS only with a positive summary for both audits (`AUDIT a11y|contrast PASS checked=N violations=0`). Otherwise it is **INFO: informational, never passing evidence**. The audit scripts at the pinned commit print no such line, so today they are informational. `status.json` states this.
  - **E3, overall success:** acceptance also needs the run's final Actions conclusion `success` (§5). The evidence class is **PASS** only if every workload step exited 0 after verified cleanup, every expected file is valid and (tests) the summary has all gating steps PASS. Otherwise the upload is named and marked **DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE**.
- **Before C5:**
  - Ryan's Chromium decision: option B comparison evidence, then a risk acceptance, or a separately approved substitution;
  - the binaries' sha256 values (option B procedure, plan §46).
- **I4** after C1 (P3 runs from C1). **P5/A7:** `sec-verify`/`stg-verify` must be created and pass `verifier_envs.py` before any `env-verify` run. That creation is a separately approved settings change.
