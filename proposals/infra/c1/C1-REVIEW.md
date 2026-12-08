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
- **Diff:** `proposals/infra/c1/C1-review.diff`, sha256 `08fe9db70472958ab21d0233ea29b77967e37f6581f8639532ecdfe9c7354826`.
- **Size:** 16 new files, 0 modified, 0 deleted.
- **Source:** the files come from `proposal/infra-automation` at the commit reported with this version (revision 30; the proposal files in this table).

| Path on `main` | Proposal source (`proposals/infra/`) | sha256 |
|---|---|---|
| `.github/ci-tests/targets.json` | `ci-tests/targets.json` | `b61cfd654ec396ae2c4e69572769a311cba7c0fb1130dd0496a1a34ddab9378f` |
| `.github/ci/ci_isolation_check.py` | `ci/ci_isolation_check.py` | `1c6cb0a57b63c18b5934c720563bfb399173e3a95030915b3f689fe0338d50c1` |
| `.github/ci/ci_lib.sh` | `ci/ci_lib.sh` | `becda4b8c1dcf747f7d1418b27f3d0caef300f6e7f1d0e85cdf498bac632892d` |
| `.github/ci/ci_run.sh` | `ci/ci_run.sh` | `98f691592530efb5d52db22038a47ae5ad6b2b66a8e80f2eefd3586d9ffc7ed7` |
| `.github/ci/ci_sandbox.sh` | `ci/ci_sandbox.sh` | `7519809151ed216a2541f9ff45bcfd6f87ef65605e690838aa05e72bc9dc5d30` |
| `.github/ci/ci_targets.py` | `ci/ci_targets.py` | `f898a6a2562dcf3d068c4b24dfa687318e44907fff1522a579250b21e6665ea8` |
| `.github/ci/cleanup_verify.py` | `ci/cleanup_verify.py` | `08af110158f0b3cb4f56b5476b7e788a001d197c84a931aa1a87a2f6a7b2af51` |
| `.github/ci/emulator_runner.py` | `ci/emulator_runner.py` | `89210efe22e210b11e4d6abbc137a1b70b0fc8dee9a7d3fbb6eeedb0d59bcd60` |
| `.github/ci/evidence_collect.py` | `ci/evidence_collect.py` | `77818a234914296930a7ff26d1e792acfbba226fa98c1a18ad02e0c8c8396c94` |
| `.github/ci/evidence_publish.py` | `ci/evidence_publish.py` | `77550050a4cb303adc770658c3e3384d8154111d26f2f472a6bfaf147484e5e3` |
| `.github/ci/fetch_binaries.py` | `ci/fetch_binaries.py` | `be7eb9004f58f0774874233acd5ef9fa8ebee2ca830d5f136e4271bb26a3e6ee` |
| `.github/ci/lockfile_review.py` | `inspect/lockfile_review.py` | `b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97` |
| `.github/ci/netns_lo_up.py` | `ci/netns_lo_up.py` | `0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867` |
| `.github/ci/trusted_path.py` | `ci/trusted_path.py` | `c87f8ee5bb3f0ac942f2dde2d93a9ec9e42cb5c30caabe509f458db29992035c` |
| `.github/workflows/emulator-deps-prepare.yml` | `workflows/ci-tests/emulator-deps-prepare.yml` | `e4eea8230ad86b1c1579f4cdb16c520d543662d77beabd6b0202abf71f636685` |
| `.github/workflows/emulator-tests.yml` | `workflows/ci-tests/emulator-tests.yml` | `a834e1a291ad0159faf7ef028ee140eca7886123b695d5665c9b116a6628b2fb` |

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
