# A1 incident 1: sandbox failed the trusted-path check on the hosted runner. Diagnosis and proposed correction (PROPOSAL ONLY)

**Status:**
- **A1 FAIL.** No evidence was produced, and cleanup is not verified.
- This document is a read-only diagnosis plus a proposal.
- **Nothing has been implemented, re-run, dispatched or activated.** Implementing the correction is a later, separately approved change: a code-owner PR to `main`, followed by a new A1 approval.

## 1. Facts (read-only, Claude, 2026-12-08)

**The run:**

| Item | Value |
|---|---|
| Run | `48165005558`, "Emulator dependencies - prepare for review (credential-free)", `workflow_dispatch` |
| Attempt | **1** (`attempts/2` returns 404, so there was **no re-run**) |
| Actor / triggering actor | `drknss89` / `drknss89` |
| Ref, commit | `main`, `17943c79166289b8d3bad39ec0be99b4abd87632` |
| Timing | created 21:25:22Z; the job ran 21:25:27Z–21:26:27Z; run conclusion **failure** |
| Job | `147827393557` `prepare`; runner image **ubuntu-24.04, version 20261129.29.1** |
| Token permissions (job log) | `Contents: read` only |

**The steps:**
- Steps 1–5 succeeded: set up job, trusted-tools checkout, reviewed targets, R0 checkout, I4 checkout.
- **Step 6, "Sandbox", failed** after about 53 s (21:25:31.67Z → 21:26:24.93Z). The public log shows only:
  ```
  TRUSTED-PATH FAIL ancestor /opt writable by group/others
  trusted path NOT verified (1 failed, 0 inconclusive)
  ##[error]Process completed with exit code 1.
  ```
- **Steps 7–16 were all skipped.** That includes the isolation proof, all five workloads, collect, clean, publish and upload.
- The checkout post-steps (steps 30–32) and "Complete job" succeeded.

**Afterwards:**
- **Artifacts:** 0.
- **Repository:** `main` is unchanged (`17943c7`).
- **Run counts:**
  - total Actions runs **74**, i.e. 73 + this one; there are no other new runs;
  - **0** queued and **0** in progress;
  - the tests workflow has **0** runs, and prepare has exactly **1**.
- **Variables:** the owner reports the repository variables are empty after removal (owner-attested; the variables API is 403 from this session). The owner's enable and delete times are still pending.
- **Log handling:**
  - the job log was downloaded only to a private temporary directory and read only around step 6;
  - the only "token"/"secret" occurrences are GitHub's masked `token: ***` lines on the checkouts and the "Secret source: Actions" header;
  - nothing sensitive is reproduced here;
  - the local copy was deleted after this analysis.
- **The gate:** the job ran, so the job gate **passed**. Deleting the variable is **not** the cause of the failure.

## 2. Root cause

The failure is **in the runner image** (cited lines below are in `actions/runner-images`, `main` @ `fb760e6754e21454952fdfe402861e0d4ec54757`):
- **`/opt`:** `images/ubuntu/scripts/build/configure-system.sh` lines 14–15 run `chmod -R 777 /opt`. The same file also runs `chmod -R 777 /usr/share` (lines 12–13).
- **Other world-writable trees in the same image:**
  - `/opt/hostedtoolcache` (`configure-environment.sh`: `chmod -R 777 $AGENT_TOOLSDIRECTORY`);
  - **`/usr/local/bin`** and `/usr/local/lib/node_modules` (`install-nodejs.sh` lines 24–25);
  - `/usr/lib/jvm` (`install-java-tools.sh` line 71).

So **`/opt` is mode 0777 on the hosted runner.**
- C1 installed the trusted tools to `/opt/darts-ci`.
- `trusted_path.py` requires **every ancestor** to be root-owned and **not** group- or other-writable.
- It correctly refused, and `ci_sandbox.sh` (`set -e`) stopped at its call on line 53.

