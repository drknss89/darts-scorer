# A1: controlled first activation of `emulator-deps-prepare` (PROPOSAL ONLY, NOT AUTHORIZED TO RUN), Revision 2

**Scope:** one owner dispatch of `.github/workflows/emulator-deps-prepare.yml` on `main` at
`17943c79166289b8d3bad39ec0be99b4abd87632`.

Nothing here has been done.

**Revision 2** (ChatGPT review 7531371804). R2 changes only this document: no code, no workflow and no settings.
1. **Variable deletion is not a control** for runs that are already queued or for re-runs. Documented GitHub behaviour is separated from unverified behaviour (§4.0). Any unexpected queued or running run is explicitly cancelled, and its terminal state is verified. The R2 text also covers re-run actor privileges and the uncertainty about when the variable value is read.
2. **Cleanup on cancellation, forced termination or job timeout:** `always()` is not guaranteed there. The plan separates *attempted* from *verified* cleanup, and fails closed on any missing evidence (§5).
3. **The time limits are manual:** the 15-minute limit is not enforced by anything. R2 adds recovery for browser or network loss, an explicit owner fallback, deletion of the variable right after the gate passes *or on any uncertainty*, and **no retries** (§4).
4. **The tests workflow *can start*** while the shared gate is enabled, even though target validation then stops it. Dispatching it is not authorized (§4.3).
5. **The artifact is handled as an untrusted archive:** its contents are never executed (§7).

**Labels used in R2:**
- **[GH-doc]:** stated in GitHub's documentation (URL given).
- **[repo]:** read from the workflow files on `main`.
- **[unverified]:** not documented, or not checked by Claude. The plan does not rely on it. Executing it requires **separate, explicit owner approval**.

**Not part of A1:**
- the tests workflow;
- `targets.json` changes;
- environments, secrets, OIDC, IAM or settings changes other than the single temporary variable;
- Firebase or deployment;
- C2.

## 0. No-drift baseline (Claude, read-only, 2026-12-08; re-checked for R2: unchanged)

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

## 4. Owner procedure (only after separate approval)

### 4.0 Gate semantics: what is documented and what is not

**Documented by GitHub:**

| # | Statement | Source |
|---|---|---|
| D1 | A job's `if` is processed by GitHub Actions, and the job is sent to a runner only if the result is true. | [GH-doc] https://docs.github.com/en/actions/reference/workflows-and-actions/contexts (context availability) |
| D2 | `jobs.<job_id>.if` can use `vars`. | [GH-doc] same page |
| D3 | A re-run uses the **same `GITHUB_SHA` and `GITHUB_REF`** as the original event. | [GH-doc] https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs |
| D4 | A re-run uses the **privileges of the actor who triggered the original run**, not those of the person re-running it. `github.triggering_actor` is the person who started the re-run. | [GH-doc] same page; https://github.blog/changelog/2022-07-19-differentiating-triggering-actor-from-executing-actor |
| D5 | People with **write** permission can re-run. Re-runs are possible **up to 30 days** after the original run, at most 50 times. A run **cannot be re-run while its workflow is disabled**. | [GH-doc] re-run page (GHES mirrors of the same text) |
| D6 | A concurrency group has at most one running and one pending item. A newly pending item **cancels the existing pending item**, unless `queue: max` is set (it is not set here). | [GH-doc] https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency |
| D7 | Every hosted job runs on a **new VM that is decommissioned** when the job ends. | [GH-doc] https://docs.github.com/en/actions/how-tos/manage-runners/github-hosted-runners/use-github-hosted-runners |

**Not documented, or not verified:**

| # | Question | Status | How the plan handles it |
|---|---|---|---|
| U1 | **When is `vars.DARTS_EMULATOR_CI` read** for a job that waits in the concurrency queue? At dispatch, at queue entry, or when the job is assigned? | **[unverified]** | Do not rely on deleting the variable to stop a run that is already queued: **cancel it**. |
| U2 | **Does a re-run read the variable's *current* value or a snapshot** from the original attempt? | **[unverified]** | **No re-runs**, and any re-run that appears is **cancelled**. |
| U3 | **Does a running job ever re-read `vars`?** | Not for this workflow: **no step uses `vars`** [repo]. The only use is the job `if` (D1). | — |

**What follows for the gate:**
- **Re-runs:** by D3 and D4, a re-run by any user with write access passes the `triggering_actor` check **only if that user is `drknss89`**. Its outcome then depends on U2. The re-run privileges would be the original actor's: `contents: read` only, no secrets.
- **Who can dispatch:** any user other than `drknss89` with write access can dispatch, but their job is **skipped** by the actor check. A dispatch from any ref other than `main` is skipped by the ref check.
- **Emergency fallback E2 (§4.4):** **Actions → the workflow → ⋯ → Disable workflow** stops new runs and re-runs (D5). It is an owner-only action, used only if deleting the variable or cancelling a run cannot be done.

