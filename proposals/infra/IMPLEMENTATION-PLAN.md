# Non-production infrastructure automation: authoritative implementation plan (issue #10)

Proposal only. Nothing in this directory is active, and nothing here has been executed against GitHub settings, Google Cloud, Firebase, Hosting or any environment branch. Revision 5 (after the Phase I1 inspection) adds §17–§20 and the least-privilege Hosting role. This file **replaces** `MILESTONE-8.md`, `REVISION-3.md` and `REPORT.md`. They were removed in the revision-4 commit and remain in git history.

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
| `github-stg-hosting` | base phase | **no**. Revision 5: custom role `dartsHostingDeployer` = `firebasehosting.sites.get` + `firebasehosting.sites.update` only (no site create/delete/list, no database, no IAM). Every run checks this with `perm_check.py` | trusted workflow, routine (D2) |
| `github-security-deployer` (existing SEC Hosting) | existing, **unchanged** | no (`roles/firebasehosting.admin`: Hosting incl. site create/delete; no database) | existing SEC workflow; tightening is a separate future decision (§19) |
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
  - `--phase base`: APIs, verifier role, **least-privilege Hosting role** (`dartsHostingDeployer`), pools/providers, Hosting and verifier SAs. If either Hosting permission is not supported in custom roles, `plan`/`apply` STOP; there is no fallback to `roles/firebasehosting.admin`.
  - `--phase rules`: the rules role and the two rules SAs with their bindings. It continues the same run manifest (`--resume <run>`) and needs `--gate-report`. It refuses unless the base phase is complete in **both** projects, before any write.
- **Plans:**
  - Mock: 27 base changes (10 API enables, STG 11, SEC 6) + 8 rules changes; see `setup/PLAN-INVENTORY-mock.txt`.
  - **Real Phase I1 base plan:** 19 (STG 13, SEC 6, LIVE 0). With revision 5 it is expected to be **20** (STG 14, SEC 6), reconciled in §18.
- **Fail-closed inspection:** OK / NOT_FOUND / DENIED / ERROR. plan/apply refuse with any required UNVERIFIED row.
- **Verify:** `verify --phase … --run <id>` stores `snapshot_after` and an inventory diff in the manifest.
- **Rollback:** removes only resources tagged with the run and bindings added by it.
- **Production:** id and number are refused for every write.

## 10. Implementation sequence and approval boundaries
Each line is a **separate explicit approval**. Stop and report after each step.

| Phase | What | Who | Effect / boundary |
|---|---|---|---|
| I0 | Approve this plan | ChatGPT review, Ryan | nothing executes |
| I1 | Read-only inventory C1–C5 | Ryan, Cloud Shell | **done** (findings §17) |
| I1b | Consolidated owner checks O1–O6 (§12), plus GitHub CLI credential cleanup (§20) | Ryan, Cloud Shell | read-only (staging isolation reads production Auth ids and e-mails in memory only; approve explicitly) |
| I2 | `apply --phase base`, then `verify --phase base --run <id>` | Ryan, Cloud Shell | STG/SEC only; **no identity with database access exists afterwards**; the Hosting identity has the custom role only |
| I3 | Create the `sec-rules`/`stg-rules` gates (§7); run C2; both gates PASS | Ryan, GitHub UI | settings only |
| I4 | PR to `main`: trusted workflows, `.github/ci/*`, `.github/rules-tests/` + lockfile (D7), `rules-resolutions.json`, `deploy-monitor.yml`, `env-verify.yml`, CODEOWNERS unchanged | Claude opens, Ryan approves | one Pages rebuild of unchanged content (`.github` is not published). Then a dispatched `env-verify` gives PASS and the verifier gets 401/403 on database rules and data |
| I5 | Push `rules.yml` + marked `deploy-target.json` (+ D3 marker patch) to `security-hardening-v1` | Claude push, after approval | also redeploys SEC Hosting with the same content. The rules job waits: confirm only Ryan can approve; **Ryan rejects**; no credential can exist (no rules SA yet) |
| I6 | `apply --phase rules --resume <run> --gate-report <fresh report>`, then `verify --phase rules` | Ryan, Cloud Shell | the rules identities now exist, behind the proven gate. **The STG rules identity is used (I8) only after O5 shows no evidence of production data in staging (D1 condition)** |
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