**The control worked as designed.**
- **Why the check exists:** with `/opt` world-writable, the sandbox user could have renamed `/opt/darts-ci` away and put its own directory in its place between steps.
- **What that would have allowed:** every later `sudo … /opt/darts-ci/…` would then have run attacker-controlled code **as root**.
- **What the check means:** refusing here is the intended fail-closed behaviour, not a false positive.
- **Why tests missed it:** the C1 reviews and the local integration runs used a container whose `/opt` is the Ubuntu default (0755). No test reproduced the hosted image's permissions.

## 3. Second, more serious finding: root commands resolved through a world-writable `PATH` directory

This is not the cause of the failure. **It must be fixed together with the `/opt` correction.** If only the tool directory were moved, the next run could proceed into an exploitable state.

- **How commands are resolved now:**
  - The workflows run `sudo bash …`, `sudo python3 …` and `sudo cat …`, and run bare `python3 …` as the runner user after the sandbox exists.
  - `ci_run.sh` runs bare `python3`, `setpriv`, `env`, `timeout`, `unshare`, `mount` and `kill` as root.
  - `sudo` resolves commands through `secure_path`. On Ubuntu 24.04 the default is `/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/snap/bin`; this container's `/etc/sudoers` has exactly that line. **That puts `/usr/local/bin` before `/usr/bin`.** The runner user's `PATH` also contains `/usr/local/bin`.
  - The image build scripts cited above do not modify sudoers. That the hosted VM therefore uses the default `secure_path` is **expected, but not observed on the hosted VM**.
- **The attack:** `/usr/local/bin` is **0777** on the hosted image (§2), so **`darts-test` can create `/usr/local/bin/python3`**, or `cat`, `timeout`, `sudo` and so on.
  1. Third-party code runs as `darts-test` in `deps`, offline in `discover`, and later in the tests workload.
  2. It plants such a file.
  3. The next root step resolves the planted file first, and it **runs as root**. A runner-user step, such as `evidence_publish.py` or `/usr/bin/git` in the checkout post-steps, would likewise run a planted file **as the runner user**, which holds the job's runtime token and the read-only `GITHUB_TOKEN`.
- **Why the isolation checks don't see it:** neither `trusted_path.py` nor isolation check I14 covers this, because they check the tool directory, not the resolution of the commands that are executed.
- **What else the sandbox can change:** more generally, the sandbox user can make **lasting** changes to world-writable system trees. Examples:
  - `/usr/share`, which includes the files behind `/etc/ssl/certs` hash links;
  - `/usr/lib/jvm`, the JVM the emulator later uses;
  - `/usr/local/lib/node_modules`;
  - `/opt/hostedtoolcache`.

  These changes survive into later steps of the same job.

## 4. Partial sandbox setup: what happened and what it means

**What `ci_sandbox.sh` had already done** when the check failed, in order:
1. created the user `darts-test`;
2. removed it from the privileged groups;
3. set the runner's home to `chmod 0750`;
4. appended the sinkhole to `/etc/hosts`;
5. added the `iptables`/`ip6tables` owner rules;
6. created `/opt/darts-ci` and copied the tools into it;
7. created `/var/lib/darts-ci` (0700);
8. wrote `isolation.json`.

**It had not:** created `/home/darts-test/w` or copied any code into it.

**What follows from that:**
- **No third-party code ran:** steps 7–12 were skipped. No `darts-test` process was started, and no sandbox network or credential exposure occurred.
- **The leftovers lived only on the job VM,** which GitHub decommissions after the job ([GH-doc], see the A1 plan, item D7). They cannot affect any later run.
- **`collect` and `clean` were skipped** because `steps.sandbox.outcome != 'success'`. **The partial setup was therefore not verified as cleaned up** (A1 R2 §5: *unverified*). Because of the ephemeral VM, this is an evidence gap, not an exposure.
- **The 53-second duration** is not attributed to any one command. The public log shows nothing between the start of step 6 and the failure.

## 5. Proposed correction (not implemented): strengthening only, no check relaxed

**Rejected options:**
- relaxing `trusted_path.py`, for example accepting 0777 or treating the sticky bit as safe;
- `chmod` on any hosted-image directory;
- keeping `/opt`.