### 4.1 Preflight (owner, about 2 minutes; stop on any unexpected answer)
1. **`main` has not moved:** `main` shows `17943c7` ("Merge pull request #17…"). If it has moved, **stop**.
2. **Nothing is running:** the Actions list has **nothing Queued, Waiting or In progress**. Wait if a Pages run is in progress.
3. **Both workflows are idle:**
   - "Emulator dependencies - prepare for review (credential-free)" has **0 runs**;
   - "Emulator tests - R0 and P3 (credential-free)" has **0 runs**;
   - neither is disabled.
4. **No variables exist:** **Settings → Secrets and variables → Actions → Variables → Repository variables** is **empty**.
5. **A second way in is ready:** the GitHub app or a browser on a **second device** (for example the phone), signed in, open on that same Variables page. This is the recovery path in §4.4.
6. **Write down** the time and the current Actions run count.

### 4.2 Enable, dispatch, disable
The time limits in this section are **manual. Nothing enforces them.**
- **Target:** the variable exists for under 5 minutes.
- **Hard limit:** 15 minutes. On reaching it, follow §4.4 even if everything looks fine.

1. **Set the variable:** **New repository variable**, `DARTS_EMULATOR_CI` = `enabled`. Note the time **T0**.
2. **Dispatch once:** **Actions → Emulator dependencies - prepare… → Run workflow → Branch: main → Run workflow.** Press it **once**. If nothing seems to happen, **do not press again**: refresh the page and look for the run (§4.4 R1).
3. **Find the run:** a new run appears. Open it.
4. **Delete the variable as soon as either of these happens:**
   - the job **`prepare`** shows **In progress** (D1: the gate was evaluated and passed); or
   - **anything is uncertain:** the job is still Queued after 2 minutes, two runs appeared, the job shows Skipped, the page will not load, or you are interrupted.

   To delete it, go to **Settings → … → Variables**, delete `DARTS_EMULATOR_CI`, and confirm the list is empty. Note the time **T1**.
5. **Check for extra runs:** look at the Actions list again. If **any run other than the one intended** is Queued, Waiting or In progress (a second prepare run, any `Emulator tests` run, or a re-run attempt), **cancel it** and confirm its terminal state (§4.4 R3).
6. **If the intended job was Skipped, or never started:** cancel the run if it is not finished, then **stop and report**. **No retry**: a new attempt needs a new approval.

**Once the variable is deleted (step 4),** the intended run continues on its own, for up to 90 minutes. The owner only watches it.

### 4.3 The tests workflow while the gate is enabled
- **It can start:** `emulator-tests.yml` has the **same job gate** [repo]. If it is dispatched by `drknss89` while the variable exists, its job **starts on a runner**.
- **What it does then:**
  - it checks out the trusted tools;
  - `ci_targets.py tests` **stops** (`main` has no reviewed `.github/ci-tests/r0/package-lock.json` or `requirements.txt`, and `binaries` is `null`);
  - every later step is skipped. The `collect`, `clean`, `ev` and upload steps require `steps.sandbox.outcome == 'success'`, and the sandbox step never ran [repo].
- **Nothing third-party runs, but it would still be a real run on a runner.** It is **not authorized**. If one appears, **cancel it** (§4.2 step 5) and report it as a deviation.

### 4.4 Recovery and fallback
| ID | Situation | Owner action |
|---|---|---|
| R1 | Browser crash, page error, or not sure whether the dispatch was sent | **Do not dispatch again.** From either device, open the Actions list. **No run:** delete the variable, stop, report. **One run:** carry on from §4.2 step 4. **Two or more runs:** delete the variable, keep the **oldest** prepare run, cancel the others (R3). |
| R2 | Network or device lost while the variable exists | On the **second device** (§4.1 step 5): delete the variable **first**, then review the Actions list as in R1. Optional command line: `gh variable delete DARTS_EMULATOR_CI -R drknss89/darts-scorer`. |
| R3 | A run must be cancelled | Open the run → **Cancel workflow**. A cancelled run is not finished until it shows **Cancelled** (completed). [GH-doc] Cancellation re-evaluates step conditions, lets `always()` steps run, and **forcibly terminates** whatever is still running after a **5-minute** cancellation timeout: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation. If a run is **still not Completed 10 minutes after the cancel**, record it as **stuck**, do not start anything else, and report. GitHub notes that self-service cancellation may not clear a stuck run, and that a stuck run in a concurrency group can block that group. |
| R4 | The variable cannot be deleted, or a run cannot be cancelled (UI failing on both devices) | **Emergency fallback E2:** **Actions → each emulator workflow → ⋯ → Disable workflow**. This blocks new runs and re-runs (D5). Report it. Re-enabling either workflow later needs approval. |
| R5 | Unsure about anything, at any point | Delete the variable first. Then cancel every emulator run that is not already completed. Then report. **No retries.** |