**I8 checks:**
- Hosting attestation, compatibility, re-attestation and served-file verification.
- **Hosting least-privilege proof H1–H5 (§18): the first run goes to the preview channel only.**
- Negatives: a Hosting push to `staging/live` while final rules are live → compatibility STOP before any credential; `perm_check` refuses a widened identity; the monitor shows OK.

**Never in this plan:** production cloud permissions, LIVE changes, production rules markers (D3), automatic redeploys, administrator bypass.

## 11. Administrative actions required from Ryan
1. Done: C1–C5. Next: run `inspect/owner_checks.sh` once (O1–O6; one hidden optional prompt) and paste the log. Then do the GitHub CLI cleanup (§20), revoking first.
2. Approve and run the base phase (I2) and the rules phase (I6) in Cloud Shell. You type `APPLY` yourself.
3. Create the two environment gates (I3) exactly as in §7.
4. Approve the `main` PR (I4) after reviewing the lockfile (D7).
5. Approve or reject rules runs (I5 reject, I7/I8 approve) and the integrity check.
6. For emergencies or unresolved writes: PRs to `ci/rules-resolutions.json`; the §13 procedure.
7. Activate the non-production ruleset (I10).

## 12. Read-only owner checks (one command; replace `<SHA>` with the revision commit in the report)
```
cd ~/darts-prop 2>/dev/null || git clone https://github.com/drknss89/darts-scorer.git ~/darts-prop && cd ~/darts-prop
git fetch origin <SHA> && git checkout --detach <SHA>
bash proposals/infra/inspect/owner_checks.sh <SHA>
```
The script runs O1–O6. It prints no tokens, e-mails, ids or records, and writes only its own log in `~/darts-owner-checks/` (mode 600).

| Check | What it does |
|---|---|
| O1 | the checkout is exactly the reviewed commit and is clean |
| O2 | `darts_infra.py inspect`, incl. the new effective-access indicators (§17) |
| O3 | `plan --phase base` with a per-project count (expected STG 14, SEC 6, LIVE 0) |
| O4 | custom-role support of `firebasehosting.sites.get/update` |
| O5 | staging data isolation (§17, C4). One optional hidden prompt for your own e-mail addresses, which are hashed in memory only |
| O6 | local GitHub CLI credential state, yes/no only |

The GitHub gate report (C2) is needed again only in I3. Use the short-lived method in §20 for it.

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
| setup tool incl. phases, gate, Hosting role, effective-access indicators | 40 |
| CI tools | 18 |
| rules release, evidence, unresolved writes, attestation, integrity, overlap check | 47 |
| deployment monitor | 8 |
| trust boundary (WIF matrix, build, target, evidence schema, patch, permission self-check) | 20 |
| staging isolation check | 7 |
| workflow static | 9 |
| GitHub inspection incl. gates | 11 |
| **Total** | **160** |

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
  - whether the existing SEC Hosting automation serves the branch files byte for byte (the monitor assumes it; adjust in I7 if not);
  - **whether a custom role can grant Hosting deploy access.** Firebase documents that custom roles may not control Hosting; the proof is H1–H5;
  - **who GitHub records as the creator of Actions environment deployments.** History provenance requires `github-actions[bot]`, while the Pages deployment `8331828850` was created by `drknss89-claude`. If Actions records differ, history STOPs (fail closed) and needs a reviewed adjustment, verified in I7;
  - staging data isolation (C4) is UNVERIFIED until O5 runs;
  - effective IAM (group membership, service agents, legacy database secrets) is only partly evidenced (§17).

## 16. File index
| Path | Proposed location |
|---|---|
| `ci/*.py`, `ci/rules_test.sh`, `ci/*.json` | `.github/ci/` on `main` |
| `rules-tests/` | `.github/rules-tests/` on `main` (D7) |
| `workflows/main/*.yml` | `.github/workflows/` on `main` |
| `workflows/caller/*.yml` | the named branches |
| `rules-patch/build_rules-marker.diff` | SEC/STG branches only (D3) |
| `setup/darts_infra.py`, `github_inspect.py`, `inspect/owner_checks.sh`, `inspect/staging_isolation.py` | run by Ryan in Cloud Shell (read-only except `apply`/`rollback`) |
| `rulesets/` | production ruleset record (done) and the non-production ruleset proposal (I10) |
| `tests/` | local test suite |