### P1. Move the trusted tools to `/usr/lib/darts-ci`
- **Where:**
  - root:root 0755, files 0644;
  - ancestors `/`, `/usr`, `/usr/lib`, none of which the image build changes (only the `/usr/lib/jvm` subtree is chmodded);
  - FHS-appropriate for internal programs.
- **What changes:** replace every `/opt/darts-ci` in:
  - both workflows (11 + 9 occurrences);
  - `ci_sandbox.sh`, `ci_run.sh`, `ci_lib.sh`, `ci_isolation_check.py` (`TRUSTED`), `cleanup_verify.py`, `evidence_collect.py` and `fetch_binaries.py` (usage text).
- **Unchanged:** `trusted_path.py` rules, I14 and the per-use re-verification in `ci_run.sh`.

### P2. Read-only preflight before ANY system change
- **New check mode:** `trusted_path.py --ancestors-only DIR`. It applies the **same rules** (root-owned, not a symlink, a directory, not group- or other-writable) to `DIR` and its ancestors, without walking the contents. The existing whole-tree mode is unchanged.
- **Where it runs:** first thing in `ci_sandbox.sh`, **before `useradd`**. It checks these directories (`/bin` and `/sbin` are symlinks on 24.04 and are not used):
  - `/usr/lib`: the parent of P1;
  - `/var/lib`: the parent of the state directory `/var/lib/darts-ci`. Its ancestors were **never** checked before, which makes this a strengthening;
  - `/usr/bin` and `/usr/sbin`: see P3.
- **If any check fails:** exit 2 with a fixed message, before any change has been made, so there is no partial setup.
- **Public output:** the path and the property only.

### P3. Absolute interpreters and commands: no root or runner step resolves through a writable directory
- **Workflows:**
  - `sudo /usr/bin/bash …`;
  - `sudo /usr/bin/python3 -I -S …`;
  - `sudo /usr/bin/cat …`;
  - the runner-side `evidence_publish.py` runs as `/usr/bin/python3 -I -S`;
  - `sudo` itself as `/usr/bin/sudo`.

  `-S` disables `site`, so `.pth` files and the dist-packages directories are not loaded. All trusted tools import only the standard library (checked: argparse … zipfile, plus the in-repo `emulator_runner` and `lockfile_review`).
- **Scripts:** `ci_sandbox.sh` and `ci_run.sh` start with `export PATH=/usr/sbin:/usr/bin`, and call Python as `/usr/bin/python3 -I -S`. `ci_lib.sh` is only sourced and inherits that `PATH`.
- **Executable check:** a new check, `trusted_path.py --exec FILE…`, verifies **each command executed as root** after the sandbox exists, at its resolved real path. Each must be:
  - a regular file;
  - root-owned and not group- or other-writable;
  - with trusted ancestors.

  The commands: `python3`, `bash`, `setpriv`, `env`, `timeout`, `unshare`, `mount`, `kill`, `pgrep`, `pkill`, `cat`, `sudo`. The check runs in P2 and again in `ci_run.sh` before each use, like the tool tree.
- **Where the runner user still resolves commands:** the checkout post-steps resolve `git` through the runner's `PATH`. This is covered by **P4**, which stops the sandbox user from writing anywhere on that `PATH`.

### P4. Read-only system for the sandbox user in every step (online as well as offline)
- **What changes:** `ci_run.sh` already creates a mount namespace for offline steps. P4 runs **every** sandbox step (online and offline) in its own mount namespace with a **read-only view of `/`**:
  - `mount --make-rprivate /`, then a recursive read-only bind of `/` within that namespace only;
  - writable binds limited to an allowlist: `/home/darts-test`, a **private** tmpfs on `/tmp`, `/var/tmp` and `/dev/shm`, and the existing tmpfs `/run` (offline).
