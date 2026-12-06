# Non-production infrastructure automation: authoritative implementation plan (issue #10)

Proposal only. Nothing in this directory is active, and nothing here has been executed against GitHub settings, Google Cloud, Firebase, Hosting or any environment branch. This file **replaces** `MILESTONE-8.md`, `REVISION-3.md` and `REPORT.md`. They were removed in the revision-4 commit and remain in git history.

## 1. Owner decisions (recorded; Ryan approved all seven after ChatGPT's review of `8308e87`)
These decisions approve the design. They do **not** authorize any infrastructure change; each phase in section 10 needs its own explicit approval.

| # | Decision | Conditions built into this plan |
|---|---|---|
| D1 | The SEC/STG rules deployment identities keep the underlying read/write access to their one database (no rules-only permission exists) | least privilege (4-permission custom role); trusted workflows on `main` only; 5-minute tokens; Ryan's approval on every deployment (gate proven before the identities exist, §7); test-data isolation verified (C4) |
| D2 | Routine automatic STG Hosting deployments, without individual approval, once the compatibility safeguards are proven | enabled only after phase I8 proves attestation, compatibility STOP and re-attestation |
| D3 | Rules version markers for **SEC/STG only** | `rules-patch/build_rules-marker.diff` goes to the Security V1 / staging branches only; production adoption needs separate authorization |
| D4 | Remove the obsolete staging deployment workflows and outdated credential instructions | `deploy-staging.yml` + `STAGING.md` credential steps on `staging/scoreboard-alignment` and `staging/professional-v2`; done in phase I9, commit by commit |
| D5 | Automate detection of cancelled deployments and verification of served versions; never auto-redeploy an obsolete commit or bypass rules approval | `deploy-monitor.yml` + `ci/deploy_monitor.py` (§8), read-only |
| D6 | Once automation is proven, manual rules changes are emergency recovery only, followed by explicit reconciliation | procedure in §13; reconciliation through `ci/rules-resolutions.json` (owner PR) and the integrity check |
| D7 | Trusted rules test suite and reviewed dependency lockfile on protected `main` | `.github/rules-tests/` (see `rules-tests/README.md`); lockfile generated with network access and reviewed by Ryan |

## 2. Environments, identities and data access
- **Environments:**
  - LIVE: GitHub Pages from `main`, Firebase `darts-scorer-c9db4`. **Untouched; no permission anywhere in this plan.**
  - STG: `darts-scorer-staging`.
  - SEC: `darts-scorer-security`. The existing SEC Hosting automation (`github-actions-security` / `github-security-deployer`) is preserved, and `verify` asserts it is unchanged.

| Identity | Created in | Can access database data? | Gate |
|---|---|---|---|
| marker attestation, deploy monitor | none (no credential) | **no** (data-free marker paths and public Hosting files only) | trusted code |
| `github-stg-hosting` | base phase | **no** (`roles/firebasehosting.admin` has no `firebasedatabase.*`, C3) | trusted workflow, routine (D2) |
| `github-stg-verify`, `github-sec-verify` | base phase | **no** (no `instances.get`; expected 401/403, proven in I4) | trusted `env-verify.yml` on `main` |
| `github-sec-rules`, `github-stg-rules` | **rules phase, only after the approval gates PASS** | **yes, read/write of that one database** (D1) | Ryan's approval per run; 5-min token; trusted code that only GETs/PUTs `/.settings/rules.json` |

- **WIF condition** (both providers): repository id **and** environment **and** event **and** ref **and** `job_workflow_ref` = trusted file `@refs/heads/main` **and** `runner_environment == 'github-hosted'`.
  - Rules environments accept `push`, or `workflow_dispatch` on the same branch. Dispatch only ever runs the read-only integrity check; `rules_deploy.py` refuses writes on any event but push.
  - Each service account is bound to `principalSet://…/attribute.environment/<env>` of exactly its environments.

