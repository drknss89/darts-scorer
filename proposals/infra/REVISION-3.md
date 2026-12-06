# Milestone 8, revision 3: response to the review of `98c7d7f` (proposal only; nothing executed)

This document **supersedes** the conflicting parts of `MILESTONE-8.md`: sections 2.1, 2.3, 2.4, the STG rows of 3, all of 4, step 5 of 6, 7 and the rules part of 8. Everything is local/mocked; no cloud, GitHub setting, ruleset, active workflow or environment branch was touched.

## Finding 1: database permissions and data privacy
**The read-only reader identity is removed.** There is no `github-stg-rules-reader`, no `dartsRtdbRulesReader` role, no `stg-rules-attest` environment and no `ATTEST` clause in the WIF condition. The plan against the mock shrinks from 38 to 34 changes. **No staging data-read capability is described as accepted:** the remaining data access is listed below as a decision for Ryan (D1).

**Narrower attestation, investigated:**

| Option | Result |
|---|---|
| Rules-only IAM permission for Realtime Database | Does not exist. Any identity that can read `/.settings/rules.json` is expected to be able to read data too |
| Firebase Rules API / release metadata | Covers Firestore and Storage, not Realtime Database rules |
| Audit logs of rules updates | Need a log-viewer role; they show *that* rules changed, not *which* rules are live |
| **Version marker (chosen)** | **No identity, no IAM, no data** |

**How the version marker works (`ci/rules_marker.py`):**
- Every rules file carries `"_rulesver": {"<id>": {".read": true}}`. The id is the first 32 hex characters of the sha256 of the canonical rules without the marker.
- An **unauthenticated** `GET /_rulesver/<id>.json` returns `200 null` only while exactly those rules are live. Any other id returns 401.
- A random **control id** must be refused, otherwise the result is AMBIGUOUS. Errors are ERROR, more than one hit is AMBIGUOUS, and no hit is UNKNOWN. All of these fail closed.
- The marker path holds no data. Root `.write` is false, so nothing can be written there. The rules text is in the public repository anyway.
- The id equals a prefix of the canonical hash already used in `rules-known-states.json`. For example, final @ e034d14 → `f10c7e3a…` and transitional → `90707bf9…`; both were checked against the real builder.
- **Required change to Security V1 (proposal only):** `rules-patch/build_rules-marker.diff` (12 lines). A test proves its `add_marker` is identical to the trusted helper. Until marker-bearing rules are live, STG Hosting attests **UNKNOWN and refuses**. This fails closed.

**Residual data access per identity:**

| Identity | Can read or write database data? | Gate | How it is proven (read-only first) |
|---|---|---|---|
| Rules attestation | **No.** No credential at all; probes a data-free path | trusted code | mock tests; SEC probe (P4) |
| `github-stg-hosting`, `github-security-deployer` | **No.** `roles/firebasehosting.admin` has no `firebasedatabase.*` permission | trusted workflow | `gcloud iam roles describe roles/firebasehosting.admin` (C3) |
| `github-sec-verify`, `github-stg-verify` | **No** (no `instances.get`) | trusted workflow on `main` | env-verify run expects 401/403 on rules **and** data (P3) |
| `github-sec-rules`, `github-stg-rules` | **Yes: read/write of rules and data of that one database.** No rules-only permission exists | Ryan's approval per run, 5-minute token, trusted code that only GETs/PUTs `/.settings/rules.json` | SEC first (P4) |
| Owner in Cloud Shell | yes (owner) | Ryan | n/a |

**Staging test-data isolation without exposing user data:** this is an owner-run, read-only, counts-only procedure (C4). Ryan runs a shallow read in Cloud Shell that prints only top-level key names and child counts, plus the number of staging Auth users. He confirms privately in the console that every account is a test account. The report contains only "N accounts, all test accounts: yes/no" and the counts. Automation never reads data, and **no IAM is widened automatically**: a denied read stops and is reported.

## Finding 2: concurrency
- **Workflow-level concurrency, held by the callers only.**
  - Group `stg-shared-database` is used by `stg-hosting.yml` and by `rules.yml` on the staging branch. Group `sec-database` is used by `rules.yml` on Security V1.
  - The trusted workflows have **no** concurrency key (tested). The same group on a called job would wait on the caller's own run and deadlock.