- **What it achieves:**
  - nothing the sandbox writes can reach `/usr/local/bin`, `/usr/share`, `/opt`, `/usr/lib/jvm` or any other shared tree, so nothing persists into later root or runner steps;
  - it removes the problem class in §3 instead of listing writable directories one by one;
  - the Playwright and Firebase binaries already install under `/home/darts-test` (`fetch_binaries.py` destinations under `$HOME/.cache`).
- **New isolation check I15,** in the existing in-namespace pre-check, run before every workload in both modes: a write test on representative shared paths must fail with `EROFS`, `EACCES` or `EPERM`:
  - `/usr/local/bin`;
  - `/usr/share`;
  - `/opt`;
  - `/usr/lib/jvm`, if present;
  - `/var/lib`.

  The allowlisted paths must stay writable. **Anything else is FAIL or UNVERIFIED, and the step stops** (exit 97, as now).

### P5. Partial-setup reporting (not reversal)
- **What changes:** `ci_sandbox.sh` gets an `EXIT` trap that prints one fixed line, `sandbox setup stopped at stage N/8`. It prints no paths and no values.
- **What does not change:**
  - no attempt is made to reverse earlier stages, because the VM is discarded (D7);
  - `collect` and `clean` stay conditional on a successful sandbox;
  - the evidence classification is unchanged: no artifact means FAIL.

## 6. Regression tests to add (in the same proposal)

**Static checks (`test_ci_tests.py`):**
- no `/opt/darts-ci` remains anywhere;
- no workflow `run:` uses a bare `sudo`, `sudo bash`, `sudo python3`, `sudo cat` or `python3` after the sandbox step;
- the first command in `ci_sandbox.sh` and `ci_run.sh` is the fixed `PATH` export;
- every root Python call is `/usr/bin/python3 -I -S`;
- `TRUSTED` agrees across files.

**Unit tests (`trusted_path`):**
- an ancestor with mode 0777, 1777 (sticky) or 0775 fails, which reproduces the `/opt` failure;
- an ancestor that is a symlink fails, as `/bin` would;
- `--ancestors-only` never walks the tree contents;
- `--exec` fails on a writable file or ancestor, a non-root owner or a non-regular file.

**Root integration (`tests/integration_ci_run.sh`, in this container) reproducing the hosted image:**
- **Setup:** a private mount namespace in which tmpfs is mounted over `/opt`, `/usr/local/bin` and `/usr/share/<scratch>`, with the image's modes applied (`chmod 777`, following `configure-system.sh` and `install-nodejs.sh`).
- **Scenario L, old layout:** C1 as merged fails with exactly the hosted message.
- **Scenario M, P2:** with `/usr/lib` made writable in the namespace, the preflight stops **before** `useradd`, and the user `darts-test` does not exist afterwards.
- **Scenario N, planted programs (P3):**
  1. a `darts-test` step writes `/usr/local/bin/python3`, `cat` and `timeout` canaries;
  2. the write must be refused (P4);
  3. with P4 artificially disabled for the test, the next root step and `evidence_publish.py` must still not execute any canary.
- **Scenario O, I15:** I15 passes with P4, and fails when the read-only bind is removed.
- **Scenarios A–K:** all pass unchanged.

**Hosted confirmation:** only through a **new owner-approved A1 run** after these changes are merged. The P2 preflight makes any remaining hosted-image difference fail **before** setup, with only path and property printed.

## 7. Scope and approvals
- **Proposal-only changes, when authorized:** in `proposals/infra/`, the files `ci/ci_sandbox.sh`, `ci/ci_run.sh`, `ci/ci_lib.sh`, `ci/trusted_path.py`, `ci/ci_isolation_check.py`, `ci/cleanup_verify.py`, `ci/evidence_collect.py`, `ci/fetch_binaries.py` (text only), both workflows, the tests, the C1 diff regenerated as a new C1.1 patch, and the plan.
- **Unaffected:**
  - **targets, evidence formats and gate:** `targets.json`, evidence formats and classification, and the workflow gate and permissions;
  - **app:** the app itself.
- **Then, each separately approved:** independent review, a code-owner PR to `main`, and a fresh A1 approval using A1 R2, with the times re-recorded.
