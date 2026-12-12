# Consolidated source review manifest: revisions 22-30 and C1.1 (issue #10, Milestone 8)

(File name kept from revision 25 so links stay stable. Revision 26 changes are marked **R26**.)

**Purpose:** one package for ChatGPT's independent source review (comment 7523748811). It is **not** a substitute for that review, and Claude's own review is not one either. Proposal only: nothing here is active, and no workflow has run.

## 1. Commits and ranges
| Revision | Commit on `proposal/infra-automation` | Content |
|---|---|---|
| 22 | `523396ac48bb3ba892ac30d292ffcfd95f75576c` | six corrections to R21: fail-closed owner runner, first-failure stop, private work dirs, full SHA-512 SRI, dispatch-only + two-key schedules, verifier environments |
| 23 | `50ce5866d2dec61033d2dcb0dce25ccc5c676f45` | option C: credential-free emulator CI (sandbox user, isolation check, reviewed lockfiles) |
| 24 | `46c2cb9702c7877ff4fd47da305e9e1a94b6f064` | five corrections: offline namespace, no raw output, reviewed binary sha256, root-owned tools, evidence hardening |
| 25 | `ea91a5fe9a0308b72c31467f28294c967200a48b` | in-namespace pre-check, fail-closed cleanup, binary provenance, this manifest, C1 diff |
| 26 | `41d60b523499f369253617dad757ef916214fb51` | **R26:** pgrep/pkill three-way detection (`ci_lib.sh`), hop-by-hop redirect validation, Chromium provenance investigation |
| 27 | `aea3c32b0e7544e95b851ca56e2ee53ad675398a` (+ `21063a4` documentation) | **R27:** Chromium option B comparison procedure (prepare only; hashes and sizes; fail closed; common-origin limits) |
| 28 | `ef5b9bd75361c71b2bb0350a1f2a9b6870d15ddf` (+ `b35ae01` checklist) | **R28:** inconclusive isolation and trusted-path evidence = UNVERIFIED; positive audit summaries; PASS/DIAGNOSTIC/excluded evidence classes |
| 29 | `68d7f1d953c13e5b94ff346f5d7abdb88275f491` | **R29:** evidence summary consistency (duplicates, order, exit/count/failure consistency against the trusted runner) |
| 30 | `ff9d26f86fc24d05f864a6587c9d83d271a74616` | **R30:** cross-filesystem-safe binary installation (staging on the destination's filesystem, verify staged bytes, atomic no-overwrite publication, cleanup) |
| C1.1 | `5422fcc6ade6f62569fdbb661ba99672bc855d5f` | **C1.1:** A1 incident 1 correction P1-P5: tools in /usr/lib/darts-ci, read-only preflight before any change, absolute commands + root execution closure, read-only system for every sandbox step (I15), partial-setup report |
| C1.1 R2 | the commit containing this version (reported in issue #10) | **C1.1 R2:** H1 regression tests only (online invariant, hostile-home run, untrusted discovery input); security backlog H2–H5; runtime unchanged |

**Other branches:**
- `infra/i4-review` @ `1310b48e38b06633e71a4e92acbedf600c51e6a2` (I4 content; lockfile pending);
- `security-hardening-v1` @ `e034d14d018d59546967451f1174e14528f357d8` (R0 target);
- `main` @ `9ce2bc5d71baef48bd255a8602c17cb8d9090172`.

**Diff ranges:** `c8604435..523396ac` (R22), `523396ac..50ce5866` (R23), `50ce5866..46c2cb97` (R24), `46c2cb97..ea91a5fe` (R25), `ea91a5fe..41d60b52` (R26), `41d60b52..aea3c32b` (R27), `21063a4f..ef5b9bd7` (R28), `b35ae010..68d7f1d9` (R29), `68d7f1d9..ff9d26f8` (R30), `ff9d26f8..5422fcc6` (C1.1; documents `a64b4e7`, `5a77033`, `2e9439c` in between), `5422fcc6..<C1.1 R2>` (C1.1 R2).

## 2. Files to review (git blob SHA-1 = `git hash-object`; checked by `tests/test_ci_tests.py` Manifest)
| Path (under `proposals/infra/`) | Blob | Lines | Role | Revisions |
|---|---|---|---|---|
| `workflows/ci-tests/emulator-deps-prepare.yml` | `79bcbc362257d40a2fea492ff18433e2d818f790` | 107 | CI workflow: dependency preparation (dispatch-only) | 23-25 |
| `workflows/ci-tests/emulator-tests.yml` | `7d52ae5c888e89c0143eac75b52e741252d3b8db` | 101 | CI workflow: R0 + P3 tests (dispatch-only) | 23-25 |
| `ci/ci_run.sh` | `c57ecdaa9dd9935511782e6293407a162b56a698` | 104 | only path for sandbox commands: drop, offline namespace, in-namespace pre-check, limits, traps, cleanup markers (via ci_lib.sh, R26), public-output filter | 24-26 |
| `ci/ci_lib.sh` | `dce112e70c985a536fc0815d65fb86a1972400c0` | 37 | three-way process state (pgrep 0/1/other), kill_and_verify, cleanup_marker | 26 |
| `ci/ci_sandbox.sh` | `e7371fe95eb035f4d472b6860bcb515e6ab3041f` | 84 | root setup: sandbox user, runner home closed, sinkhole, metadata reject, /opt/darts-ci, isolation.json | 23-25 |
| `ci/ci_isolation_check.py` | `4d47c3fce37d9e9da2446851fc155305f171c255` | 353 | isolation assertions I1-I14 (online/offline, --config) | 23-25 |
| `ci/trusted_path.py` | `9ba47b412cbe3985fc19a87f9566424823d99cc6` | 67 | root-owned, non-writable, no-symlink verification of the tool tree and ancestors | 24 |
| `ci/exec_trust.py` | `6fbb1b46337c07f414d3ecbc124822962a4e0559` | 197 | C1.1: root execution closure (symlink chains, loader, libraries, Python -I -S stdlib) | C1.1 |
| `ci/sandbox_fs.py` | `484274a9a279595ecb757086e241795530759f77` | 153 | C1.1: read-only system view for every sandbox step (mount_setattr AT_RECURSIVE, allowlist, mountinfo check) | C1.1 |
| `ci/netns_lo_up.py` | `6e0cc61f29c3946dfe2266272fa37aeaa2ccd107` | 7 | loopback up inside the new network namespace | 24 |
| `ci/cleanup_verify.py` | `5d207c2ed5b8683e49d32360c50e99ff190cd91b` | 78 | no sandbox process (positively observed; pgrep/pkill errors = NOT VERIFIED, R26) + every started step has a verified cleanup marker | 25-26 |
| `ci/fetch_binaries.py` | `ba5699a5f863bee0e1900301db452ef7af19300f` | 330 | reviewed sha256/size + provenance before download; every redirect hop validated before connecting (R26); Chromium origin-vs-CDN comparison (R27); safe unzip | 24-27 |
| `ci/emulator_runner.py` | `ff7706bcd31ca095528e94e194ef053af3826aba` | 364 | locks / deps / discover / tests; shared fail-closed verdict core | 23-25 |
| `ci/evidence_collect.py` | `e8cfc415090df2fa59906e88d32f6d5978ea67fd` | 62 | allowlisted, O_NOFOLLOW, bounded collection as the sandbox user | 24 |
| `ci/evidence_publish.py` | `3c7737a889d0a7875862e1604082caf48096989e` | 284 | strict schema validation; reject sensitive/unexpected; nothing echoed | 24-25 |
| `ci/ci_targets.py` | `2a00227128b26a38fad5b7cdc1bc5bba2f6e3ee7` | 35 | reviewed targets; no trust on first use; provenance / risk acceptance | 23-25 |
| `ci-tests/targets.json` | `39c9735974db249c4846e89348ea008312a03441` | 30 | reviewed commits, versions, binary hosts, binaries (null) | 23-25 |
| `inspect/lockfile_review.py` | `61192c738becaae70252c11bd00e0e7ebc91a478` | 89 | lockfile checks: exact pins, registry tarballs, canonical sha512 SRI | 21-23 |
| `inspect/owner_r22.py` | `1ba7a24d7941256eedd69aa957e9b16f7055f0fe` | 260 | option B runner (credential-free machine/container); fail-closed core from emulator_runner | 22-23 |
| `inspect/verifier_envs.py` | `e8090c076aa537a4df07cf8a60cbe9a44c1c62cb` | 90 | read-only check of sec-verify / stg-verify (V1-V5) | 22 |
| `workflows/main/env-verify.yml` | `fc99e28873c6a097d3450488201a78ba786761b8` | 65 | dispatch-only verifier workflow (I4 content) | 22 |
| `workflows/main/deploy-monitor.yml` | `1c98761d1acb5741916231403d5cc036d86e8501` | 34 | dispatch-only monitor (I4 content) | 22 |
| `workflows/activation/schedules.diff` | `4652c0877ca5608fc80baa6a80be24fa6f3581c9` | 30 | two-key schedule activation (separate PR, not authorized) | 22 |
| `c1/C1-REVIEW.md` | `f03337acc5676ae2438f9d9dffb1caf08f72a60e` | 130 | C1 review materials: file table with sha256, gate, draft PR text, checklist, merge checks, E1/E2 conditions | 27 |
| `c1/C1-review.diff` | `e6e3e3a4b4ed01c8fbc05fd2fe5052cd13f08d30` | 2592 | C1 placement diff against main 9ce2bc5 (review only) | 25 |
| `tests/test_ci_tests.py` | `50913746b15d78d2ce95e5b9e51f737caf90d5f3` | 1560 | CI static + adversarial tests (117) | 23-25 |
| `tests/integration_ci_run.sh` | `76938628c4d99078f6cb31c95c5549a3d00d8aef` | 194 | opt-in local integration (root, throwaway container): 11 scenarios | 25 |
| `tests/test_owner_r22.py` | `b0ef992f8c6a12d4bf4ec1180b16db78e380ffe0` | 117 | option B runner tests (15) | 22-23 |
| `tests/test_lockfile.py` | `eb8f21bb2f85bda872b680a984269111ea1f048d` | 76 | lockfile tests (8) | 21-23 |
| `tests/test_verifier_envs.py` | `dece365bfd87fa6337cf9cf765c54947a757f5ac` | 73 | verifier environment checker tests (6) | 22 |
| `tests/test_workflow_steps.py` | `352f39a85dea61ead6d4bdbecdfb9840936b6d66` | 208 | workflow static tests incl. schedule activation, verifier boundary (15) | 22 |
| `tests/run_all.sh` | `6171ae11afa6c2ebde453d6c9693acca1adc0c54` | 13 | runs every suite once; suite's own exit status | 22 |

**C1 placement** (`c1/C1-review.diff`, review only):
- `.github/workflows/emulator-deps-prepare.yml`, `.github/workflows/emulator-tests.yml`;
- `.github/ci/` 13 tools (the `ci/*` above, including `ci_lib.sh`, plus `lockfile_review.py`);
- `.github/ci-tests/targets.json`.

## 3. Threat model (option C CI)
**Assets:**
1. Ryan's Google and GitHub credentials (**never present in CI**);
2. the job's `GITHUB_TOKEN` (`contents: read`, used only inside `actions/checkout` before any third-party code) and the Actions runtime token (used only by `upload-artifact`);
3. the integrity of `main` and of the reviewed targets;
4. the public log and artifacts (the repository is public);
5. the integrity of the R0/P3 verdict;
6. production endpoints (the app's database, Hosting, mailer).

**Adversaries:**
- A1: a malicious or compromised npm or PyPI package (direct or transitive);
- A2: a compromised or tampered Chromium or emulator binary (CDN, mirror, transit);
- A3: an untrusted PR or fork, or an outside contributor;
- A4: a compromised collaborator account with write access (`drknss89-claude`);
- A5: malicious test output aimed at the runner (workflow commands, log injection);
- A6: an unexpected hosted-runner image change.

| Threat | Control | Where |
|---|---|---|
| A1 runs code at install | `npm ci --ignore-scripts`; wheels only with `--require-hashes --only-binary=:all: --no-deps`; reviewed lockfiles (exact pins, registry tarballs, sha512) | `emulator_runner.py` deps/locks, `lockfile_review.py`, `evidence_publish.py` |
| A1 steals tokens or credentials at test time | separate uid, empty environment, no capabilities, no new privileges; runner home, workspace, `_temp` and event unreachable; `/proc` of others unreadable; Docker socket unusable; no credential files | `ci_sandbox.sh`, `ci_run.sh`, `ci_isolation_check.py` I1–I7 |
| A1 exfiltrates or reaches production | package code only **offline**: own network namespace (loopback only, no IPv4/IPv6/direct-IP/DNS), empty `/run` (no D-Bus or resolved). **Proved in the same namespace immediately before the workload**; the workload does not start otherwise. Production endpoints sinkholed in `/etc/hosts`; metadata rejected | `ci_run.sh`, `ci_isolation_check.py` I10–I13 |
| A1 tampers with trusted tools | tools in root-owned `/opt/darts-ci`, ancestors root-owned and not writable; verified before every use; `python3 -I` | `trusted_path.py`, I14 |
| A1 persists into a token-holding step | every `ci_run.sh` invocation ends with all sandbox processes killed and their absence **positively observed** (R26: detection errors = NOT VERIFIED, no marker); it refuses to start if any is alive or the state is unknown; `cleanup_verify.py` requires a marker for every started step; upload only if verified and not cancelled | `ci_run.sh`, `cleanup_verify.py`, workflow `clean`/`ev`/upload conditions |
| A1/A5 forges logs or workflow commands | sandbox output only to root-only files; public log shows exit codes and pre-check vocabulary from a file the workload cannot open, inside `::stop-commands::` | `ci_run.sh` |
| A1/A5 poisons evidence | collection as the sandbox user after all its processes are dead: allowlist, `O_NOFOLLOW` per component, regular file, one link, owner, size bounds, strict UTF-8. Publication: strict schemas; sensitive or unexpected content rejected, never redacted-and-published | `evidence_collect.py`, `evidence_publish.py` |
| A2 tampered binary | reviewed sha256 + size checked before install; every redirect hop validated against HTTPS + host/path allowlist **before** connecting (R26); provenance: upstream package checksum (emulator) or a recorded owner risk acceptance (Chromium); safe unzip | `fetch_binaries.py`, `ci_targets.py` |
| A3 untrusted trigger | `workflow_dispatch` only, no inputs; gate: repository id, `refs/heads/main`, `triggering_actor == drknss89`, owner variable `DARTS_EMULATOR_CI == enabled`; no `pull_request*`, `push` or `schedule` | workflows |
| A4 write collaborator | cannot dispatch (triggering_actor gate); cannot set repository variables (owner only, per GitHub documentation); changes to `main` need code-owner review (ruleset) | workflows, ruleset 28885379 |
| A6 image drift | Java 21 path and Node ≥ 20 checked (NOT VERIFIED otherwise); isolation re-proved every run | `ci_run.sh`, `emulator_runner.py` |

## 4. Requirement → control → test
| Requirement (comment) | Control | Tests |
|---|---|---|
| R22-1 fail-closed exit codes | runner decides by real exit + positive summary; `run_all.sh` once per suite | `test_owner_r22.py` Verdicts/Stream; `test_ci_tests.py` Runner |
| R22-2 stop at first failure, keep diagnostics | `stream()` kills the process group at the first `not ok`/`FAIL`/traceback | `test_owner_r22.py` Stream |
| R22-3 safe working directories | `mktemp -d` checks, no deletion | `test_owner_r22.py` Work |
| R22-4 full SHA-512 SRI | `sha512_sri_ok` | `test_lockfile.py` (23 negatives) |
| R22-5 schedule activation | dispatch-only + two keys | `test_workflow_steps.py` ScheduleActivation |
| R22-6 verifier environments | `verifier_envs.py` V1–V5; workflow boundary | `test_verifier_envs.py`; `test_workflow_steps.py` VerifierBoundary |
| R23 minimal permissions, no credentials, pins, no persisted checkout | workflow static rules | `test_ci_tests.py` Workflows |
| R23 lockfile and lifecycle-script policy, R0 transitive dependencies | locks/deps, `lockfile_review` R0 set | `test_lockfile.py`, `test_ci_tests.py` Runner/Publish |
| R24-1 network isolation incl. IPv4/IPv6/direct IP/DNS | offline namespace + empty `/run` | `test_ci_tests.py` Isolation offline negatives; integration A |
| R24-2 no raw output | root-only output, vocabulary filter, stop-commands | `test_ci_tests.py` Workflows (no raw output), `ci_run` static, Publish `nothing_echoed` |
| R24-3 reviewed binary sha256 before execution | `fetch_binaries.py` install | `test_ci_tests.py` Binaries |
| R24-4 trusted tools outside sandbox control | `/opt/darts-ci` + `trusted_path.py` + I14 | `test_ci_tests.py` TrustedPath, Isolation |
| R24-5 evidence hardening | collect/publish | `test_ci_tests.py` Collect, Publish |
| R25-1 isolation in the same namespace before every workload | in-namespace pre-check + exit 97 | `ci_run` static; integration A, B |
| R25-2 fail-closed cleanup (timeout, signal, cancellation, abnormal) + no upload if unverified | limits, traps, background wait, markers, `cleanup_verify`, upload conditions | `test_ci_tests.py` Cleanup, Workflows; integration C–H |
| R25-3 upstream provenance or separate risk acceptance | provenance field | `test_ci_tests.py` Targets, Binaries (upstream, candidates) |
| R25 C1 diff, no new OIDC/write | `c1/C1-review.diff` | `test_ci_tests.py` C1Diff |
| **R26-1** pgrep 0/1/other distinguished at the initial check, cleanup polling and the final check; no marker or publication on detection failure | `ci_lib.sh` (`procs_state`, `kill_and_verify`, `cleanup_marker`), `ci_run.sh`, `cleanup_verify.py` | `test_ci_tests.py` CiLib, Cleanup, `ci_run` static; integration I, J |
| **R26-2** HTTPS + host/path allowlist on every redirect hop before connecting | `fetch_binaries.py` `download()` / `check_url()`, `http.client` single requests | `test_ci_tests.py` Binaries (multi-hop, 18 rejected targets never contacted, intermediate rejection, loop, no Location, 404, first URL) |
| **R26-3** Chromium provenance investigation | plan §45.3 (report only) | n/a: decision for Ryan |
| **C1.1 R2 / H1** online no-untrusted-code invariant | (tests only) | `test_ci_tests.py` OnlineInvariant (3), PostPackageTools (2), UntrustedDiscovery (5) |
| **C1.1** hosted /opt 0777 (run 48165005558) and root PATH escalation | `trusted_path.py --ancestors-only`, `exec_trust.py`, `sandbox_fs.py`, `ci_isolation_check.py` I15, `ci_run.sh` (both modes namespaced, fd-4 pre-check), `ci_sandbox.sh` (preflight, stages), workflows (absolute commands) | `test_ci_tests.py` ExecTrust, SandboxFs, ReadOnlyCheck, C11Static, C11Diff, TrustedPath; `integration_ci_run.sh` L-Q (+A-K) |
| **R30** cross-filesystem install (independent owner run: EXDEV) | `fetch_binaries.py` `install_one`, `download(stage_dir=…)`, `_publish_file`/`_publish_dir`, `sha256_file` | `test_ci_tests.py` CrossDevice (7), Binaries |
| **R29** summary consistency against the trusted runner (duplicates, order, PASS/INFO exit, counts, FAIL consistency; partial DIAGNOSTIC kept) | `evidence_publish.py` `v_entry`, `v_summary`, `classify` (ORDER/TOTALS from `emulator_runner.SUITES`) | `test_ci_tests.py` SummaryConsistency (incl. runner round trip), EvidenceClass |
| **R28-1** inconclusive isolation/trusted-path evidence = UNVERIFIED, blocks the workload | `ci_isolation_check.py` (expected errno sets, strict lstat, walk errors, `guarded`, I0), `trusted_path.py` (exit 1 vs 2) | `test_ci_tests.py` Isolation (inconclusive, completeness), TrustedPathInconclusive; integration A (real namespace) |
| **R28-2** audits PASS only with a positive summary, else informational | `emulator_runner.judge_audit`, `owner_r22.py`, `evidence_publish.v_summary` | `test_ci_tests.py` EvidenceClass `judge_audit`, INFO rules |
| **R28-3** passing evidence needs a successful run and cleanup; DIAGNOSTIC distinguished; timed-out/interrupted excluded | `ci_run.sh` `.status`, `cleanup_verify.py --status-json`, `evidence_publish.classify`, workflow class output | `test_ci_tests.py` EvidenceClass, Workflows; integration K |
| **R27** Chromium option B: exact Google-origin vs Playwright-CDN comparison, pinned version/platform, owner-independent sha256 + size, fail closed, common-origin limits | `fetch_binaries.py compare`, prepare step, `evidence_publish.py` `v_comparison`, plan §46 | `test_ci_tests.py` OptionB, Publish |

## 5. Evidence classes (do not mix)
- **Local unit and adversarial tests:** `tests/run_all.sh` → 380 pass, 20 suites (R29) (Claude's container).
- **Local integration (root, opt-in):** `tests/integration_ci_run.sh` → 11/11 PASS (R26 adds I/J: pgrep failures; R28 adds K: recorded statuses). This is Claude's container with simulated runner paths and Java via a symlink. It is **not** a GitHub runner.
- **GitHub-hosted runner evidence: none.** No workflow from this proposal has run. The first hosted evidence would come from C3 (prepare) and C6 (tests), each separately approved.
- **Owner read-only evidence** (revision 22 steps 0–5) is separate and is not CI evidence.

## 6. Unresolved issues and items to confirm
1. **To confirm in the first prepare run (fails closed if different):**
   - the path and sha256 key of firebase-tools' emulator description;
   - Playwright 1.59's install layout and marker;
   - the CDN host names in `binary_hosts`;
   - whether Chromium archives contain symlinks (refused, so the run would fail).
2. **Chromium provenance:** no authenticated upstream checksum is known. Option B (approved for comparison only, plan §46) gives consistency evidence, not authenticity. The R26 investigation (plan §45.3) found no option that is both authenticated and compatible without changing the tests. Ryan must choose: accept the risk (A, or B from Google's origin with a cross-operator hash comparison), or approve a substitution with a test change (C). This is needed before C5.
3. **Self-reported results:** test output comes from the code under test. This is inherent; the controls above limit it.
4. **Hosted-runner behaviour is unverified:** sudo, `unshare`, `setpriv`, iptables owner match, the Java path, whether `always()` steps run after a job timeout. The design fails closed if any differs.
5. **Raw diagnostics are not kept** (public repository); deeper diagnosis needs option B.
6. **The online acquisition phase** trusts the runner image's npm and pip clients.
7. **Owner evidence steps 0–5** (2026-12-08) are reconciled in plan §47 and accepted. **I3 is CLOSED**, the M1 review is COMPLETE (residual risk retained) and N1 is confirmed (P5/A7 blocked). Evidence-acceptance rules E1/E2/E3 are **implemented** in R28 (§48).
8. **Earlier items still open:**
   - I3 (L5 evidence);
   - I6 (legacy secret dependency review);
   - N1/P5 (verifier environments not created);
   - full independent source reviews of R22–R25.

## 7. Owner steps (each separately approved; gates unchanged)
0–5: owner read-only evidence (revision 22 steps; unchanged). Then:
1. **C1:** PR applying `c1/C1-review.diff`, with code-owner review. Pages rebuilds unchanged content; check as in I4 A3. Nothing runs.
2. **C2:** Ryan sets `DARTS_EMULATOR_CI=enabled`.
3. **C3:** Ryan dispatches prepare. This is the first **hosted** evidence.
4. **C4:**
   - review of the two lockfiles, `requirements.txt` and the binary candidates;
   - Ryan independently hashes the binaries;
   - Ryan records the Chromium risk acceptance if he accepts it;
   - Ryan uploads the rules-test lockfile to `infra/i4-review`.
5. **C5:** a PR with the R0 lockfile, `requirements.txt`, `i4_test_sha` and `binaries` (with provenance).
6. **C6:** Ryan dispatches tests, producing R0 + P3 hosted evidence.
7. **C7:** Ryan deletes the variable.

**Gates kept:**
- R0 before R1;
- P3 before I4, so C1 merges before I4;
- P5/A7 before `env-verify`;
- I3 open until L5 evidence;
- I6 blocked until the legacy secret review.