- **One credentialed job spans attest → deploy → re-attest.** This is possible because attestation needs no credential. There is no gap between jobs.
- **Trusted exclusion check (`ci/run_lock.py`).** A caller branch can drop its concurrency key, so trusted code does not rely on it.
  - The check lists **in-progress** runs that reference the trusted Hosting or rules workflows. Two overlapping runs see each other and **both stop**.
  - It runs before the credential, and again just before the deploy (Hosting).
  - Queued, pending and waiting runs are not counted: they are what the group holds back behind this run, and they run the same check when they start.
  - Any API failure means STOP.
- **GitHub replacing pending runs.** A group has at most one running and one pending run; a newer run **cancels** the pending one.
  - On the same branch this is harmless: the newer commit contains the older one.
  - Across branches, a pending `staging/live` deploy can be cancelled by a `staging/security-hardening-v1` push. **Procedure:** a cancelled STG run is re-run (`gh run rerun <id>`, or an empty commit). Decision D5 covers whether to watch for this.
  - A rules run waiting for Ryan's approval holds the group, so STG Hosting waits behind it. **Rejecting** the approval releases the group.
- **Manual Cloud Shell changes.**
  - Before and after any manual rules change, Ryan runs `python3 proposals/infra/ci/run_lock.py --scope stg`. It needs no token.
  - A manual change *during* a Hosting deploy is caught by the re-attestation: FAIL plus an alert.
  - A manual change during a rules deploy is caught by the read-back: exit 3, no restore.
  - A manual change *between* runs makes the next CI rules deploy STOP (live ≠ last successful deployment). The next Hosting deploy attests only if the manual file carries a valid marker and equals the last successful CI deployment.
  - **To resume CI after a manual change:** republish the last CI-deployed file (it is in git at the recorded commit).
- **Compatibility change during a Hosting deploy.** The job FAILs loudly and does **not** roll back automatically. The new rules, which this run did not make, may suit the new build better than the old one. The summary gives the attested class before the deploy, the replaced and new Hosting versions, and both rollback commands. Ryan attests the current rules, checks the compatibility table, and then keeps or rolls back.

## Finding 3: trusted workflow and approval enforcement
**The WIF condition now covers the full boundary.** It requires: repository id **and** environment **and** event **and** ref **and** `job_workflow_ref` (trusted file `@refs/heads/main`) **and** `runner_environment == 'github-hosted'`. Each service account is bound to `principalSet://…/attribute.environment/<env>` of exactly its environment(s).

**Claim-matrix tests** (`tests/test_trust.py`, using a test-only evaluator `tests/cel.py` for the subset of the condition language we use):
- **8 positive cases.**
- **More than 200 negative mutations:**
  - environment-name variants: case, trailing space, `stg-rules-attest`, `github-pages`, missing;
  - wrong refs: main, feature, tag, PR merge;
  - wrong `job_workflow_ref`: caller files, the trusted file at another branch or a SHA, a fork;
  - wrong events: `pull_request`, `pull_request_target`, `workflow_dispatch` on push environments, `workflow_run`;
  - self-hosted runner;
  - wrong repository id.
- **Cross-identity cases:** a valid environment combined with another workflow's ref or branch. Every service account is reachable only from its own positive cases.

**Approval cannot be bypassed:**
- Only Ryan can approve: the `sec-rules`/`stg-rules` gate must have **exactly** reviewer drknss89 (id 93632931), no admin bypass, and a custom branch policy with exactly its one branch. `github_inspect.py` now verifies this (`approval gate …` PASS/FAIL; mutation tests for each bypass).
- Claude is not a reviewer.
- Any other workflow that names the environment still waits for Ryan, and even if approved its token is refused because `job_workflow_ref` is not the trusted file on `main`.
- The trusted file itself can only change through Ryan's approved PR (production ruleset + CODEOWNERS).

**Pinning to `job_workflow_sha`:**
- A `pin` job reads `job_workflow_sha` from its own OIDC token. It has no checkout and no environment, so its token is not exchangeable.
- Every trusted checkout uses `ref: needs.pin.outputs.sha`, and `check_oidc.py` requires `job_workflow_sha == git rev-parse HEAD` of the trusted checkout. A moving `main` can no longer change the tools mid-run.

**Positive and negative cases for the real system** are listed in P2 to P5 below, including the existing `test/sec-wif-negative` branch pattern.