## 5. Timeout, cancellation and failure: attempted vs verified cleanup

### 5.1 The two kinds of cleanup
- **Attempted cleanup:**
  - the `collect` and `clean` steps run under `if: always() && steps.sandbox.outcome == 'success'`, and `ci_run.sh` has its own traps (INT/TERM/HUP) and timeouts;
  - on cancellation these steps *may* run, but only until GitHub's **5-minute** cancellation timeout, after which everything is **forcibly terminated** (§4.4 R3);
  - a job timeout is reported by GitHub as a cancellation of the job [GH-doc, workflow syntax `timeout-minutes`: "automatically cancels it"]. **Whether `always()` steps get time after a job timeout is [unverified].**
  - **A forced termination or a lost runner gives no guarantee at all.**
- **Verified cleanup:** **only** when the `clean` step **succeeded**, which means `cleanup_verify.py` confirmed every started sandbox step, **and** a published `status.json` records it.
- **Anything else** is *unverified* (never assumed). This applies even if the attempted cleanup probably ran.
- **What this means for safety:** there is no persistent machine to clean. Each job runs on a **fresh VM that is decommissioned** afterwards (D7), and A1 holds **no secrets or cloud credentials**. Unverified cleanup therefore affects **evidence**, not exposure.

### 5.2 Outcome table (fail closed)
| Outcome | Cleanup | Evidence | A1 result |
|---|---|---|---|
| All steps exit 0; `clean` succeeded; files valid; `status.json` says PASS | **verified** | `emulator-prepare-pass-<run_id>-1` | candidate PASS; §7 review decides |
| A workload step failed, or a file is absent or invalid, but `clean` succeeded | **verified** | `emulator-prepare-diagnostic-…`; `status.json` says **"DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE"** | **FAIL** (diagnostic only) |
| Isolation proof failed or was inconclusive | verified or unverified | DIAGNOSTIC at most | **FAIL** |
| Step timeout or interruption (exit 124 or 137; runner exit 3) | as recorded | **none** (`Excluded`) | **FAIL** |
| Cancelled by the owner or by concurrency | **attempted, unverified** | none (`!cancelled()`) | **FAIL** |
| Job timeout (90 minutes), forced termination, or lost runner | **unverified** | none | **FAIL** |
| Run completed but **no artifact**, artifact expired, `status.json` missing or unreadable, the zip fails §7.1, or the run conclusion and `status.json` disagree | unverified | missing or invalid | **FAIL** |

**No outcome other than the first row can count as PASS.** In every row:
- **no re-run and no retry**;
- §6 is completed;
- the run URL, conclusion, T0 and T1 are reported.

## 6. Mandatory manual cleanup and verification checklist (after every outcome)
1. **No variables remain:** **Settings → Secrets and variables → Actions → Variables** is empty (`DARTS_EMULATOR_CI` and `DARTS_SCHEDULED_CHECKS` absent). Record T1.
2. **Every emulator run is finished:** every `Emulator …` run shows **Completed** with a conclusion (Success, Failure, Cancelled or Skipped). None is Queued, Waiting or In progress. Any run that is not finished goes through §4.4 R3.
3. **Exactly the intended runs exist:**
   - **one** prepare run, attempt **1**;
   - **zero** tests runs, or the only ones present are **cancelled** deviations, which are reported;
   - every other new run is a Pages run.
4. **No re-run:** the run page shows no "Attempt #2" or higher.
5. **Nothing else changed:**
   - environments and secrets unchanged;
   - no workflow disabled, or E2 is reported if it was used;
   - `main` is still `17943c7`.
6. **Report to issue #10:**
   - the run URL;
   - the conclusion;
   - T0 and T1;
   - the §5.2 row that applies;
   - answers to items 1–5;
   - any deviation, and any use of R1–R5.

**Afterwards, Claude independently checks** items 2–4 and `main`. The variables and environments remain **owner-attested**, because those APIs return 403 from Claude's session.

## 7. Artifacts: untrusted handling, retention and review criteria

