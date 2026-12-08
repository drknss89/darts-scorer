# A1: controlled first activation of `emulator-deps-prepare` (PROPOSAL ONLY, NOT AUTHORIZED TO RUN)

**Scope:** one owner dispatch of `.github/workflows/emulator-deps-prepare.yml` on `main` at
`17943c79166289b8d3bad39ec0be99b4abd87632`.

Nothing here has been done. Executing it requires **separate, explicit owner approval**.

**Not part of A1:**
- the tests workflow;
- `targets.json` changes;
- environments, secrets, OIDC, IAM or settings changes other than the single temporary variable;
- Firebase or deployment;
- C2.

## 0. No-drift baseline (Claude, read-only, 2026-12-08)

**Repository state:**

| Check | Result |
|---|---|
| `main` head | `17943c79166289b8d3bad39ec0be99b4abd87632`. Unchanged since PR #17. |
| Actions runs | 73 total, none queued or in progress |
| Runs of either C1 workflow | 0 |

**Files on `main`:**

| File | sha256 |
|---|---|
| `emulator-deps-prepare.yml` | `e4eea8230ad86b1c1579f4cdb16c520d543662d77beabd6b0202abf71f636685` |
| `targets.json` | `b61cfd654ec396ae2c4e69572769a311cba7c0fb1130dd0496a1a34ddab9378f` |

Both match `C1-REVIEW.md`.

**Inputs the run will check out:**

| Input | Commit | Check |
|---|---|---|
| R0 (code under test) | `e034d14d018d59546967451f1174e14528f357d8` | the head of `security-hardening-v1` |
| I4 base (rules-test suite) | `1310b48e38b06633e71a4e92acbedf600c51e6a2` | the head of `infra/i4-review`, and contains `.github/rules-tests/` |

**`targets.json`:**
- **Unchanged:** `playwright` 1.59.0, 5 `binary_hosts`.
- **Prepare-only by design:** `i4_test_sha` and `binaries` are `null`. Because of that, the **tests workflow refuses to run** (`ci_targets.py tests` stops on its own), even while the variable is set.

## 1. What the run does

**Runner and limits:**
- one job on GitHub-hosted `ubuntu-24.04`;
- job timeout **90 min**;
- concurrency group `darts-emulator-ci`, which it shares with the tests workflow, with `cancel-in-progress: false`.

**Steps, in order (step timeout in brackets):**
1. **Checkouts:**
   - the trusted tools from **this exact `main` commit** (`github.sha`, sparse `.github/ci` and `.github/ci-tests`);
   - R0 and I4 at the reviewed SHAs.

   All three use `persist-credentials: false`.
2. **Sandbox setup** (5 min, root, before any third-party code):
   - creates `darts-test`;
   - installs the tools into root-owned `/opt/darts-ci`;
   - denies the runner's home, workspace, `RUNNER_TEMP` and the event file.
3. **`iso-online`** (5 min): isolation proof, fail closed.
4. **`locks`** (18 min, online): npm and PyPI lock and hash generation. No package code runs.
5. **`deps`** (23 min, online): install for discovery only, with lifecycle scripts never run.
6. **`discover`** (8 min, **offline**): the network namespace is proved isolated in the same namespace first.
7. **`candidates`** (18 min, online): trusted code only. Binaries are **hashed in memory, never written or executed** (R30).
8. **`compare`** (18 min, online): Chromium from the Google origin vs the Playwright CDN, hash only.
9. **`collect`** (5 min, offline, `always()` after a sandbox): allowlisted files only.
10. **`clean`** (2 min, `always()`): verifies cleanup of every started step.
11. **`ev`:** validate and publish, only if not cancelled and collect and cleanup succeeded.
12. **Upload:** only if the class is `pass` or `diagnostic`.

**What the public log shows:** step names, isolation results, exit codes and fixed messages. Workload output goes only to root-only files inside the run and is **never printed** to the public log.