## Finding 4: build and test provenance
- **No caller inputs.** Both trusted workflows are `workflow_call: {}`, and the callers only `uses:` them with no `with` and no `secrets` (tested).
- **STG Hosting:**
  - The trusted `build` job has `contents: read` only, no `id-token`. It checks out the caller commit as data and runs `build_site.py` from the pinned trusted tools.
  - `build_site.py` accepts exactly the 11 allowlisted names, each a regular file directly in the checkout root. It rejects symlinks, directories, FIFOs, paths resolving outside, missing files and files over 8 MiB, and ignores everything else.
  - It writes the manifest and its hash **itself**.
  - The deploy job downloads by the trusted job's artifact id (digest checked) and re-verifies against the trusted job's hash. It rejects extra files, directories, symlinks and a changed manifest.
  - The Hosting config comes from `.github/ci/firebase.stg.json` on `main`, not from the caller.
- **Rules:**
  - The trusted `test` job (no `id-token`) runs `rules_test.sh`. `rules_target.py` validates `deploy-target.json`: exactly `{env, file}`; env equal to the one derived from the ref; allowlisted file; no symlink, including symlinked directories; no path escape; size cap; exact `{"rules": {...}}`; no production ids; STG files must carry a valid marker.
  - Then the **trusted suite and lockfile from `.github/rules-tests` on `main`** run in the emulator (`npm ci --ignore-scripts`). The caller's tests, scripts and package files are never used.
  - The deploy job re-validates the caller file and requires the same target **and** bytes as the trusted test job before the credential.
- **Credentialed jobs run only `trusted/.github/ci/*`.** This is a static test over every line of every step: no `npm`, `npx`, `node` or caller path. Only checkout, download-artifact and auth actions are allowed.
- **Remaining supply chain:** the test job runs npm packages from the trusted lockfile without credentials. A malicious package could only report a pass for a file that is then still re-hashed and deployed exactly as committed. Ryan reviews lockfile changes on `main`.

## Finding 5: database recovery (`ci/rules_deploy.py`)
- **No automatic restore.** A third state or an unreadable state after the write gives exit 3, "NOT RECOVERED / UNKNOWN STATE", and the possibly concurrent change is left in place. Read-back equal to the target is success, even after a 5xx or timeout. Read-back equal to the before state means "verified unchanged".
- **Durable pre-write evidence.** Before the PUT, the job summary gets: run and attempt, the before hash and its provenance (git commit + path, or the named baseline: content that exists in the repository), and the target hash. The file is `fsync`ed. It contains no rules text, no data and no token (tested: the evidence exists when the PUT arrives).
- **Deployment history:**
  - All pages are read, newest first, and each status is classified:

    | Status | Meaning |
    |---|---|
    | `success` | authoritative |
    | `failure` / `error` | unsuccessful, may have written; collected |
    | `in_progress` / `queued` / `pending` / `waiting` / no status (another run) | STOP |
    | own run | skipped |
    | `inactive` before any success | inconsistent, STOP |
    | unknown status | STOP |

  - **Provenance** of every counted record:
    - created by `github-actions[bot]`: write access can forge records through the API, and a test covers this;
    - the status links to a run of this repository whose `referenced_workflows` include `trusted-rules-deploy.yml@refs/heads/main`;
    - the run's `head_sha` equals the deployment sha;
    - a success needs a run that did not conclude otherwise.
- **No swallowed GitHub errors.** Any API failure is STOP, including while classifying an unsuccessful run. The one exception is a 404 for `deploy-target.json` at a failed run's commit: such a run had no valid target and cannot have written.
- **Interrupted or cancelled runs** (GitHub marks a cancelled deployment failure/error):
  - If live equals a newer unsuccessful run's target and this run's target is the same content, this run **completes it without writing**.
  - Otherwise it STOPs with the evidence for Ryan.
- **No stale baseline.** Once any successful, provenance-checked deployment exists, only its file is acceptable, for both the rules deploy and STG Hosting attestation (tested both ways).

## Finding 6: setup and rollback
- **Prior findings reconciled:**
  - Reader identity removed (setup, verifier, conditions, tests).
  - `runner_environment` added.
  - **SEC Hosting is preserved:** the existing pool/provider/SA/condition/role are never written, and `verify` asserts they equal the pre-run snapshot.
  - **Production:** every gcloud write refuses project id and number `darts-scorer-c9db4`/`1060133831533`. Production is only inspected (tests unchanged).
- **Before/after inventory.**
  - `verify --run <id>` now stores `snapshot_after` and a flat `inventory_diff` in the run manifest, and prints the diff.
  - Every failed inspection stays a required UNVERIFIED row: verify ends BLOCKED (exit 2), never PASS.
  - plan/apply still refuse to start with any required UNVERIFIED row.