## 3. Trust assumptions for routine credential-free Hosting attestation
**What the marker can and cannot prove.**
- A rules file carries `"_rulesver": {"<id>": {".read": true}}`, where `id` = the first 32 hex characters of the sha256 of the canonical rules without the marker.
- An unauthenticated probe answering `null` proves **only that this access rule is present** in the live rules. It does **not** prove the rest of the live document is unchanged: rules modified while keeping an old marker still answer. A test shows this explicitly.

**Complete integrity** is established only by a credentialed read of `/.settings/rules.json`, which happens:
- (a) in every approved rules deployment (before the write, and the read-back after it);
- (b) in the approval-gated **integrity check** (`workflow_dispatch` of `rules.yml` → `rules_deploy.py verify`), which compares the complete canonical rules with the authoritative or owner-accepted state and never writes.

**Routine STG Hosting deploys therefore rely on these assumptions** (each stated in code comments and reported in every run summary):

| # | Assumption | Enforced by |
|---|---|---|
| A1 | Only two principals can publish STG rules: the approval-gated CI rules identity, and the owner in Cloud Shell | IAM (verified by `darts_infra.py verify`); no other identity has `instances.update` |
| A2 | Every CI-published rules file is complete and carries a self-consistent marker, and its full content was read back by the credentialed job | `rules_target.py` (marker required for STG), `rules_deploy.py release` read-back |
| A3 | The owner changes rules manually only in emergencies (D6) and reconciles immediately afterwards. Until then, Hosting attestation may accept a live state that differs from the marked file | procedure §13; integrity check; monitor |
| A4 | Realtime Database evaluates the marker rule as documented: a deeper `.read: true` under root `.read: false`, and 401 otherwise | proven in SEC (I7) before any STG reliance |
| A5 | GitHub deployment records, run metadata, artifact attestations and Sigstore are authentic | provenance checks + `gh attestation verify --signer-workflow` |

**Hardening inside the presence check:** it refuses (AMBIGUOUS) when:
- the root, `/_rulesver`, `/games`, `/cams` or `/users` is readable without auth (broad access);
- a random control id is readable (wildcard marker);
- more than one candidate is readable.

It returns ERROR for any answer other than a clean `200 null` or 401/403, for example data stored under the marker path. Duplicate JSON keys are refused in every rules document.

**Narrowest safe alternative if these assumptions are judged insufficient:** keep D2 off, so every STG Hosting deploy waits for Ryan to run the approval-gated integrity check first. This uses the existing rules identity and needs no new persistent reader.

## 4. Serialization
- **The lock is a job-level concurrency group defined in the trusted workflows on `main`.**
  - `darts-trusted-stg-db` is held by the STG Hosting deploy job and by the STG rules deploy and integrity jobs.
  - `darts-trusted-sec-db` is held by the SEC rules jobs.
  - GitHub enforces groups server-side. A caller branch cannot remove them, because they live in the called file.
- **Each transaction is inside one locked job:**
  - Hosting: attest → compatibility → deploy → verify served → re-attest.
  - Rules: evidence → credential → read → write → reconcile → outcome.
- **Deadlock prevention:**
  - Callers and the called workflows have no workflow-level group.
  - Non-credentialed jobs have no group.
  - Callers must not use the `darts-trusted-` names (static test). A caller that did would only deadlock its own run.