## 2. Permissions and credential isolation

**Token and credentials:**
- **Workflow permissions:** top level `{}`; the job gets `contents: read` only.
- **No** `id-token` (no OIDC), **no** `environment:`, **no** `secrets.*` and no cloud authentication. The only credential on the runner is the automatic read-only `GITHUB_TOKEN`.
- **Checkouts:** `persist-credentials: false`, so the token is not left in `.git/config`.

**Sandbox:**
- Every workload command runs as `darts-test` through `ci_run.sh`, with an empty environment (`env -i`), **no token** and no access to the runner's paths.
- The isolation checker proves this inside the workload's own namespace before the workload runs. A run whose isolation is only inconclusive stops.
- `trusted_path.py` refuses tools that are not root-owned.

**Who and where:**
- **Gate:** the job runs only if **all** of these hold:
  - repo id 1447799420;
  - `refs/heads/main`;
  - `workflow_dispatch`;
  - `triggering_actor == drknss89`;
  - `vars.DARTS_EMULATOR_CI == 'enabled'`.
- **Branch:** a dispatch from any other branch, or from a fork, is skipped.

## 3. Dependency provenance and accepted risks

**What the run fetches:**

| Source | What | Trust at prepare |
|---|---|---|
| npm and PyPI registries | packages, to generate lockfiles and hashed requirements | **trust on first use, for review only.** The outputs are *proposals* to be reviewed (`lockfile_review.py`); they become trusted only through a later code-owner PR. |
| `binary_hosts` (5 entries) | Chromium, Playwright and Firebase emulator binaries | every hop (the first URL and each redirect) is checked against the host and path prefix **before** it is contacted. The binaries are **hashed only**. |
| Chromium origin comparison | Google CfT linux64 vs the Playwright CDN | two matching downloads are **not** treated as proof of authenticity (`targets.json` comment) |

**Accepted risks (A1):**
1. **Third-party code:** package code runs only in `discover`, **offline**, as an unprivileged user, in its own namespace.
2. **Hosted runner and pinned actions:** the GitHub-hosted runner and the two SHA-pinned actions are trusted:
   - checkout `3d3c42e5…` v7.0.1;
   - upload-artifact `cf430e03…` v7.0.2.
3. **Live registries:** a compromised package version could appear in the proposed lockfiles. This is mitigated by the review in §7 before any later use.
4. **Binaries:** binaries with provenance `none` remain under risk acceptance issue-10#7523748811. A1 only hashes them, and they are needed only for the later tests phase.
5. **Archive window:** the R30 archive check-to-rename window is irrelevant in A1, because A1 never installs a binary.
6. **Cleanup after a filesystem failure** is best effort. The runner is ephemeral and is discarded after the job.

## 4. Owner UI steps (only after separate approval)

**Preflight**, about 2 minutes. Stop if any answer is unexpected.
1. **`main` has not moved.** On the repo page, `main` shows commit `17943c7` ("Merge pull request #17…"). If it has moved, **stop** and ask for a re-check.
2. **Nothing is running.** Under **Actions**, nothing is *Queued* or *In progress*. In particular, no `Emulator …` run.
3. **No variables exist.** Under **Settings → Secrets and variables → Actions → Variables**, *Repository variables* is empty.
4. **Note the run count** on the Actions page (currently 73, plus any Pages runs since).

**Enable, dispatch, disable.** Target window: **under 10 minutes**; hard limit **15 minutes**.

5. **Set the variable.** In **Settings → Secrets and variables → Actions → Variables → New repository variable**, set:
   - Name: `DARTS_EMULATOR_CI`
   - Value: `enabled` (lower case, no spaces).

   Note the time.