- **The non-production ruleset** (`rulesets/nonprod-branches.json`) stays a file. Activating it is a separate approval (G5).
- **Staging branch transition.**
  - `staging/live` is created from `bc8be69`: today's permanent-site commit on `staging/scoreboard-alignment`, so the site content is unchanged.
  - Its first commit adds `stg-hosting.yml` and removes the never-run `deploy-staging.yml`.
  - `staging/scoreboard-alignment`, `staging/professional-v2` and `staging/security-hardening-v1` are **retained unchanged** (no deletion; branch deletion is impossible through this session anyway).
- **Obsolete workflow:** `deploy-staging.yml` exists on `staging/scoreboard-alignment` and `staging/professional-v2`. It references a secret that does not exist (M7), so it cannot authenticate. Decision D4: remove it on both branches (two small commits, approved per branch), or leave both frozen and inert. It never exists on `staging/live`.

## Finding 7: tests (`tests/run_all.sh`, local and mocked only)
**124 tests, all passing:**

| Suite | Tests | Notes |
|---|---|---|
| setup tool | 32 | |
| CI tools | 18 | |
| recovery and attestation | 42 | new |
| trust boundary | 14 | new |
| workflow static | 7 | rewritten |
| GitHub inspection | 11 | +2 |

**Regression tests by finding:**
- **Adversarial caller:**
  - build: symlink, symlink to another allowlisted file, directory, FIFO, missing, oversized, extra files ignored;
  - downloads: tampered, extra or sub-directory, symlinked, manifest changed;
  - rules target: extra key, wrong env, path escape, other file, not JSON, not a rules document, unmarked STG, production id, symlinked target, symlinked deploy-target, symlinked directory;
  - forged deployment records (creator, commit, conclusion), wrong-workflow and foreign-repository provenance;
  - no inputs, credentialed steps run only trusted tools.
- **Concurrent deployment:** overlapping trusted runs both stop; queued and waiting runs don't count; paging; API failure stops; other deployment running, queued, pending, waiting or with no status → STOP; own run skipped; the static test confirms no nested concurrency.
- **Cancellation and interruption:** a cancelled-after-write run is detected; same-target completion without write; other-target STOP; failed run with no target file; delayed or 5xx write with and without effect.
- **Recovery:** third state → exit 3, no restore write, concurrent change kept; unreadable after write → exit 3; evidence written before the PUT; no swallowed errors (contents, deployments, runs APIs).
- **Attestation:** pre-marker baselines → UNKNOWN; marked baseline attested with **no credential and no rules read**; last success overrides a stale baseline; marker-less last success → UNVERIFIED; broad read rule → AMBIGUOUS; probe errors, or 200 with data → ERROR; a pending rules deployment blocks Hosting; re-attest detects a manual change.
- **Trust:** WIF matrix (8 positive, >200 negative, cross-identity); evaluator refuses unknown syntax; the `build_rules` patch equals the trusted marker helper.

**Not verifiable locally:**
- real WIF acceptance;
- RTDB marker semantics (does a deeper `.read: true` grant under a root `.read: false`, with 401 otherwise?);
- IAM sufficiency;
- GitHub environment approval behaviour;
- `job_workflow_sha` in reusable-workflow tokens;
- `npm ci` with the trusted lockfile (no network here; `rules_test.sh` was syntax-checked only).

## Decisions for Ryan
| # | Decision |
|---|---|
| D1 | The rules deployers' read/write of SEC/STG data, behind your approval per run. Accept, or keep rules changes manual in Cloud Shell only. Not narrowable. |
| D2 | STG Hosting routine without approval (credential-free attestation), or keep your approval on `stg-hosting-*`. |
| D3 | Apply the `build_rules` marker patch to Security V1 (new rules hashes; the marker would also ship with any future production release of those rules, where it is harmless). Required for automatic STG Hosting. |
| D4 | Legacy `deploy-staging.yml` on `staging/scoreboard-alignment` and `staging/professional-v2`: remove (2 commits) or leave inert. |
| D5 | Cancelled pending STG runs: manual re-run policy as written, or add a weekly served-version check to env-verify. |
| D6 | After CI rules deploys exist, manual Cloud Shell rule changes are emergency-only, followed by republishing the last CI file. |
| D7 | Trusted rules suite + `package-lock.json` on `main` (generated with network access, reviewed by you). |