## 17. Phase I1 findings (2026-12-06) and evidence classes
Evidence labels:
- **[Owner]** reported by Ryan from Cloud Shell or GitHub output and screenshots, not seen by Claude.
- **[Verified]** independently checked by Claude through the GitHub API on 2026-12-06.
- **[Mocked]** local tests only.
- **[Unverified]** not yet established.

| Item | Evidence | Result |
|---|---|---|
| C1 projects | [Owner] | All three project ids and numbers match. No parent organisation or folder. `inspect`: 0 FAIL, 0 required UNVERIFIED. No user-managed staging keys. SEC Hosting provider active. No foreign Darts members in production direct IAM. No active production WIF pool |
| C1 plan | [Owner] | Base plan 19 changes: STG 13, SEC 6, LIVE 0; "nothing was changed". Reconciliation in §18 |
| C1 effective IAM | [Unverified] | Direct policies only; see below |
| C2 GitHub settings | [Owner] | Admin drknss89; public; Actions enabled; **all actions allowed**; SHA pinning not required; default workflow permissions read; Actions cannot approve PRs; only environment `github-pages` (branch policy) |
| C2 ruleset | [Verified] | Only ruleset 28885379, active. Claude cannot read environments through its connector, so the environment count rests on [Owner] |
| C3 Hosting role | [Owner] and public Google documentation | `roles/firebasehosting.admin` = the 10 permissions listed, including `sites.create`/`sites.delete`; Hosting has only 5 permissions in total. Least-privilege role: §18 |
| C4 staging data | **[Unverified]** | Not PASS. Repository evidence below; procedure O5 |
| C5 runs | [Owner] and [Verified] | See the next list |

**C5, independently verified:**
- Total workflow runs: 72. Nonterminal runs: 0 (`queued`, `in_progress`, `waiting`, `requested`, `pending`, `action_required` each 0).
- Active workflows: `pages-build-deployment`, `SEC hosting deploy`, `SEC WIF negative test`. No staging workflow has ever run.
- Latest runs:
  - Pages 47695515185 success at 9ce2bc5;
  - SEC Hosting 47669486944 success at e034d14, after the failed 47667440183 at 633bf0a and the successful 47667616378 at 507a4bd;
  - SEC WIF negative test 47667218175 success at 510e725;
  - cancelled Pages runs 46962866357 and 46540763497, each followed by a successful run.
- Deployments: latest `github-pages` deployment **8331828850** (9ce2bc5, success). Previous ones are inactive. No other environment has deployments; the SEC Hosting workflow uses no GitHub environment.
- Branch heads:
  - `main` 9ce2bc5d71ba;
  - `security-hardening-v1` e034d14d018d;
  - `staging/security-hardening-v1` d28dc1ab7bd3;
  - `staging/scoreboard-alignment` bc8be693889f;
  - `staging/professional-v2` f18edd496a74;
  - `evidence/issue-10-ruleset-trial` 66c79a20700c;
  - `test/sec-wif-negative` 510e725eb8fb.

**C4 repository investigation** ([Verified]; all 25+ remote branches, 179 commits):
- No `database:set`, `database:push`, `database:update`, `auth:import` or `auth:export` anywhere, and no import, migration or seeding tool for Firebase data.
- The staging project first appears on 2026-12-02 (`60843e0`, staging build config). Staging docs and tools only back up **staging** itself (`staging-rules.sh backup-data`, in Cloud Shell only).
- The Security V1 release doc tells testers to use disposable staging accounts.

**Conclusion: no repository evidence of a copy, but console imports (JSON import in the Realtime Database console, `auth:import` run by hand) leave no repository trace.** This stays [Unverified] until O5 runs.