6. **Start the run.** Under **Actions**, open **"Emulator dependencies - prepare for review (credential-free)"**, then **Run workflow**. Choose **Branch: main**, then **Run workflow**.
7. **Confirm it started.** Open the new run and wait until the job **`prepare`** shows **In progress** (the spinner). This confirms the job-level gate was evaluated and passed. A running job does not re-read the variable.
8. **Delete the variable immediately.** In **Settings → … → Variables**, delete `DARTS_EMULATOR_CI` and confirm the list is empty. Note the time. The run continues by itself, for up to 90 minutes.

**If the job shows Skipped:** the gate was not met (wrong value or branch, for example). Go to step 8, then stop and report. **Do not** try again without a new approval.

**If the job sits in Queued for more than 5 minutes:** go to step 8, cancel the run, and report.

## 5. Timeout, cancellation and failure handling

**How each outcome ends:**

| Situation | What happens automatically | Evidence | Owner action |
|---|---|---|---|
| All steps exit 0, cleanup verified, files valid | class **PASS** | artifact `emulator-prepare-pass-<run_id>-<attempt>` | §7 review |
| A workload step fails, or a file is absent or invalid, after verified cleanup | class **DIAGNOSTIC** | artifact `emulator-prepare-diagnostic-…`, with `status.json` stating **"DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE"** | report; never accepted as passing |
| A step times out or is interrupted (exit 124 or 137, or the runner exits with 3) | `Excluded` | **nothing is published** | report the run URL and failed step |
| Isolation proof fails or is inconclusive (exit 97, or 1 or 2 from the checker) | the step fails and later workload steps do not run | DIAGNOSTIC at most | report; **do not re-run** |
| Cleanup could not be verified | the `ev` and upload steps do not run | none | report |
| Owner presses **Cancel workflow** | `collect` and `clean` still run (`always()`); `ev` and upload are skipped (`!cancelled()`) | none | report |
| Job reaches its 90-minute timeout | the job is cancelled by GitHub; same as a cancel | none | report |

**Owner action in every case:**
- check that `DARTS_EMULATOR_CI` is already deleted (step 8);
- **do not** use **Re-run**;
- post the run URL and its conclusion to issue #10.

## 6. Guaranteed manual cleanup checklist

Do this **after every outcome**: success, failure, skip, cancel or timeout. The variable should already be gone after step 8; this list confirms it.

1. **No variables remain.** Under **Settings → Secrets and variables → Actions → Variables**, *Repository variables* is **empty**: `DARTS_EMULATOR_CI` absent and `DARTS_SCHEDULED_CHECKS` absent.
2. **Only one new emulator run.** The Actions run count equals the count at step 4 **+ 1**, apart from any Pages runs. The only new non-Pages run is this prepare run.
3. **The tests workflow never ran.** **"Emulator tests - R0 and P3"** still has **0 runs**.
4. **Nothing else changed:**
   - **Environments:** unchanged from before. A1 creates none.
   - **Secrets:** unchanged.
   - **Settings:** unchanged.
   - **Branches:** `main` is still `17943c7` (the run does not push; `contents: read`).
5. **Nothing left running:** no run is *Queued* or *In progress*.
6. **Record:** post the run URL, its conclusion, the enable and delete times, and the answers to 1–5 to issue #10.

**Optional command-line check:** with `gh`, run `gh variable list -R drknss89/darts-scorer` and expect no output, and `gh run list -R drknss89/darts-scorer -L 5`.

Claude can independently check items 2, 3 and 5 and the branch state. Claude **cannot** read variables or environments: those endpoints return 403 from this session, so items 1 and 4 (environments) are owner-attested.

## 7. Artifacts, retention and independent review criteria

**Retention:**
- The artifact is kept **14 days** (`retention-days: 14`).
- The owner downloads the zip from the run page **within that window** and records its sha256 (PowerShell: `Get-FileHash <zip> -Algorithm SHA256`).
- Keep the zip until the review is complete. After the review, the artifact may be left to expire.
- The public run log needs no action. It holds no workload output, by design.