## Read-only Cloud Shell plan (Ryan; nothing here writes)
Replace `<SHA>` with the revision commit given in the report.
- **C1 Google inventory and plan:**
  ```
  git clone https://github.com/drknss89/darts-scorer.git ~/darts-prop && cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
  python3 proposals/infra/setup/darts_infra.py inspect
  python3 proposals/infra/setup/darts_infra.py plan
  ```
  Expect 0 FAIL and 0 required UNVERIFIED, and a plan of about 34 changes (fewer if APIs are already enabled).
- **C2 GitHub inspection:** after `gh auth login` as drknss89, run `python3 proposals/infra/github_inspect.py`. Before G1 the approval gates show FAIL "environment … missing", which is expected.
- **C3 Hosting role has no database permission:**
  ```
  gcloud iam roles describe roles/firebasehosting.admin --format='value(includedPermissions)' | tr ';' '\n' | grep -c '^firebasedatabase\.'
  ```
  Expect 0.
- **C4 Staging data isolation, counts only** (prints no keys below the top level, no values):
  ```
  firebase database:get / --shallow --project darts-scorer-staging --instance darts-scorer-staging-default-rtdb | python3 -c 'import json,sys; d=json.load(sys.stdin) or {}; print(sorted(d))'
  for k in games cams users; do printf '%s ' $k; firebase database:get /$k --shallow --project darts-scorer-staging --instance darts-scorer-staging-default-rtdb | python3 -c 'import json,sys; print(len(json.load(sys.stdin) or {}))'; done
  ```
  Then check, in the console only, that every staging Auth account is yours or a test account. Report only the counts and yes/no.
- **C5 Exclusion check (no token):** `python3 proposals/infra/ci/run_lock.py --scope stg`.

## Real infrastructure proof (each step separately approved; stop and report after each)
1. **P1:** `apply`, then `verify --run <id>`. Expect PASS, with the inventory diff listing only the planned additions and the SEC Hosting provider identical.
2. **P2:** set up G1 (`sec-rules`, `stg-rules`), then run C2. Expect both approval gates PASS.
3. **P3:** merge the G2 PR (trusted workflows, `.github/ci`, `.github/rules-tests` with lockfile), then dispatch `env-verify`. Expect PASS, and expect the verifier to get 401/403 on SEC/STG rules and data (negative data-access proof).
4. **P4: SEC write permission first.**
   - Push `rules.yml` and `deploy-target.json` (marked **final**) to `security-hardening-v1`, then **approve**. Expect: trusted test PASS, pre-write evidence, PUT, read-back = target, exit 0.
   - Then verify the marker from any machine: `curl -s -o /dev/null -w '%{http_code}' https://darts-scorer-security-default-rtdb.firebaseio.com/_rulesver/<id>.json` gives 200 for the id, and 401 for a random id.
   - Negatives:
     - a push from a non-trusted workflow using `sec-rules` (pattern of `test/sec-wif-negative`): auth refused;
     - rejecting the approval: no credential, nothing written.
5. **P5:** STG.
   - Apply D3 on `staging/security-hardening-v1`, push the marked rules Ryan chooses (`transitional` keeps the old live client working), and approve. Expect the same checks as P4.
   - Then create G4 `staging/live`. The first Hosting runs attest the class without credentials, check compatibility, deploy, re-attest and verify the served files.
   - Negative: push a `staging/live` build while final rules are live → compatibility STOP before any credential.
6. **P6:** G5 non-production ruleset (separate approval).

## Rollback and emergency containment
**Containment, fastest first:**
1. Stop new tokens: disable the provider. Tokens already issued expire within 5 minutes.
   ```
   gcloud iam workload-identity-pools providers disable github --workload-identity-pool=github-stg --location=global --project=darts-scorer-staging
   ```
   Same for `github-sec-ops` in `darts-scorer-security`.
2. Reject any pending `sec-rules`/`stg-rules` approval. Disable the workflows (`gh workflow disable "Trusted STG Hosting deploy"`, as Ryan) or revert the `main` PR.
3. **Hosting:** use the rollback command printed in the run summary (`firebase hosting:clone …` or `hosting_deploy.py rollback --expect-current`).
4. **Rules:** from the run's pre-write evidence, republish the "before" content (git commit + path, or the named baseline file such as `rules/previous/staging.observed.json`) in Cloud Shell. Read it back, then let the next CI deploy confirm it.

**Setup rollback:** `rollback-plan --run <id>`, then `rollback --run <id>`. Only resources tagged with that run and bindings added by it are removed; anything not proven ours makes it STOP. SEC Hosting and production are never touched.

**GitHub:** revert the PR (Ryan approves); remove the environments; leave the non-production ruleset disabled or delete it. No branch is deleted.