**O5 (`inspect/staging_isolation.py`), owner-run and read-only:**
- Reads staging Auth ids, e-mails and creation times; production Auth ids and e-mails; and **shallow key lists of the staging database only**. Production database data is never read.
- Everything stays in memory and is HMAC'd under a random per-run key. Only counts are printed.
- **Evidence of a copy:**
  - E1: the same Auth id in both projects (ids are per project; only an import keeps them);
  - E2: a staging account created before the staging project existed;
  - E3: a staging `/users` key equal to a production Auth id.
- **Review:**
  - R1: e-mails in both projects other than Ryan's own, which he may type in hidden;
  - R2: staging user data without a staging account.
- Any failed read means UNVERIFIED, never PASS.
- **Limit:** data re-keyed under new ids is not detectable without reading contents, which this check deliberately avoids.
- If O5 reports evidence or review items, the STG rules identity stays unused. Clearing them is an owner decision; this plan deletes nothing.

**Effective IAM:**
- **Evidenced today:** direct allow policies of all 3 projects and of every service account; keys; WIF pools.
- **Added to O2:**
  - public principals (FAIL if any);
  - group and domain principals (membership not expanded → UNVERIFIED, non-blocking);
  - conditional bindings;
  - service accounts holding broad roles;
  - user-managed key counts per project;
  - IAM deny-policy presence.
- **Still needed:**
  - (a) group membership, if O2 shows any group or domain principal;
  - (b) **legacy Realtime Database secrets**: they bypass IAM and have no API, so Ryan checks once per project in Firebase console → Project settings → Service accounts → Database secrets, and reports counts only;
  - (c) a complete effective-access computation would need Policy Analyzer (Cloud Asset API). Enabling it is a change, so it is an optional, separate decision.
- Google-managed service agents are trusted by design and not evaluated.

## 18. Least-privilege STG Hosting role and base-plan reconciliation
**Operations and the permission each needs** ([Verified] from `ci/hosting_deploy.py`; Hosting has exactly five permissions):

| Operation | REST call | Permission |
|---|---|---|
| read channel (preview TTL, current release) | `GET sites/S/channels/C` | `sites.get` |
| create version | `POST sites/S/versions` | `sites.update` |
| upload files | `versions:populateFiles`, upload host | `sites.update` |
| finalize | `PATCH versions/V` | `sites.update` |
| extend preview TTL | `PATCH channels/C?updateMask=ttl` | `sites.update` |
| release (deploy and rollback) | `POST channels/C/releases?versionName=…` | `sites.update` |
| verify served site | public HTTPS | none |
| create or delete a site | never used | `sites.create` / `sites.delete` (**excluded**) |

**Custom role:** `dartsHostingDeployer` = `firebasehosting.sites.get`, `firebasehosting.sites.update`. Residual risk: `sites.update` also covers other updates to *existing* sites (for example other channels, site config, versions). It is mitigated by trusted code with a site and channel allowlist and by the self-check, but it cannot be made narrower with IAM. Not used for the existing SEC Hosting identity, which stays unchanged.

**Feasibility risk:** Firebase states that custom roles cannot currently control Hosting access. That is why there is no fallback:
- `plan` STOPs if either permission is not supported in custom roles (O4 checks it beforehand);
- `verify` requires exactly this role;
- `perm_check.py` stops any run whose token has anything else.

**Proof plan** (non-production; STG Hosting only; SEC Hosting untouched):
- **H1 (O4, read-only):** both permissions are SUPPORTED or TESTING for custom roles in `darts-scorer-staging`.
- **H2 (I2):** `verify --phase base` shows the role is exact, bound unconditionally to `github-stg-hosting` only, and impersonable only from `stg-hosting-live` and `stg-hosting-preview`.
- **H3 (I8, first run, preview channel only):** right after authentication, `perm_check.py --profile stg-hosting` calls `testIamPermissions` (side-effect free) and requires:
  - exactly `sites.get` + `sites.update` on STG;
  - none of `sites.create`, `sites.delete`, `sites.list`, database, IAM, Auth or service-usage permissions;
  - **nothing at all on SEC or LIVE** (negative cross-project test).

  Then a full preview deploy exercises every call in the table above.