### 7.1 Untrusted-archive procedure
**The zip is untrusted input. Nothing in it is ever executed, installed or opened by an application that could run it.** Its contents were produced from third-party registries.
1. **Download it into an empty folder** of its own, for example `C:\a1-review\`. Do not extract it anywhere else.
2. **Hash it before opening:** `Get-FileHash .\<zip> -Algorithm SHA256`. Record the hash.
3. **List the entries without extracting:**
   ```
   Add-Type -A System.IO.Compression.FileSystem
   [IO.Compression.ZipFile]::OpenRead("$PWD\<zip>").Entries | Select FullName,Length
   ```
   It must show **only** these entry names, each with no folder, no `..` and no absolute path:
   - `status.json`;
   - plus, depending on the run, some of `r0-package-lock.json`, `rules-tests-package-lock.json`, `requirements.txt`, `binaries-candidates.json`, `chromium-origin-comparison.json`.

   Sizes must be within the bounds in §7.3. **Anything else means stop: FAIL, and do not extract.**
4. **Only then extract** into a sub-folder.
5. **Read the files as text or JSON only.** Use a plain text viewer, or `Get-Content`, or the JSON tooling below.
   - **Never** run `npm install`, `pip install`, `npm ci` or any script against these files.
   - **Never** open the URLs they contain in a browser that is signed in.
   - **Never** download the listed binaries from those URLs.
6. **Claude's review copy:** if Claude reviews the zip (for example the owner attaches it), Claude does the same:
   - it goes into a new empty directory;
   - its entries are listed and checked **without extracting** (Python `zipfile` run with `-I` from a different directory);
   - only text is parsed;
   - nothing is installed or executed.

### 7.2 Retention
- **Keep window:** the artifact is kept for **14 days**. The owner downloads it **within 2 days** of the run, so the review is not lost to expiry.
- **Missing artifact:** if it is missing or expired before §7.1 has been done, the result is **FAIL** (§5.2).
- **Afterwards:** keep the zip and its sha256 until the review closes. The copy on GitHub may then be left to expire.

### 7.3 Independent review criteria (all must hold for PASS)
1. **Run identity:** `main` @ `17943c7`, `workflow_dispatch`, `drknss89`, **attempt 1**, conclusion success. §6 complete, with no unexplained deviation.
2. **Artifact and class:** the artifact name contains `-pass-`, and `status.json` gives class **PASS**. All five workload steps (`locks`, `deps`, `discover`, `candidates`, `compare`) exited 0, with cleanup **verified** for each.
3. **Archive checks:** §7.1 passed. Entry names and sizes are within these bounds:
   - lockfiles ≤ 8 MiB each;
   - `requirements.txt` ≤ 64 KiB;
   - each JSON ≤ 64 KiB.

   The sha256 is recorded.
4. **Public log:** the isolation proofs passed, with nothing UNVERIFIED or inconclusive. There are no tokens, no environment dumps and no workload output.
5. **Lockfiles reviewed** (`lockfile_review.py`, run **by Claude on the extracted text in an isolated directory**):
   - registry URLs only;
   - integrity on every entry;
   - no `git:`, `file:` or tarball-URL dependencies;
   - consistent with the R0 and I4 manifests.
6. **Binary candidates:** every first URL and final URL is inside `binary_hosts`. Each candidate has sha256, size and a stated provenance type.
7. **Chromium comparison:** the result is reported as found, whether it matched or not.

**A PASS is input to the next phase, not trust.** Changing `targets.json` or the reviewed lockfiles on `main`, and any activation of the tests workflow, are separate code-owner PRs, each with its own approval.

## 8. Concurrency and re-runs: summary
- **Concurrency:** both C1 workflows share the group `darts-emulator-ci`, with `cancel-in-progress: false` and no `queue: max` [repo].
  - **Running item:** at most **one runs**, and it is never cancelled by a newer dispatch.
  - **Pending item:** a newer pending item **cancels the older pending one** (D6).
  - **Duplicates:** a stray duplicate dispatch therefore queues, and may displace another pending run. In either case the plan **cancels it explicitly** (§4.2 step 5). The plan does not rely on the variable having been deleted, because of U1.
- **Re-runs:**
  - the plan contains **none**;
  - any re-run that appears is **cancelled** (§4.4 R3) and reported (§6 item 4);
  - variable deletion is **not** relied on to stop it (U2);
  - workflow disable (E2) is the documented block (D5).

## 9. Fixture-test gap (`env_isolation_check.py`)

**Not a blocker for A1.**
- `env_isolation_check.py` is an **I4 staging-site tool**. It is **not** among the 16 C1 files and is **not used** by either C1 workflow; `main` has no `.github/**/env_isolation_check*`.
- The A1 isolation check is `ci_isolation_check.py`. It has its own unit tests (I0–I14, inconclusive handling) and root integration scenarios A–K (11/11 at R28).
- **Recommendation:** add a fixture-based unit test for `env_isolation_check.py` before **I4 staging activation or C2**, whichever uses it first, as its own small reviewed change.