**Expected contents** (allowlist; anything else is reported by name class only, never read):
- `status.json`: the class, workload steps and their exits, and per-file validation;
- `r0-package-lock.json` and `rules-tests-package-lock.json` (≤ 8 MiB each);
- `requirements.txt` (≤ 64 KiB, hashed);
- `binaries-candidates.json`: name, URL, final URL, sha256, size, provenance per binary;
- `chromium-origin-comparison.json`.

**A1 counts as PASS evidence only if all of these hold:**
1. **Run integrity:**
   - the run is on `main` at `17943c7`, triggered by `drknss89`, via `workflow_dispatch`, with **attempt 1** (no re-runs);
   - the run conclusion is *success*, and the artifact name contains `-pass-` with `status.json` class **PASS**;
   - all five workload steps (`locks`, `deps`, `discover`, `candidates`, `compare`) exited 0, and cleanup was verified for each.
2. **Isolation:** the public log shows the isolation proofs passed, with no UNVERIFIED and no inconclusive results.
3. **Public log is clean:** no tokens, no environment dumps, no package output (only the expected fixed messages).
4. **Artifact integrity:** the artifact sha256 is recorded, and its files match their `status.json` entries.
5. **Lockfiles reviewed** with `lockfile_review.py`:
   - registry URLs only;
   - integrity hashes on every entry;
   - no `git`, `file:` or tarball-URL dependencies;
   - versions consistent with the R0 and I4 manifests.
6. **Binary candidates:** every first URL and final URL is inside `binary_hosts`, every candidate has sha256 and size, and the provenance type is stated.
7. **Chromium comparison:** a mismatch is reported, not hidden.
8. **Cleanup checklist:** §6 is complete, with the variable absent afterwards.

**What PASS leads to:** a PASS here is **input** to the next phase, not trust. Populating `i4_test_sha`, `binaries`, the reviewed R0 lockfile and `requirements.txt` on `main` is a **separate code-owner PR**, and so is any tests-workflow activation. Each needs its own approval.

## 8. Gate behaviour: re-runs and concurrent dispatches

**Re-runs:**
- **Re-run jobs / Re-run failed jobs** re-evaluates the job `if`, with the **same commit and ref** as the original run and the **re-running user** as `triggering_actor`, and it reads the variable **as it is at re-run time**.
- **With the variable deleted:** a re-run is **skipped**.
- **While the variable exists:** a re-run by `drknss89` would run again.
- **Plan:** **no re-runs.** Any second attempt is a **new dispatch under a new approval**. The `-<attempt>` suffix in the artifact name makes any re-run visible.

**Concurrent dispatches:**
- Both C1 workflows share the concurrency group `darts-emulator-ci` with `cancel-in-progress: false`. At most **one** run executes. A second dispatch waits as *pending*, and a third replaces (cancels) the pending one. A running job is never cancelled by a newer dispatch.
- **Within the A1 window:**
  - a stray second prepare dispatch would only queue;
  - deleting the variable before it starts makes its job **skip** when it is evaluated;
  - a tests dispatch would stop in `ci_targets.py`.
- **Plan:** exactly one dispatch, and preflight step 2 ensures nothing else is queued.

**Other actors and branches:**
- only users with write access can dispatch;
- any actor other than `drknss89`, or any ref other than `main`, makes the job skip, even while the variable is set.

## 9. Fixture-test gap (`env_isolation_check.py`)

**Not a blocker for A1.**
- `env_isolation_check.py` is an **I4 staging-site tool**. It is **not** among the 16 C1 files and is **not used** by either C1 workflow; `main` has no `.github/**/env_isolation_check*`.
- The A1 isolation check is `ci_isolation_check.py`. It has its own unit tests (I0–I14, inconclusive handling) and root integration scenarios A–K (11/11 at R28).
- **Recommendation:** add a fixture-based unit test for `env_isolation_check.py` before **I4 staging activation or C2**, whichever uses it first, as its own small reviewed change.