- **H4 rollback:** a rollback is the same release call (same permission) with an older version. It is exercised in I8 by redeploying the previous preview commit. Ryan's Cloud Shell `firebase hosting:clone` remains the emergency path.
- **H5 failure handling:** a 403 or missing support → STOP and report the exact call. Ryan's options, each a separate approval:
  - (a) add **one** named permission, and justify it;
  - (b) explicitly approve `roles/firebasehosting.admin` for `github-stg-hosting`, with the documented create/delete risk;
  - (c) keep STG Hosting deploys manual.

  Never automatic.

**Reconciliation of 19 vs mock** ([Owner] totals; the per-line split is an inference to confirm with O3):
- The mock assumed no API enabled: 10 enables.
- SEC 6 = 6 resources, so all 5 APIs are already enabled; that matches its existing Hosting WIF.
- STG 13 = 10 resources + 3 API enables, so 2 APIs are already enabled (probably Hosting and Database).

| Project | Revision 5 base plan |
|---|---|
| STG | **14**: 3 API enables + verifier role + Hosting role + pool + provider + 2 SAs + 2 project bindings + 3 impersonation bindings |
| SEC | **6** |
| LIVE | **0** |
| **Total** | **20** |

Rules phase: 8 (4 per project), only after I3 and I5. The run is resumable (`apply --resume <run>`) and rolls back only its own tagged resources.

## 19. Review of the OIDC conditions, trusted workflows, environments and deferred identities
1. **Conditions bind** repository id, environment, event, ref, trusted `job_workflow_ref` on `main`, and the GitHub-hosted runner. Environment names are compared exactly, so the I3 gates must be created with exactly `sec-rules` and `stg-rules` in lower case (a mismatch fails closed).
2. **`stg-hosting-live` / `stg-hosting-preview`** would be created automatically on first use without protection. WIF already restricts ref and workflow. **Recommended in I3 (optional, settings only):** create both with a deployment-branch policy of exactly one branch each, as defence in depth.
3. **"All actions allowed"** ([Owner] C2). Every proposed workflow pins actions by full SHA (static test). **Recommended separate decision:** allow only GitHub-owned actions plus `google-github-actions/auth`. Pages uses GitHub-owned actions only.
4. **The existing SEC Hosting provider** (`github-actions-security`) binds repository, ref and event only: any workflow pushed to `security-hardening-v1` can deploy SEC Hosting. It is left unchanged as instructed. A future tightening (environment + `job_workflow_ref`) is a separate decision.
5. **Deferred rules identities:** created only in I6, after I3 (gate PASS report) and I5 (rejection proof). The STG rules identity is not used before O5 clears staging isolation.
6. **Defaults confirmed good** ([Owner]): workflow token read-only by default; Actions cannot approve PRs.
7. **Deployment-record creator assumption:** see §15. Verified in I7 before any reliance.

## 20. Cleanup of the temporary GitHub CLI login in Cloud Shell
Claude never reads, displays or requests the token. Ryan does these steps.
1. **Revoke on GitHub first.** This invalidates the token wherever it is stored: github.com → Settings → Applications → **Authorized OAuth Apps** → **GitHub CLI** → Revoke. This also signs out GitHub CLI on any other machine, which then needs `gh auth login` again. If a personal access token was used instead: Settings → Developer settings → Personal access tokens → delete it.
2. **Local cleanup in Cloud Shell** (nothing is printed):
   ```
   gh auth logout --hostname github.com || true
   git config --global --unset-all credential.https://github.com.helper || true
   git config --global --unset-all credential.https://gist.github.com.helper || true
   rm -f ~/.config/gh/hosts.yml
   grep -q github.com ~/.git-credentials 2>/dev/null && sed -i '/github\.com/d' ~/.git-credentials || true
   ```
   Then re-run only O6 of `owner_checks.sh`, or the whole script: every answer must be "no". If shell history ever held a token, also run `history -c && : > ~/.bash_history`.
3. **Next time a GitHub report is needed (I3):** avoid a stored login.
   - Create a **fine-grained token** for `drknss89/darts-scorer` only, read-only (Administration, Environments, Actions, Deployments, Metadata), expiring in 1 day.
   - Enter it with `read -rs GH_TOKEN && export GH_TOKEN` (hidden, not in history), and do **not** run `gh auth setup-git`.
   - Run `github_inspect.py`, then `unset GH_TOKEN`, and delete the token on GitHub.