- **Pending-run replacement:** GitHub keeps one running and one pending job per group, and a newer pending job cancels the older one. The cancelled deploy is reported by the monitor (§8) and **not** redeployed automatically. Re-running an attempt goes through the lock again.
- **Re-runs:** history identifies each deployment's run **and attempt** through the jobs API. An earlier attempt of the same run counts as another deployment, and its unresolved write blocks.
- **`run_lock.py`:** kept as a secondary, advisory signal only (GitHub's run listing is eventually consistent).
- **Emergency manual changes cannot take the lock.** §13 replaces this with a procedure: disable the caller workflows, confirm nothing is running, change, reconcile, re-enable.
- **Residual race:**
  - A manual change made without that procedure while a locked job runs is detected after the fact (re-attestation, read-back, integrity check), not prevented.
  - Strict exclusion is claimed only among the trusted jobs, and depends on GitHub's concurrency groups behaving as documented.
  - Whether a job waiting for environment approval already holds its group is verified in I7; both behaviours are safe because every write happens inside the locked job.

## 5. Recovery evidence (remote, signed, verified before the credential)
**Order inside the rules deploy job:**
1. Trusted tests' exact bytes are re-checked.
2. `rules_deploy.py prepare` writes `evidence.json` with **no credential**.
3. `actions/attest` (pinned) signs it with this workflow's OIDC identity and stores it in GitHub.
4. `evidence.py publish`:
   - downloads it again by digest;
   - rebuilds the file from the signed predicate;
   - runs `gh attestation verify --signer-workflow …/trusted-rules-deploy.yml --deny-self-hosted-runners`;
   - creates the commit status `darts-rules-evidence/<env>/<run>/<attempt>` and reads it back.
5. Only then: WIF authentication and the write.

Any failure in steps 2–4 means no credential is requested.

**Contents:**
- `pre-write` record:
  - run id, attempt, environment, trusted workflow SHA (`job_workflow_sha`), commit;
  - target file and canonical hash;
  - **permitted before-states**, each with provenance (git commit + path, named baseline, or owner resolution).
- Why the before-state is a set: live rules can only be read with the credential, which must not exist yet. It is normally exactly one state, the last authoritative deployment. `release` refuses any live state outside the set.
- `outcome` record: state, after hash, write HTTP status, and a link to the pre-write digest.
- Neither record contains rules text, data, tokens or credentials (schema validated, and tested).

**Integrity:** caller workflows can create statuses and attestations, but only the trusted workflow's signature verifies. A pointer to anything else fails closed: the next run STOPs, and the record cannot be hidden.

## 6. Writes, ambiguity and recovery states
| Read-back after the write (bounded: `RECONCILE_READS` × `RECONCILE_DELAY`, default 6 × 10 s) | State | Exit |
|---|---|---|
| equals the target (even after 5xx, timeout or late application) | `ok` | 0 |
| equals the before-state after a **definitive** rejection (HTTP 400/401/403/404/412) | `rejected` | 1 |
| equals the before-state after a timeout, 5xx, no answer or 200 | **`unresolved`**: a delayed write may still apply | 4 |
| anything else, or unreadable | `unknown` | 3 |

- **No automatic restore, and no overwrite of a state that cannot be attributed.**
- **Unresolved, unknown or missing outcome** (for example, runner lost after the write): every later deployment is blocked except one with the **same target**, which completes it. This covers Hosting attestation too, and the monitor reports it.
- **Explicit owner recovery authorization:** a PR to `main` that edits `ci/rules-resolutions.json`, with CODEOWNERS = Ryan:
  - `runs["<run>/<attempt>"] = {"decision": "abandoned"|"completed"}`;
  - `accept_live` = an owner-accepted live state after an emergency change.

  Automation never edits this file.
- **History provenance:** a deployment record counts only if:
  - it was created by GitHub Actions;
  - its status links to a run and job of this repository at the same commit that used the trusted workflow on `main`;
  - for a success, the run did not conclude otherwise.

  Any GitHub API failure means STOP, never "no evidence".

## 7. Approval enforcement (verified before the rules identities exist)
**Gate settings (Ryan configures them in I3):**
- `sec-rules` (branch `security-hardening-v1`) and `stg-rules` (branch `staging/security-hardening-v1`);
- **required reviewer: drknss89 only**;
- **"Allow administrators to bypass" off**;
- deployment branches: selected, exactly that one branch.

**How the gate is enforced:**
- `github_inspect.py` checks each gate exactly: one required-reviewers rule whose only reviewer is User 93632931, `can_admins_bypass == false`, and a custom branch policy equal to the single branch.
- `darts_infra.py apply --phase rules` **refuses** unless given a `github_inspect.py` report less than 24 hours old in which both gates PASS (tested: missing, failing, unverified or stale reports all make no writes).
- The rules SAs are therefore created only after the gate exists and is verified.

**Live proof before any credential is usable (I5):** a rules push waits for approval and only Ryan can approve it. Ryan rejects it, and no credential exists at that point (the SA does not exist yet).

**After the rules phase (I7):**
- a non-trusted workflow using `sec-rules` on a test branch is approved by Ryan **on purpose**, and its WIF exchange must fail;
- the claim-matrix tests cover the rest locally: environment-name variants, wrong workflow, ref, event or runner, forks, cross-identity combinations.

**If GitHub's required reviewers or admin-bypass control turn out to be unavailable or unenforced:** STOP and do not run the rules phase. The owner-controlled alternative: no CI rules identity at all; CI only tests and signs the evidence, and Ryan publishes the marked rules from Cloud Shell with `staging-rules.sh`, followed by an integrity check.

## 8. Deployment monitoring (D5)
- `deploy-monitor.yml` runs on `main` every 6 hours and on demand. Permissions are read-only, there is no id-token, and LIVE is out of scope.
- **Hosting targets** (STG permanent, STG preview, SEC): the six served text files are compared byte for byte with the branch head. The preview URL comes from the recorded deployment.
- **Rules targets** (SEC, STG): the marker of the head's target file is probed without credentials (presence only, §3), plus the unresolved-write state.
- **States:**
  - expected: OK, DEPLOYING, PENDING_APPROVAL (rules), JUST_PUSHED, NOT_MONITORABLE (unmarked rules);
  - discrepancies: CANCELLED, FAILED, MISSED, STUCK, MISMATCH, UNRESOLVED_WRITE, ERROR. Any discrepancy fails the run, so GitHub e-mails Ryan.
- It never deploys, re-runs or dispatches. A test asserts the monitor makes no non-GET request.

## 9. Setup tool (`setup/darts_infra.py`)
- **Phases:**
  - `--phase base`: APIs, verifier role, pools/providers, Hosting and verifier SAs.
  - `--phase rules`: the rules role and the two rules SAs with their bindings. It continues the same run manifest (`--resume <run>`) and needs `--gate-report`. It refuses unless the base phase is complete in **both** projects, before any write.
- **Mock plan:** 26 changes (base) + 8 changes (rules); see `setup/PLAN-INVENTORY-mock.txt`.
- **Fail-closed inspection:** OK / NOT_FOUND / DENIED / ERROR. plan/apply refuse with any required UNVERIFIED row.
- **Verify:** `verify --phase … --run <id>` stores `snapshot_after` and an inventory diff in the manifest.
- **Rollback:** removes only resources tagged with the run and bindings added by it.
- **Production:** id and number are refused for every write.

## 10. Implementation sequence and approval boundaries
Each line is a **separate explicit approval**. Stop and report after each step.

| Phase | What | Who | Effect / boundary |
|---|---|---|---|
| I0 | Approve this plan | ChatGPT review, Ryan | nothing executes |
| I1 | Read-only inventory C1–C5 (§12) | Ryan, Cloud Shell | read-only |
| I2 | `apply --phase base`, then `verify --phase base --run <id>` | Ryan, Cloud Shell | STG/SEC only; **no identity with database access exists afterwards** |
| I3 | Create the `sec-rules`/`stg-rules` gates (§7); run C2; both gates PASS | Ryan, GitHub UI | settings only |
| I4 | PR to `main`: trusted workflows, `.github/ci/*`, `.github/rules-tests/` + lockfile (D7), `rules-resolutions.json`, `deploy-monitor.yml`, `env-verify.yml`, CODEOWNERS unchanged | Claude opens, Ryan approves | one Pages rebuild of unchanged content (`.github` is not published). Then a dispatched `env-verify` gives PASS and the verifier gets 401/403 on database rules and data |
| I5 | Push `rules.yml` + marked `deploy-target.json` (+ D3 marker patch) to `security-hardening-v1` | Claude push, after approval | also redeploys SEC Hosting with the same content. The rules job waits: confirm only Ryan can approve; **Ryan rejects**; no credential can exist (no rules SA yet) |
| I6 | `apply --phase rules --resume <run> --gate-report <fresh report>`, then `verify --phase rules` | Ryan, Cloud Shell | the rules identities now exist, behind the proven gate |
| I7 | SEC proof | Claude re-runs or pushes; **Ryan approves** | first SEC rules write, then the checks below |
| I8 | STG: marked rules on `staging/security-hardening-v1` (D3) → approved STG rules deploy (transitional); then `staging/live` from `bc8be69` with `stg-hosting.yml` | Claude push, after approval; Ryan approves rules | first routine Hosting runs; D2 becomes active only after this proof |
| I9 | D4 removals: `deploy-staging.yml` and the credential instructions on `staging/scoreboard-alignment` and `staging/professional-v2` | Claude, one commit each, after approval | inert files removed; no deployment |
| I10 | Activate the non-production ruleset | Ryan | separate authorization |

**I7 checks:**
- evidence signed, retrieved and pointed to **before** the token;
- read-back = target;
- outcome signed;
- marker probe 200 for the id and 401 for a random id (A4);
- dispatched integrity check (approved) PASS;
- negative: a non-trusted workflow with `sec-rules`, approved on purpose → WIF refused;
- record whether the waiting job held the lock.

**I8 checks:** Hosting attestation, compatibility, re-attestation and served-file verification. Negatives: a Hosting push to `staging/live` while final rules are live → compatibility STOP before any credential; the monitor shows OK.

**Never in this plan:** production cloud permissions, LIVE changes, production rules markers (D3), automatic redeploys, administrator bypass.

## 11. Administrative actions required from Ryan
1. Run C1–C5 in Cloud Shell and paste the outputs (they show counts, hashes and statuses only).
2. Approve and run the base phase (I2) and the rules phase (I6) in Cloud Shell. You type `APPLY` yourself.
3. Create the two environment gates (I3) exactly as in §7.
4. Approve the `main` PR (I4) after reviewing the lockfile (D7).
5. Approve or reject rules runs (I5 reject, I7/I8 approve) and the integrity check.
6. For emergencies or unresolved writes: PRs to `ci/rules-resolutions.json`; the §13 procedure.
7. Activate the non-production ruleset (I10).

## 12. Read-only Cloud Shell commands (replace `<SHA>` with the revision commit in the report)
```
# C1  Google inventory and plan (both phases; nothing is written)
git clone https://github.com/drknss89/darts-scorer.git ~/darts-prop && cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
python3 proposals/infra/setup/darts_infra.py inspect
python3 proposals/infra/setup/darts_infra.py plan --phase base
# (plan --phase rules only becomes meaningful after the base phase exists; before that it stops by design)

# C2  GitHub inspection incl. approval gates (after `gh auth login` as drknss89); saves a report under ~/darts-github-snapshots (pass that file to --gate-report)
python3 proposals/infra/github_inspect.py

# C3  Hosting role has no database permission (expect 0)
gcloud iam roles describe roles/firebasehosting.admin --format='value(includedPermissions)' | tr ';' '\n' | grep -c '^firebasedatabase\.'

# C4  Staging test-data isolation, counts only (no keys below top level, no values)
firebase database:get / --shallow --project darts-scorer-staging --instance darts-scorer-staging-default-rtdb | python3 -c 'import json,sys; print(sorted(json.load(sys.stdin) or {}))'
for k in games cams users; do printf '%s ' $k; firebase database:get /$k --shallow --project darts-scorer-staging --instance darts-scorer-staging-default-rtdb | python3 -c 'import json,sys; print(len(json.load(sys.stdin) or {}))'; done
#     then check in the console only that every staging Auth account is yours or a test account; report counts + yes/no

# C5  Nothing trusted running (no token needed)
python3 proposals/infra/ci/run_lock.py --scope stg ; python3 proposals/infra/ci/run_lock.py --scope sec
```

## 13. Rollback and emergency containment
**Containment, fastest first:**
1. **Stop new credentials.** Tokens already issued expire within 5 minutes.
   ```
   gcloud iam workload-identity-pools providers disable github --workload-identity-pool=github-stg --location=global --project=darts-scorer-staging
   ```
   Same for `github-sec-ops` in `darts-scorer-security`. The SEC Hosting provider `github-actions-security` is unaffected.
2. **Stop runs:** reject pending `sec-rules`/`stg-rules` approvals. `gh workflow disable` both caller workflows (by name or file), or revert the `main` PR.
3. **Hosting:** use the rollback command printed in each run summary (`firebase hosting:clone …` or `hosting_deploy.py rollback --expect-current`).
4. **Rules:** from the signed evidence (`gh attestation download`/`verify`; the pointer is the commit status), republish the permitted before-state content (git commit + path) in Cloud Shell. Then reconcile.

**Emergency manual rules change (D6):**
1. `gh workflow disable` both caller workflows.
2. `gh run list --status in_progress` and `--status waiting` must show no trusted run.
3. Make the change and keep the file.
4. Reconcile: **either** republish the last authoritative file, **or** open a PR adding `accept_live` (hash, class, marker) or a run decision to `ci/rules-resolutions.json`.
5. Dispatch the integrity check (approve it), which must PASS.
6. Re-enable the workflows. The monitor confirms.

**Setup rollback:** `rollback-plan --run <id>`, then `rollback --run <id>`. It removes the rules phase and base phase resources of that run only; anything not proven ours makes it STOP. The SEC Hosting automation and production are never touched.

**GitHub:** revert the PR (Ryan approves); remove the gates; leave the non-production ruleset disabled. No branch is deleted.

## 14. Tests (`tests/run_all.sh`; local, mocked and adversarial; nothing real)
| Suite | Tests |
|---|---|
| setup tool incl. phases and gate | 36 |
| CI tools | 18 |
| rules release, evidence, unresolved writes, attestation, integrity, overlap check | 47 |
| deployment monitor | 8 |
| trust boundary (WIF matrix, build, target, evidence schema, patch) | 16 |
| workflow static | 9 |
| GitHub inspection incl. gates | 11 |
| **Total** | **145** |

## 15. Remaining limitations
- **Marker presence ≠ integrity.** Between integrity checks, Hosting relies on A1–A5 (§3).
- **Serialization:** strict only among trusted jobs and only as far as GitHub's concurrency groups behave as documented. Manual changes are procedure-bound. Pending-run replacement causes cancellations, which are reported, not prevented.
- **Evidence:** depends on the GitHub attestation API, Sigstore and `gh`. An outage means no rules deployments (fail closed). The before-state is a set when no authoritative record exists (first deployment). A runner lost after the write leaves the write unresolved until Ryan decides.
- **Not verified locally:**
  - real WIF claim acceptance and `job_workflow_sha`;
  - environment approval and lock timing;
  - `actions/attest` and `gh attestation verify` flag behaviour on the runner's `gh` version;
  - Realtime Database marker semantics (A4) and IAM sufficiency;
  - npm install with the trusted lockfile, which is not yet generated (no network here);
  - whether the existing SEC Hosting automation serves the branch files byte for byte (the monitor assumes it; adjust in I7 if not).

## 16. File index
| Path | Proposed location |
|---|---|
| `ci/*.py`, `ci/rules_test.sh`, `ci/*.json` | `.github/ci/` on `main` |
| `rules-tests/` | `.github/rules-tests/` on `main` (D7) |
| `workflows/main/*.yml` | `.github/workflows/` on `main` |
| `workflows/caller/*.yml` | the named branches |
| `rules-patch/build_rules-marker.diff` | SEC/STG branches only (D3) |
| `setup/darts_infra.py`, `github_inspect.py` | run by Ryan in Cloud Shell |
| `rulesets/` | production ruleset record (done) and the non-production ruleset proposal (I10) |
| `tests/` | local test suite |
