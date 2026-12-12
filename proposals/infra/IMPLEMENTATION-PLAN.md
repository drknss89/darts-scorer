# Non-production infrastructure automation: authoritative implementation plan (issue #10)

Proposal only. Nothing in this directory is active, and nothing here has been executed against GitHub settings, Google Cloud, Firebase, Hosting or any environment branch. C1.1 R2 (§52) adds the H1 regression tests (test-only) and records the deferred hardenings. C1.1 (§51) corrects A1 incident 1 (P1–P5). Revision 30 (§50) makes binary installation cross-filesystem safe. Revision 29 (§49) hardens the summary consistency checks in evidence publication. Revision 28 (§48) records the accepted reconciliation (I3 closed, M1 review complete) and makes isolation evidence, audit results and the evidence class fail closed. Owner steps 0–5 evidence is reconciled in §47, with C1 review materials in `c1/C1-REVIEW.md`. Revision 27 adds the approved Chromium option B comparison procedure (§46). Revision 26 fixes process-detection failures and redirect validation, and reports the Chromium provenance investigation (§45). Revision 25 consolidates the remaining review findings for review (§44, `REVIEW-MANIFEST-R22-R25.md`, C1 review diff). Revision 24 applies ChatGPT's five required corrections to revision 23 (§43). Revision 23 proposes credential-free CI for dependency preparation and emulator tests (owner decision N2 = option C, §42). Revision 22 applies ChatGPT's six required corrections to revision 21: fail-closed owner commands, stop at the first failed test, private never-deleted working directories, full SHA-512 integrity validation, dispatch-only workflows with a two-key schedule activation, and the verifier environment specification (§41). Revision 5 (after the Phase I1 inspection) added §17–§20 and the least-privilege Hosting role. Revision 20 reconciles I3 (§37), proposes I4 (§38), adds the roadmap (§39, with the H1 production rules rollout proposal in `proposals/security/`) and a fail-closed key-count check. Revision 19 (docs only) adds the consolidated final security review (§36). Revision 18 (docs only) closes I2 (§34) and proposes I3 (§35). Revision 17 (docs only) records O5 and the final pre-implementation readiness and I2 sequence (§33). Revision 16 makes O5 failures diagnosable (classified, masked error reasons) and adds a read-only, staging-only `--diagnose` mode (§32). Revision 15 defers (never assumes) custom-role permissions that report apiDisabled only because the plan itself enables their API, and re-checks them at apply before the role is created (§31). Revision 14 separates grant changes from recorded-policy observations, reads the observed `request.member` invitation field, orders events by exact timestamps, explains finding-id transitions and the O3 exit (§30). Revision 13 reconciles project ownership invitations and acceptances strictly and reviews U1's Owner+Admin (§29). Revision 12 adds an ownership-history diagnostic beyond SetIamPolicy, fixes the history reconciliation (case, delta locations, full-policy evidence, ties, repeated roles) and counts distinct principals (§28). Revision 11 binds the Firebase Admin SDK role set to audit-log provenance, evaluates roles such as Admin (`roles/admin`) from Google's role metadata, treats Admin/Writer as privileged in the gate, reconciles IAM history with the current policy, and assesses the Token Creator reach and options (§27). Revision 10 adds a read-only verification of the four blocking findings with per-finding acceptance criteria (`inspect/verify_findings.py`, §26). Revision 9 (after the owner ran revision 8) parses the deny-policy listing by its documented response envelope, adds a values-free structure report and `--help` to `diagnose_deny.py`, explains the IAM API enablement difference, shares duplicate handling between `plan` and O4, makes the review fail closed on every unverified inventory check, and consolidates the owner steps for the four findings (§25). Revision 8 binds the privileged-user finding to the exact set of identities, roles and conditions, makes the review fail closed on incomplete inventories, analyses impersonation by capability at account and project level, hardens O4 metadata validation (shared with `plan`), gives `diagnose_deny.py` a verdict and exit status, stops the owner checks after a failed O1, and masks diagnostic output (§24). Revision 7 (after the owner ran revision 6 against real infrastructure) fixes the O4 parser, the deny-policy listing and its error classes, and adds the private findings review (§22), deny diagnostics (§23) and updated cleanup notes (§20). Revision 6 separated the staging data check from the owner checks, treats its results as indicators, hardens the permission self-check, adds a cross-environment relevance gate and a real rollback proof, targets the CLI cleanup, and adds §21 (legacy database secrets). This file **replaces** `MILESTONE-8.md`, `REVISION-3.md` and `REPORT.md`. They were removed in the revision-4 commit and remain in git history.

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
| `github-stg-hosting` (push: deploy; manual dispatch: rollback to the previous version only) | base phase | **no**. Revision 5: custom role `dartsHostingDeployer` = `firebasehosting.sites.get` + `firebasehosting.sites.update` only (no site create/delete/list, no database, no IAM). Every run checks this with `perm_check.py` | trusted workflow, routine (D2) |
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
- `deploy-monitor.yml` runs on `main` on demand; every 6 hours only after the two-key schedule activation (revision 22, §41.5). Permissions are read-only, there is no id-token, and LIVE is out of scope.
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
| I1b | Owner checks O1–O4 + O6 (§12, one command), GitHub CLI cleanup (§20), legacy database secret counts (§21) | Ryan, Cloud Shell / console | read-only; no production user data |
| I1c | O5 staging data indicators, **staging only** (§17) | Ryan, Cloud Shell | read-only; no production data |
| I1d | *Optional, separate explicit approval:* O5 `--compare-production` (reads production Auth ids and e-mails into memory) | Ryan | read-only; counts only |
| I2 | `apply --phase base`, then `verify --phase base --run <id>` (**complete**, run `20261207T211406Z-a6cb65`, §34) | Ryan, Cloud Shell | STG/SEC only; **no identity with database access exists afterwards**; the Hosting identity has the custom role only |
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
1. Done: C1–C5. Next: GitHub CLI cleanup (§20); then `inspect/owner_checks.sh` (O1–O4, O6) and paste the terminal summary; legacy secret counts (§21); O5 staging-only. The production comparison is a separate decision.
2. Approve and run the base phase (I2) and the rules phase (I6) in Cloud Shell. You type `APPLY` yourself.
3. Create the two environment gates (I3) exactly as in §7.
4. Approve the `main` PR (I4) after reviewing the lockfile (D7).
5. Approve or reject rules runs (I5 reject, I7/I8 approve) and the integrity check.
6. For emergencies or unresolved writes: PRs to `ci/rules-resolutions.json`; the §13 procedure.
7. Activate the non-production ruleset (I10).

## 12. Owner commands (revision 7), in three groups
Check out the reviewed commit once:
```
cd ~/darts-prop 2>/dev/null || git clone https://github.com/drknss89/darts-scorer.git ~/darts-prop && cd ~/darts-prop
git fetch origin <SHA> && git checkout --detach <SHA>
```

**A. Sanitized: the output may be pasted into the issue**
```
bash proposals/infra/inspect/owner_checks.sh <SHA>          # O1–O4 + O6: summary + OVERALL; detail in a private log
python3 proposals/infra/inspect/review_findings.py          # the blocking findings, classified without identities (§22)
python3 proposals/infra/inspect/diagnose_deny.py            # deny listing: structure (no values), classes, IAM API, quota project (§23, §25)
```
`owner_checks.sh` prints one line per check and `OVERALL PASS|FAIL`; exit 0 only if every check passes.

**B. Private: on your own terminal only; never paste, screenshot or save.** The terminal-only check cannot stop screen recording, terminal scrollback or Cloud Shell session logging; clear the screen afterwards with `clear && printf '\033[3J'`.
```
python3 proposals/infra/inspect/review_findings.py --private-identities     # adds e-mail addresses; refuses to write to a file or pipe
```
Plus the console and audit-log steps in §22. After the review, re-run A with only the ids you accepted:
`ACCEPT_BINDINGS="id1 id2" bash proposals/infra/inspect/owner_checks.sh <SHA>`

**C. Separately gated: production user data stays separate**
- `python3 proposals/infra/inspect/staging_isolation.py` reads staging only (§17).
- `--compare-production` needs its own explicit approval.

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
| setup tool incl. phases, gate, Hosting role, relevance gate, deny-policy classes and response schema, privileged-user id, shared O4 rule incl. duplicates | 47 |
| CI tools incl. Hosting rollback-previous | 19 |
| rules release, evidence, unresolved writes, attestation, integrity, overlap check | 47 |
| deployment monitor | 8 |
| trust boundary (WIF matrix, build, target, evidence schema, patch, permission self-check incl. failure kinds) | 22 |
| staging data indicator check; classified masked failures, --diagnose (revision 16) | 13 |
| owner checks script end to end (stub gcloud/gh), O4 regression, O1 stop, log masking | 11 |
| workflow static (incl. scopes for the self-check, rollback job) | 9 |
| GitHub inspection incl. gates | 11 |
| findings review aid, capability analysis, completeness incl. unverified checks, deny diagnosis verdict, structure report, `--help`, shared duplicate rule | 18 |
| findings verification: criteria, labels, cross-environment, keys, audit log masking; provenance, role metadata, history reconciliation, escalation targets, workloads, Admin/Writer in the gate | 14 |
| ownership history diagnostic and reconciliation fixes | 10 |
| ownership invitations/acceptances: exact sequence, failed, unrelated, ambiguous, cancelled, revoked, structure | 9 |
| revision 14: provenance vs observations, request.member, sub-second order, fingerprints, O3 reason | 11 |
| revision 15: apiDisabled deferral, apply-time revalidation, no substitution, O3 counts | 11 |
| fail-closed user-managed key counts on every service account (revision 20) | 6 |
| **Total** | **266** |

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
  - staging data isolation (C4) stays UNVERIFIED: O5 can only find indicators, never prove isolation;
  - `perm_check.py` covers a finite list of project-level permissions; O4 is metadata only;
  - the rollback dispatch can be started by anyone with write access (Claude included). It only re-releases the previous staging version, under the same lock and checks.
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

**O5 (`inspect/staging_isolation.py`), owner-run, read-only, separate from the owner checks:**
- **Default (staging only):** staging Auth ids, e-mails and creation times; the staging project's creation time; **shallow key lists of the staging database**. Nothing from production.
- **`--compare-production`** (separate explicit owner approval and a typed confirmation): also production **Auth** ids and e-mails. The production database is never read.
- Everything stays in memory, HMAC'd under a random per-run key. Only counts are printed.
- **Indicators, each requiring investigation; none is proof of an import:**
  - I-A: staging accounts created before the staging project existed;
  - I-B: staging `/users` keys without a staging account;
  - I-C: Auth ids equal in both projects (comparison mode);
  - I-D: staging `/users` keys equal to production Auth ids (comparison mode);
  - I-E: e-mails in both projects other than Ryan's own, which he may type in hidden (comparison mode).
- **"No indicators found" is not proof of isolation.** Not detectable:
  - data copied under new ids or re-keyed;
  - game or history content copied into new records;
  - accounts re-created by hand with the same e-mail (hidden by the owner exclusion);
  - copies that have since been deleted;
  - anything outside Auth, `/users`, `/games` and `/cams`.
- Any failed read means UNVERIFIED.
- Indicators, or an owner decision that the staging-only check is insufficient, keep the STG rules identity unused until Ryan decides. This plan never deletes data.

**Effective IAM and the cross-environment relevance gate (`inspect`, revision 6):**
- **Evidenced:**
  - direct allow policies of all 3 projects and every service account;
  - public principals (FAIL);
  - user-managed key counts;
  - deny-policy presence;
  - WIF pools.
- **Relevance gate.** Before any privileged automation, every one of these is a **required UNVERIFIED item** that blocks `plan`/`apply` until Ryan has reviewed it:
  - (a) group/domain principals with a privileged role (membership unknown);
  - (b) conditional bindings on a privileged role;
  - (c) non-human principals that can impersonate service accounts or administer IAM at project level;
  - (d) any non-owner principal on an existing STG/SEC service account's policy, other than the project's own workload-identity pools;
  - (e) more than one human user holding privileged roles.

  Reviewing a finding means confirming it cannot reach another environment, then passing its printed id with `--accept-binding` (or `ACCEPT_BINDINGS` for the owner checks). Identities are never printed. Google-managed service agents are listed as trusted by design.
- **Still outside automated evidence:**
  - group membership itself (Ryan confirms in the console);
  - **legacy Realtime Database secrets** (§21);
  - a complete effective-access computation, which would need Policy Analyzer (an optional, separate decision, since enabling it is a change).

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
- **H1 (O4, read-only):** both permissions are SUPPORTED or TESTING for custom roles in `darts-scorer-staging`. **This is metadata only.** It proves neither deploy nor rollback; only H3 and H4 do.
  - **Revision 7 fix:** O4 now reads JSON. The API **omits** `customRolesSupportLevel` when it is SUPPORTED (the default enum value), so the revision 6 `value(name,customRolesSupportLevel)` output had an empty second column, and its awk parser reported "missing".
  - Rules: exact names; an absent level means SUPPORTED, and is shown as such; TESTING is allowed; NOT_SUPPORTED, `onlyInPredefinedRoles` or unparseable output → FAIL.
  - `darts_infra.py plan` applies the same rule. Regression tests use the observed output shape.
- **H2 (I2):** `verify --phase base` shows the role is exact, bound unconditionally to `github-stg-hosting` only, and impersonable only from `stg-hosting-live` and `stg-hosting-preview`.
- **H3 (I8, first run, preview channel only):** right after authentication, `perm_check.py --profile stg-hosting` calls `testIamPermissions` (side-effect free; the token carries the `cloud-platform` scope it needs) and requires:
  - exactly `sites.get` + `sites.update` on STG;
  - none of `sites.create`, `sites.delete`, `sites.list`, database, IAM, Auth or service-usage permissions;
  - on SEC and LIVE, none of the tested permissions, or no visibility (negative cross-project test).

  Scope errors, a disabled API, an untestable permission or any other API failure are reported separately and STOP. A PASS covers **only the tested list** of project-level permissions on the three projects; it is not proof of complete isolation, because resource-level grants, untested permissions, other projects and data-plane access are not covered. Google describes `testIamPermissions` as a tool for permission-aware interfaces, not as an authorization check.

  Then a full preview deploy exercises every call in the table above.
- **H4 rollback, actually executed:** after two preview deploys, a manual dispatch of the STG Hosting workflow on `staging/security-hardening-v1` runs the trusted `rollback` job:
  - `hosting_deploy.py rollback-previous` finds the previous version in the channel's release history (`sites.get`);
  - it re-releases that version (`sites.update`);
  - it confirms the channel serves it.

  The job has the same lock, claims check and permission self-check. Ryan's Cloud Shell `firebase hosting:clone` remains the emergency path.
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

## 20. Cleanup of the temporary GitHub CLI login in Cloud Shell (targeted; updated in revision 7)
**Done by Ryan on 2026-12-06 ([Owner]):**
- The GitHub CLI OAuth authorization was revoked on GitHub.
- Local logout needed `--no-revoke`, because the authorization was already revoked.
- The helper found was exactly `!/usr/bin/gh auth git-credential`.
- `gh auth status` now exits 1, and O6 PASSes.

The procedure for any future temporary login follows. Claude never reads, displays or requests the token.

**1. GitHub side:** github.com → Settings → Applications → **Authorized OAuth Apps** → **GitHub CLI** → Revoke. If GitHub CLI is used on other devices, they need `gh auth login` again. For a temporary personal access token, delete only that token.

**2. Cloud Shell** (observed order: revoke first, so logout must not try to revoke again):
```
gh auth logout --hostname github.com --user drknss89 --no-revoke     # removes only this account's stored token
git config --global --get-all credential.https://github.com.helper   # shows helper names only, never a secret
git config --global --unset credential.https://github.com.helper 'gh auth git-credential'   # matches !/usr/bin/gh auth git-credential
git config --global --unset credential.https://gist.github.com.helper 'gh auth git-credential'
```
- If you log out **before** revoking, plain `gh auth logout --hostname github.com --user drknss89` is enough.
- `gh auth setup-git` may also add an empty helper entry. Remove it only if the listing shows it: `git config --global --unset credential.https://github.com.helper '^$'`.
- Do not delete `~/.config/gh/hosts.yml`, `~/.git-credentials` or shell history wholesale. Remove a single drknss89 line only if O6 reports one:
  - `sed -i -E '\#://drknss89(:[^@]*)?@github\.com#d' ~/.git-credentials`
  - `sed -i -E '/gh[opsu]_[A-Za-z0-9]{20,}/d' ~/.bash_history`

**3. Verify without exposing anything:** run `owner_checks.sh` (O6 = PASS). Optionally, `gh auth status --hostname github.com >/dev/null 2>&1; echo $?` should print `1`.

**4. Next time a GitHub report is needed (I3):**
- Create a **fine-grained token** for `drknss89/darts-scorer` only, read-only (Administration, Environments, Actions, Deployments, Metadata), expiring in 1 day.
- Enter it with `read -rs GH_TOKEN && export GH_TOKEN` (hidden, not in history); never run `gh auth login` or `gh auth setup-git`.
- Run `github_inspect.py`, then `unset GH_TOKEN`, and delete the token.

## 21. Legacy Realtime Database secrets: count only, never reveal
Legacy secrets bypass IAM and Firebase rules, and no API lists them. Firebase lists them in the Service Accounts section of the console. For **each** project (darts-scorer-staging, darts-scorer-security, darts-scorer-c9db4):
1. Open https://console.firebase.google.com and select the project.
2. Click the **gear icon** next to "Project Overview" → **Project settings** → **Service accounts** tab.
3. In the left-hand list, click **Database secrets** (under "Legacy credentials"). Each secret is a masked row (dots) with a **Show** link.
4. **Count the rows only.** Do **not** click **Show**, **Add secret**, the delete/revoke icon or any other button. No screenshot is needed.
5. Report: "STG n, SEC n, LIVE n".

Any non-zero count is a cross-environment risk to review: who holds that secret? Removing a secret is a separate owner decision. If the page or the entry is not offered, report "not shown" rather than 0.


## 22. Reviewing the four blocking findings (revision 7; nothing is accepted for you)
**Owner-reported from revision 6 ([Owner]):**

| Check | Result |
|---|---|
| O1 | PASS |
| O2 | UNVERIFIED: 0 FAIL, 4 required findings |
| O3 | FAIL: plan blocked, exit 2, **correctly**, because of the findings |
| O4 | FAIL: a parser bug, fixed (§18, `inspect/checks_lib.py`) |
| O6 | PASS |
| O5 | not run |

**The four findings:**

| Id | Project | Finding |
|---|---|---|
| `4e536c0332cf` | STG | project-level **Service Account Token Creator** held by a non-human principal |
| `c9c55a8da437` | SEC | same |
| `9ab5540199f4` | LIVE | same |
| `405c05af11d0` | LIVE | **two distinct users** with privileged roles |

**Why they matter:**
- A principal with Token Creator on a project can mint tokens for **every** service account in that project. That includes the github-* accounts this plan would create in STG and SEC, so it is a path around the WIF and approval gates.
- It becomes **cross-environment** if the principal is controlled from another project or environment, for example:
  - it belongs to another project;
  - another project's principals can act as it;
  - its key files are used elsewhere.
- One such principal in each of the three projects is consistent with Firebase's own Admin SDK accounts (`firebase-adminsdk-…`). Firebase grants them Token Creator so the Admin SDK can sign custom tokens. **That is a hypothesis to verify, not an assumption.**

**Step 1, sanitized (paste OK):** `python3 proposals/infra/inspect/review_findings.py`. For each finding it shows:
- the principal type and its **classification**: Firebase Admin SDK account, App Engine or Compute default, other user-created account, Google-managed agent, or another project's account;
- its home project and whether that is **cross-environment**;
- roles it holds in the other Darts projects;
- whether it is disabled, its user-managed key count, and who can act as it (counts, and how many of those are from other projects);
- for `405c05af11d0`: per user, whether it is the account you are signed in as, its roles, and consumer domain or not.

**Step 2, private (do not paste):** `python3 proposals/infra/inspect/review_findings.py --private-identities` on your terminal, or the console:
- **Token Creator principals:**
  - Google Cloud console → select the project → **IAM & Admin → IAM**, filter **Role: Service Account Token Creator**.
  - Click the principal and check its description, its keys (**Keys** tab, count only), and **Permissions → principals with access to this service account**.
  - In Firebase console → Project settings → **Service accounts**, the Firebase Admin SDK account's e-mail is shown. Compare it, but do **not** generate a key.
- **The two privileged LIVE users:**
  - IAM page for `darts-scorer-c9db4`, filter **Role: Owner** (and Editor).
  - In Firebase console → Project settings → **Users and permissions**, recognise each member.
  - *Optional:* who added each one, and when (Admin Activity audit log; read-only; output contains e-mail addresses, keep it private):
    ```
    gcloud logging read 'protoPayload.methodName="SetIamPolicy" AND protoPayload.serviceName="cloudresourcemanager.googleapis.com"' \
      --project=darts-scorer-c9db4 --freshness=400d --limit=50 \
      --format='table(timestamp, protoPayload.authenticationInfo.principalEmail)'
    ```

**Step 3, decide each finding yourself.** For each one, answer the questions the tool prints:
- Is it expected?
- Who controls it?
- Does it have keys, and where are they?
- Who can act as it?
- Is the role still needed?

Then either:
- accept it explicitly (re-run group A with `ACCEPT_BINDINGS="<id> …"`), and record a sanitized reason in the issue (e.g. "STG: Firebase Admin SDK account of STG, no keys, nobody else can act as it"); or
- keep it unaccepted. I2 then stays blocked, and any change to the binding (for example removing Token Creator, or removing a user) is a **separate owner decision outside this plan**.

**Ids are tied to the exact binding.** If a binding changes, its id changes and needs a fresh review. O3 stays FAIL until every finding is either gone or explicitly accepted.

## 23. IAM deny-policy listing (revision 7)
- **Cause found locally.** Revision 6 treated any non-list output as an error. When a project has no deny policies, `gcloud iam policies list … --format=json` may print **nothing** (with "Listed 0 items." on stderr), and revision 6 reported that as an inspection error.
- **Revision 7** uses the documented gcloud form with the project **number**. It accepts only:
  - exit 0 with a JSON list;
  - exit 0 with no output **and** gcloud's "Listed 0 items." notice.
- **Everything else is a required UNVERIFIED item, never a pass,** with one of these classes:

  | Class | Meaning |
  |---|---|
  | API_DISABLED | the IAM API is not enabled |
  | PERMISSION_DENIED | no permission to list deny policies |
  | SYNTAX | the command or attachment point was rejected |
  | UNSUPPORTED_RESOURCE | not found or not supported |
  | UNAUTHENTICATED | the gcloud login needs refreshing |
  | EMPTY_UNCONFIRMED | exit 0, no output and no "Listed 0 items." notice |
  | MALFORMED | the output is not a JSON list (superseded in revision 9: the documented object envelope is accepted, §25) |
  | OTHER | anything else |

- **Diagnosis (read-only, paste OK):** `python3 proposals/infra/inspect/diagnose_deny.py`. It tries the number, project-id and URL-encoded forms for STG, SEC and LIVE, reports whether `iam.googleapis.com` is enabled, and prints only exit codes, classes and masked last error lines.
- **Unverified:** the real stderr wording, until Ryan's diagnosis output is available.

## 24. Revision 8 corrections (review of revision 7)
1. **Privileged-user finding id (HIGH).**
   - The id of finding (e) is now derived from the canonical, order-independent set of every (user, privileged role, condition) binding of the project.
   - Replacing one user with another (same count), changing or adding a role, or changing a condition gives a **new id**, which needs a fresh review. Only ordering and non-privileged bindings leave it unchanged (regression tests).
   - Displayed output still shows only counts and per-user attributes.
   - **Consequence:** the LIVE id `405c05af11d0` reported for revision 6 is replaced by a new id. Run group A again to get it.
2. **Review fails closed on incomplete inventories (HIGH).**
   - `review_findings.py` checks the inventory first: IAM policies, service-account lists, custom roles, every service account's policy and keys, malformed parts, and a parent folder or organisation.
   - Anything missing is listed under "INVENTORY INCOMPLETE". Every dependent fact prints **UNKNOWN**, never "none", and the exit status is **2**.
   - "none found" is printed only for data actually read.
   - LIVE custom roles and deny policies are now read too (metadata only), so LIVE custom-role bindings can be evaluated.
3. **Impersonation analysis by capability.** Each binding is evaluated for what its role allows over service accounts:

   | Capability | What it allows |
   |---|---|
   | token | access token, signBlob, signJwt, implicit delegation, OIDC token |
   | actAs | attach the account to resources |
   | iam-admin | setIamPolicy, so it can grant itself the rest |
   | keys | create a key for the account |
   | none | none of the above |
   | UNKNOWN | any other predefined role, or an unreadable custom role |

   - Custom roles are evaluated from their permissions. Conditional bindings are counted separately as "condition not evaluated".
   - **No claim of isolation is made from direct policies.**
4. **Project-level inherited access** (bindings on the project apply to every service account in it) is evaluated alongside the account's own policy and shown as a separate level.
   - **Remaining limits:** group membership; the effect of deny policies; organisation policies (none: there is no parent); principal access boundaries; condition evaluation; Google-internal service-agent grants; Policy Analyzer is not used.
5. **O4 / plan metadata, one shared rule** (`darts_infra.testable_status`):
   - a missing level is SUPPORTED (shown as the API default);
   - SUPPORTED and TESTING are usable;
   - NOT_SUPPORTED, null, empty, non-string or unknown levels are not;
   - `onlyInPredefinedRoles` or `apiDisabled` = true are not usable, and non-boolean flags are malformed;
   - duplicate entries, a missing name and unparseable output fail;
   - `plan` STOPs on the same conditions.
6. **`diagnose_deny.py`** ends with `VERDICT PASS|FAIL`. A project passes only if the **required number form** lists successfully; the alternative forms never turn a failure into a pass. Exit 0 means all three pass, 1 means any failure, 2 means gcloud could not be run.
7. **Owner checks stop at O1.** If the checkout is not exactly the reviewed commit or has local or untracked changes, only git has run. The other checks show NOT_RUN and OVERALL FAIL.
   - Before running anything, check the checkout yourself: `git -C ~/darts-prop rev-parse HEAD` must equal the reviewed SHA, and `git -C ~/darts-prop status --porcelain --untracked-files=all` must print nothing.
8. **Sanitization:**
   - The owner-check log, `review_findings.py` (default mode) and `diagnose_deny.py` pass output through one masking function, which masks e-mail addresses (except this plan's own `github-*` accounts) and token-like strings (Google OAuth, GitHub, API keys).
   - O4's gcloud error output is now captured and masked instead of being appended raw.
   - `--private-identities` runs only on an interactive terminal, and prints a warning that this does not prevent screen recording, scrollback or session logging.
   - No tool reads credentials or production user data.
9. **Gates unchanged.** Nothing is accepted automatically; O2 stays UNVERIFIED and O3 blocked until each finding is gone or explicitly accepted by Ryan after review.

## 25. Revision 9 corrections (after the owner ran revision 8)
**Owner-reported from revision 8 ([Owner]):** O1 PASS; O2 0 FAIL, 7 required UNVERIFIED; O3 FAIL (blocked, exit 2); O4 PASS (both Hosting permissions supported through the omitted-field API default); O6 PASS; O5 not run. `diagnose_deny.py`: every attachment-point form in STG, SEC and LIVE returned exit 0 with "MALFORMED: not a JSON list"; `iam.googleapis.com` reported enabled in SEC only.

1. **What the deny listing actually returns.**
   - The IAM v2 `policies.list` method returns a JSON **object**, `{"policies": [Policy…], "nextPageToken": "…"}`; `nextPageToken` is absent on the last page. In proto3 JSON an empty list is omitted, so "no deny policies" is the object `{}`. Revision 8's "not a JSON list" result is consistent with that envelope ([Docs] IAM v2 REST reference, `policies.list` response body).
   - **Not assumed:** that the owner's output was `{}`. The structure report below shows the shape without values; until the owner runs it, which shape was returned stays **[Unverified]**.
2. **Values-free structure report.** `diagnose_deny.py` now prints, per project and form, the exit code, the class, and only the shape of the answer: JSON type, top-level key names and value types, list lengths and the key names inside list items, e.g. `object{policies: list[1] of object with keys {name,rules,uid}}` or `object{} (empty)`. No policy names, rules, principals or etags are printed; unusual key names print as `<non-standard key>`; output is masked as before. `--help` prints the description and exits 0; an unknown option exits 2.
3. **Parser, fail-closed** (`darts_infra.parse_deny_listing`, used by `inspect`, the review and the diagnosis):

   | Answer | Result |
   |---|---|
   | object with only `policies` (a list of objects with a string `name`) and/or `nextPageToken`, no further pages | OK (count of policies; `{}` = 0) |
   | JSON list of such objects | OK |
   | no output, exit 0, with "Listed 0 items." | OK, 0 |
   | `nextPageToken` non-empty | **INCOMPLETE** (more pages not read) |
   | unexpected top-level key | **UNKNOWN_SCHEMA** |
   | other JSON, non-list `policies`, entries without a name, non-string token | **MALFORMED** |
   | no output, no notice | EMPTY_UNCONFIRMED |
   | non-zero exit | API_DISABLED / PERMISSION_DENIED / SYNTAX / UNSUPPORTED_RESOURCE / UNAUTHENTICATED / OTHER |

   Only OK passes; every other class stays a **required UNVERIFIED** row. The policy count is information; deny-policy *effects* are still not evaluated.
4. **IAM API enablement difference (read-only explanation; nothing enabled).**
   - The report (enabled in SEC, not in STG or LIVE) matches the known state: SEC already has a WIF pool, and Google's WIF setup enables `iam.googleapis.com` in the pool project; STG has none yet and LIVE was never set up for CI ([Docs] Google "Configure Workload Identity Federation with deployment pipelines").
   - **Why the listing still works in STG and LIVE:** a call is checked against the API enablement and quota of the caller's *quota project* (gcloud's `billing/quota_project`, otherwise the active project), not of the project being inspected. If Cloud Shell's active project is SEC, every listing is charged to SEC. **[Inference]**, which the diagnosis now verifies by printing the active and quota project as STG / SEC / LIVE / another / unset (never the raw value).
   - The diagnosis reads the full enabled-service list as well as the filtered query and prints `DISAGREE` if they differ, so a filter error cannot masquerade as "not enabled".
   - **Plan impact: none new.** `iam.googleapis.com` was already in the base plan's API list for STG and SEC (enabled in STG during I2 apply; SEC has it). LIVE gets no API changes. O3 expectations (STG 14, SEC 6, LIVE 0) are unchanged.
5. **Duplicate Hosting metadata, one rule.** `darts_infra.permission_support` returns per permission `(usable, label)` and is used by both `plan` and O4. Exactly one entry per permission is required; ABSENT and DUPLICATE are not usable, even if duplicates agree. `plan` now STOPs with the label (e.g. `firebasehosting.sites.get (DUPLICATE)`) instead of silently using a set. O4's omitted-field rule (revision 8) is unchanged.
6. **Review failure propagation.** `review_findings.py` now treats every required inventory row that is UNVERIFIED or FAIL (e.g. an INCOMPLETE or UNKNOWN_SCHEMA deny listing) as "INVENTORY INCOMPLETE" and exits 2, in addition to the revision-8 completeness checks.
7. **The four outstanding findings are unchanged and still block O3:** STG Token Creator `4e536c0332cf`; SEC Token Creator `c9c55a8da437`; LIVE Token Creator `9ab5540199f4`; LIVE privileged users `4863c61ea10d`. Nothing is accepted by any tool.

**Consolidated owner steps (read-only; nothing is accepted for you).**
1. Check out the reviewed SHA and confirm it is clean (§12, §24 item 7).
2. Group A (paste OK): `bash proposals/infra/inspect/owner_checks.sh <SHA>`, `python3 proposals/infra/inspect/diagnose_deny.py`, `python3 proposals/infra/inspect/review_findings.py`. Expect O2 to show the four findings and, if the listing is now parsed, no deny-policy UNVERIFIED rows; paste any remaining class plus its structure line.
3. Group B (private, never paste): `review_findings.py --private-identities` and the §22 console steps. For each Token Creator id, establish: is it the project's own Firebase Admin SDK account, does it have user-managed keys (count), who can act as it, and does any other Darts project's principal appear. For `4863c61ea10d`, recognise every privileged LIVE user and whether each role is still needed.
4. Decide each id yourself: accept it with a sanitized reason in issue #10 and re-run group A with `ACCEPT_BINDINGS="<ids>"`, or leave it unaccepted (I2 stays blocked). Removing a role or user is a separate owner decision outside this plan.
5. Report the new O1–O6 summary, the diagnosis verdict, and which ids (if any) you accepted.

## 26. Verifying the four blocking findings (revision 10 proposal; nothing is accepted for you)
**Owner-reported from revision 9 ([Owner]):** O1 PASS; O2 UNVERIFIED (0 FAIL, 4 required findings; the three deny-policy rows are gone); O3 FAIL (blocked, exit 2, correctly); O4 PASS; O5 not run; O6 PASS.

**What is known without your data:**
- The three Token Creator findings are each a *non-human principal of the project's own kind* with project-level `roles/iam.serviceAccountTokenCreator`. The gate excludes Google-managed service agents (`service-…@gcp-sa-…`, `…@cloudservices…`), so these are **service accounts that live in a project**, not Google's internal agents. The likeliest explanation is each project's **Firebase Admin SDK account** (`firebase-adminsdk-xxxxx@<project>.iam.gserviceaccount.com`). Firebase creates it with that role so the Admin SDK can sign custom auth tokens. **[Hypothesis]** until the tool below shows it.
- **Effective reach of that role:** token, ID-token, signBlob and signJwt for **every** service account in the same project. In STG and SEC that includes the `github-*` accounts this plan creates or already has (`github-security-deployer`). In LIVE the Admin SDK account also has full Firebase admin access to production data by design. Whoever holds a key for it, or can act as it, inherits all of that.
- The LIVE privileged-users finding is two distinct `user:` principals with privileged roles. Whether both are yours is something only you can confirm.

**One command (paste OK), from the checked-out reviewed commit:**
```
python3 proposals/infra/inspect/verify_findings.py --audit
```
For each finding it prints every fact below with **MET / NOT MET / OWNER**, a per-finding line, and a summary. Identities appear only as labels: `U1`, `U2`, `you`, `<ENV> Admin SDK`, or a principal *kind*. Key ids and e-mail addresses are never printed. Exit 2 means the inventory or the audit log was incomplete: treat it as not eligible. `--audit` reads Admin Activity `SetIamPolicy` events (400 days; IAM metadata only, no app data). Omit `--audit` if you prefer.

**Acceptance criteria: Token Creator findings** (`4e536c0332cf` STG, `c9c55a8da437` SEC, `9ab5540199f4` LIVE). Accept only if **all** hold:

| # | Criterion | Checked by |
|---|---|---|
| T1 | principal is a service account, not a Google-managed agent | tool |
| T2 | it is the Firebase Admin SDK account **of the same project** | tool |
| T3 | its project roles are only `roles/iam.serviceAccountTokenCreator` and optionally `roles/firebase.sdkAdminServiceAgent` (Firebase's default) | tool |
| T4 | the binding is unconditional | tool |
| T5 | no user-managed keys, or every key is accounted for (you know where it is stored; it is in no CI secret and no other environment) | tool + you |
| T6 | nobody from another project, no UNKNOWN-effect role and no conditional binding can act as it | tool |
| T7 | it holds no role in any other Darts project | tool |
| T8 | it is the account shown in Firebase console → Project settings → **Service accounts** for that project, and you want Firebase's default grant kept | you |

Any NOT MET means **do not accept**. Keep it blocked and decide separately (outside this plan) whether to change it. For T5 with unexplained keys, deleting or disabling a key is also a separate decision; this plan does not do it.

**Acceptance criteria: LIVE privileged users** (`4863c61ea10d`). Accept only if **all** hold:

| # | Criterion | Checked by |
|---|---|---|
| U-a | exactly two users | tool |
| U-b | no conditional privileged binding | tool |
| U-c | one of them is the account running the check (`you`) | tool |
| U-d | you recognise the other (your own second account, or a named person you trust) and its role is still needed | you |
| U-e | both accounts have 2-Step Verification on | you, privately, for each account |
| U-f | the audit lines show no privileged grant by an actor you do not recognise | tool output + you |

The tool also shows, per user, its domain type and whether it holds roles in STG/SEC. The same person owning all three projects is expected for a one-person project; a second user present in LIVE only is the thing to explain.

**Private steps (never paste):**
- To see who `U2` actually is: `python3 proposals/infra/inspect/review_findings.py --private-identities`, or Firebase console → Project settings → **Users and permissions** for LIVE.
- To see the Admin SDK account e-mail: the Firebase console page in T8. Do **not** click "Generate new private key".
- 2-Step Verification: myaccount.google.com → Security, signed in as each account.

**Decision and record (you only):**
- For each id that meets every criterion, post a sanitized line in issue #10. For example: "`4e536c0332cf` STG: Admin SDK of STG, baseline roles, 0 keys, no foreign actors, matches console — accepted". Then run `ACCEPT_BINDINGS="<ids>" bash proposals/infra/inspect/owner_checks.sh <SHA>`.
- Ids are bound to the exact binding. If the tool shows a finding as **NEW** or a reported id as **NOT FOUND**, the binding changed: review the new id instead.
- O3 passes only when every remaining finding is accepted or gone. Nothing in this plan accepts, removes or changes any binding.

**Not covered:** group membership, IAM conditions, deny-policy effects, Google-internal agent grants, and grants older than the 400-day log. Their origin stays UNKNOWN; Firebase creates the Admin SDK grant when the project is set up.

## 27. Revision 11: the four findings, investigated (proposal; nothing is accepted for you)
**Owner-reported from revision 10 ([Owner], commit a0d43ff):** DATA complete.
- **Not eligible:** `4e536c0332cf` (STG), `c9c55a8da437` (SEC) and `9ab5540199f4` (LIVE).
- **`4863c61ea10d`** (LIVE users): data criteria met; owner items pending.
- **Admin SDK accounts:** each holds four project roles: `firebase.sdkAdminServiceAgent`, `firebaseauth.admin`, `firebasedatabase.admin` and `iam.serviceAccountTokenCreator`. Each has 0 keys and no roles in the other projects. The Token Creator grant is unconditional.
- **Who granted those roles:** Google-managed service agents, on STG 2026-12-02, SEC 2026-12-06 and LIVE 2026-11-06.
- **LIVE impersonation criterion:** failed on one UNKNOWN-effect binding, `roles/admin`.
- **LIVE history:** on 2026-11-06, U2 added `roles/admin` to U1 and removed `roles/owner` from U1. Both users hold `roles/owner` now.

### 1. The Admin SDK role set
- **[Docs] Firebase:** the `firebase-adminsdk-…` account is "added at the time of creating a Firebase project / adding Firebase services", to provide Admin SDK credentials. Firebase's page **does not list its roles**.
- **[Docs] Google IAM role reference:** `roles/firebase.sdkAdminServiceAgent` is a *service agent role* ("don't grant service agent roles to any principals except service agents"). The Admin SDK account is not a Google-managed agent, so Firebase granting it this role is Firebase's own design, not something we can confirm from documentation.
- **Consequence:**
  - There is no authoritative published list to allowlist. The only evidence is your audit log, which shows Google-managed agents granting the four roles.
  - The verifier therefore does **not** just widen the allowlist. A role passes only if:
    - **T3a:** it is in the observed four-role set; **and**
    - **T3b:** the audit log shows its last change was an ADD **by a Google-managed service agent**. A role granted by a person, a grant older than the log, or a missing or incomplete log is NOT MET.
  - **T3c (you):** the grant dates match when Firebase or a Firebase product was set up in that project. **SEC's grants are dated 2026-12-06 (the day of revision 9/10)**: confirm what was set up in SEC that day.

### 2. `roles/admin`
- **[Docs] IAM "Roles overview":** Admin (`roles/admin`), Writer and Reader are Google's current basic roles; Owner, Editor and Viewer are now the *legacy* basic roles. Admin contains all Writer permissions plus sensitive actions such as managing roles and permissions for a project. Unlike the legacy roles, it supports IAM Conditions.
- **Fixes, both fail-closed:**
  - **Effect from metadata.** The review and the verifier read `includedPermissions` from Google's role metadata (`gcloud iam roles describe ROLE`) for every predefined role outside the built-in table, and evaluate token, actAs, iam-admin and keys capabilities from them. Unreadable metadata keeps the effect **UNKNOWN** and makes the run exit 2. Nothing is suppressed.
  - **Gate.** `roles/admin` and `roles/writer` are now in the privileged and impersonation sets, like Owner and Editor. Previously a service account holding Admin or Writer would not have been flagged at all.
    - **Consequence:** U1's Admin grant is now part of the privileged-users set, so finding `4863c61ea10d` **will get a new id** on the next run. Review the new id; the old one shows NOT FOUND.

### 3. U1's Owner role on LIVE: history vs now
- **What revision 10 could and could not see:** it only read `SetIamPolicy` events from `cloudresourcemanager.googleapis.com`, and did not compare history with the current policy.
- **Revision 11 reads more and compares:**
  - every `SetIamPolicy`/`SetIAMPolicy` event in the Admin Activity log from any service, oldest first, with the service and project/account scope;
  - a limit of 1,000; reaching it is reported as incomplete;
  - **criterion U-g:** each current privileged role is reconciled with its last logged change:
    - **OK:** last change ADD;
    - **PREDATES:** no change in 400 days;
    - **MISMATCH:** the role is held now but its last logged change is REMOVE, or the reverse. A mismatch is NOT MET.
- **Hypotheses (unverified until you run it):**
  - **H1. Restored through the console invitation flow.** **[Docs]** For a project without an organisation, Owner must be granted in the console. If U1's Owner role was restored that way, the change may not appear as a project `SetIamPolicy` delta. How that is logged is not documented.
  - **H2. Restored by a service revision 10 filtered out.** Revision 11's wider filter would show it.
  - **H3. U2 created LIVE.** Project creators are granted Owner automatically **[Docs]**, and U2's change was made on the same day Firebase was provisioned. You confirm which account created the project.
- **If the MISMATCH remains,** run the private B2 command below. It lists every Admin Activity entry since 2026-11-06 so you can see what restored the role.

### 4. What project-wide Token Creator reaches
- **Reach.** Each Admin SDK account can mint access/ID tokens and sign as **every** service account in its project, now and in future:
  - **STG:** this plan's `github-stg-hosting`, `github-stg-rules` and `github-stg-verify` (Hosting deploy, staging rules publish, verify).
  - **SEC:** the existing `github-security-deployer` (SEC Hosting) and the planned `github-sec-rules` and `github-sec-verify`.
  - **LIVE:** every LIVE service account. The verifier lists them as escalation targets (T9). Any other account with Editor/Owner-level roles, for example a Compute or App Engine default account, would be an escalation and is NOT MET.
  - Anyone using that path bypasses GitHub environment approvals and the WIF conditions.
- **Who can use it today:**
  - user-managed key holders: none (0 keys);
  - principals able to act as it: the project's owners/admins, who already control the project;
  - workloads running as it: T10 checks Cloud Run and Cloud Functions, only where those APIs are already enabled;
  - Firebase's own backends: trusted by design and not inspectable.
  - **So today it adds no reach beyond the project's owners.**
- **It becomes a live path if:**
  - a key is created for it;
  - a workload runs as it;
  - a principal with key-creation or actAs rights but less than owner is added. Editor and Writer have keys/actAs capability, which is why they are flagged.
- **Cross-environment:**
  - no direct roles across projects (T7);
  - the same human (U1) owns all three projects, which is inherent;
  - a future key stored as a GitHub secret would bridge environments (see §17).
  - U2 holds roles in LIVE only.
- **Firebase data roles.** `firebaseauth.admin` and `firebasedatabase.admin` give full Auth and Realtime Database access. In LIVE that is production user data. They are data-plane powers, not an IAM escalation path.

### 5. Recommendation: keep or narrow the default grants
**Option A (recommended now): keep Firebase's defaults** and decide acceptance per id on the criteria. Add detection to the planned monitor (separate approval), which fails on any of:
- a user-managed key on a `firebase-adminsdk-` account;
- a new principal able to act as it;
- a role outside the provisioned set;
- a Run or Functions workload running as it.

Nothing changes in the cloud.

**Option B (later, separate decision, STG first): narrow Token Creator.**
- Replace the project-level grant with Token Creator on the Admin SDK account **itself**. That keeps self-signing, for example `createCustomToken` when the SDK runs as this account, and removes the path to the `github-*` accounts.
- **Expected app impact: none.**
  - The app runs in the browser with the client SDK.
  - Recap e-mails use Apps Script.
  - No Cloud Functions are deployed.
  - Undocumented Firebase features that rely on the project-wide grant are **[Unverified]**.
- **Risks:**
  - Firebase may re-add the grant when it re-provisions; SEC's grants are from 2026-12-06. Option A's detection is still needed.
  - Firebase support may require the default.
- **Try it in STG only**, then smoke-test the console Auth user list, Realtime Database console and rules, and Hosting deploy. LIVE only with explicit approval.

Removing `firebaseauth.admin`/`firebasedatabase.admin` is **not** recommended: they are Firebase-managed and needed for any Admin SDK use.

### 6. Owner commands
**A. Paste OK**, from the checked-out reviewed commit:
```
bash proposals/infra/inspect/owner_checks.sh <SHA>
python3 proposals/infra/inspect/verify_findings.py --audit
for r in roles/admin roles/owner roles/writer roles/editor; do gcloud iam roles describe "$r" --format=json | python3 -c '
import json,sys; d=json.load(sys.stdin); p=set(d.get("includedPermissions",[]))
k=["resourcemanager.projects.setIamPolicy","iam.serviceAccounts.setIamPolicy","iam.serviceAccounts.actAs","iam.serviceAccounts.getAccessToken","iam.serviceAccountKeys.create"]
print(sys.argv[1], d.get("stage"), len(p), "permissions;", ", ".join("%s=%s" % (x, "yes" if x in p else "no") for x in k))' "$r"; done
```
- Expect O2/O3 to show the **new** privileged-users id; the verifier marks it NEW.
- The role loop prints only public role metadata.

**B. Private, never paste:**
1. Firebase console → Project settings → **Users and permissions** (LIVE): who U1 and U2 are, and which roles the console shows. IAM page for `darts-scorer-c9db4`, filter **Role: Admin** and **Role: Owner**.
2. Every Admin Activity entry in LIVE since U2's change (e-mail addresses shown):
   ```
   gcloud logging read 'logName="projects/darts-scorer-c9db4/logs/cloudaudit.googleapis.com%2Factivity" AND timestamp>="2026-11-06T00:00:00Z"' \
     --project=darts-scorer-c9db4 --limit=300 --order=asc \
     --format='table(timestamp, protoPayload.serviceName, protoPayload.methodName, protoPayload.authenticationInfo.principalEmail)'
   ```
   Clear the screen afterwards: `clear && printf '\033[3J'`.
3. 2-Step Verification for both accounts (myaccount.google.com → Security).

**Manual confirmations (you only), one sanitized line each in issue #10:**
- **T3c:** do the grant dates (STG 12-02, SEC 12-06, LIVE 11-06) match when Firebase or Realtime Database was set up, and what was done in SEC on 12-06?
- **T8:** does each Admin SDK account match its Firebase console Service accounts page?
- **H3/U-d:** is U2 your own account (e.g. the one that created LIVE) or a named person, and is its Owner role still needed?
- **U-g/B2:** what restored U1's Owner role after 11-06?
- **U-e:** is 2SV on for both accounts?
- **Option A or B** for the Token Creator grants. B is a separate change needing its own approval.
- **Per id:** accept with a reason (`ACCEPT_BINDINGS`), or leave it blocking.

## 28. Revision 12: the remaining LIVE ownership question (proposal; nothing is accepted for you)
**Owner-reported from revision 11 ([Owner]):** clean checkout; DATA complete.
- STG `4e536c0332cf`, SEC `c9c55a8da437` and LIVE `9ab5540199f4`: all automated data criteria MET.
  - Each Admin SDK account has 0 keys and Google-managed grant provenance.
  - No direct cross-environment permissions were found.
- `4863c61ea10d`: NOT FOUND, as expected.
- The new LIVE privileged-users finding `31dec0e455ef` is **NOT ELIGIBLE**. The only failing data criterion is **U-g**: U1 holds Admin and Owner and U2 holds Owner, but the log shows U2 removing U1's Owner on 2026-11-06 and nothing restoring it.

### 1. Is the reconciliation itself wrong? (checked; fixed where it could be)
| Possible misreading | Revision 11 | Revision 12 |
|---|---|---|
| member text differs in case, or carries `deleted:` / `?uid=` | exact match: a re-grant in a different case was missed | case-insensitive match without those parts |
| policy delta stored under `metadata` instead of `serviceData` | only `serviceData` read | both read |
| entry records the full resulting policy (response / request.policy) but no delta | ignored | used as evidence (PRESENT/ABSENT) |
| two entries at the same timestamp disagree | order arbitrary | AMBIGUOUS → MISMATCH (NOT MET) |
| a role appears in more than one binding | n/a in revision 11 | members unioned per role |
| a change made by a method other than SetIamPolicy | not searched | searched by the new diagnostic (below) |

None of these fixes loosens U-g: evidence must still exist **in the log** and match the current policy.

### 2. "3 actAs user" on LIVE: three users, or duplicate bindings?
- The capability lines counted **bindings**, not principals.
- U1 holds Owner and Admin, and U2 holds Owner: that is 2 users with 3 bindings.
- U-a ("exactly two users") already counted distinct users and was MET.
- The lines now count distinct principals and show the binding count when it differs, for example `2 actAs user (3 bindings)`.

### 3. The diagnostic: `inspect/ownership_history.py` (read-only, paste OK)
- **What it reads:** every LIVE Admin Activity **and** System Event entry since 2026-11-01, oldest first, with no method filter.
- **Which entries it shows:** any entry that names U1 or U2 anywhere, mentions Owner or Admin, or has an IAM-, membership- or invitation-like method name. An ownership invitation and its acceptance would appear here **if Google logs them**; how that is logged is undocumented.
- **What it prints per entry:** time, log, service, method, actor label, deltas, and the full policy where one is recorded (`after: U1 owner=yes`).
- **Asset Inventory history:** read only if `cloudasset.googleapis.com` is **already** enabled. It keeps 35 days, so it covers 2026-11-06 only until about 2026-12-11. Enabling that API is a change and needs your separate approval; this tool never enables it.
- **Result:** ends with EXPLAINED / UNEXPLAINED / NO EVIDENCE per role of U1 and U2.

### 4. If U1's Owner role is still unexplained
**Hypotheses:**
- **H1:** Owner was restored by accepting a console ownership invitation. Projects without an organisation must grant Owner in the console **[Docs]**. The acceptance may not be logged as a policy change.
- **H2:** U2 created LIVE (the creator gets Owner automatically **[Docs]**) and changed U1's roles on the day Firebase was set up.

**U-g stays NOT MET**, and the verifier will keep reporting `31dec0e455ef` as NOT ELIGIBLE. The choices are yours:
- (a) leave it blocking;
- (b) approve enabling the Cloud Asset API (read-only data, but an infrastructure change) before about 2026-12-11 to see the policy history around 2026-11-06;
- (c) explicitly accept the finding with a recorded reason, despite the gap.

I recommend (a) or (b), not (c).

**Option A** for the Token Creator grants remains the proposal, subject to your final approval and confirmations.

### 5. Step by step for you
1. **Get the reviewed code.** In Cloud Shell, run the two checkout lines from the issue comment. The second must print `CLEAN`.
2. **Run three commands and paste their output into issue #10:**
   ```
   bash proposals/infra/inspect/owner_checks.sh <SHA>
   python3 proposals/infra/inspect/verify_findings.py --audit
   python3 proposals/infra/inspect/ownership_history.py
   ```
3. **Look at the last lines of `ownership_history.py`.** If `U1 (you) roles/owner` says EXPLAINED, the entry above it shows how. If it says UNEXPLAINED or NO EVIDENCE, tell me which of (a), (b) or (c) you choose.
4. **Firebase console check** (private, don't paste):
   - Open console.firebase.google.com → **darts-scorer-c9db4** → ⚙ **Project settings**.
   - **Users and permissions:** confirm you recognise both accounts. Is U2 your own second account? Is it the one that created the project?
   - **Service accounts:** note the `firebase-adminsdk-…` address and check it matches the Admin SDK account. Do this in STG and SEC too. Do **not** click "Generate new private key".
5. **2-Step Verification** (private): at myaccount.google.com → **Security**, check it is on, once signed in as each account.
6. **Dates** (private): do 2026-12-02 (STG), 2026-12-06 (SEC) and 2026-11-06 (LIVE) match when you set up Firebase or the Realtime Database there? What did you set up in SEC on 2026-12-06?
7. **Post one line per item in issue #10.** No e-mail addresses. Example: "U2 = my second Google account, created LIVE, Owner still needed; 2SV on for both; dates match setup."
8. **Decide each id yourself:**
   - accept `4e536c0332cf`, `c9c55a8da437` and `9ab5540199f4` with `ACCEPT_BINDINGS="…"` only after steps 4–6;
   - for `31dec0e455ef`, choose (a), (b) or (c) as above.

## 29. Revision 13: ownership invitations and acceptances (proposal; nothing is accepted for you)
**Owner-reported from revision 12 ([Owner]):** clean checkout; DATA complete; nothing changed. The LIVE Admin Activity log on 2026-11-06 shows:

| Time | Event | Actor | Named |
|---|---|---|---|
| 03:31:48 | CreateProject | U2 | |
| 08:57:46 | InsertProjectOwnershipInviteForPantheon + InsertProjectOwnershipInvite | U2 | U1, U2 |
| 08:58:13 | AcceptProjectOwnership | U1 | |
| 09:02:03 | SetIamPolicy: ADD Admin to U1, REMOVE Owner from U1 | U2 | |
| 09:06:31 | CheckInvitationRequired | U2 | |
| 09:06:48 | InsertProjectOwnershipInvite | U2 | U1, U2 |
| 09:06:49 | AcceptProjectOwnership | U1 | |

The current policy is U1 Owner + Admin and U2 Owner. Revision 12 still said UNEXPLAINED because it did not treat an acceptance as evidence.

### 1. What these events are
- **[Docs]** Owner on a project without an organisation must be granted in the console. The invitee must accept, and is only then added as Owner.
- **[Docs, CIS GCP benchmark]** The recommended alert filter for ownership changes matches Resource Manager entries containing `ProjectOwnership` or `projectOwnerInvitee`, plus `roles/owner` ADD/REMOVE policy deltas. It notes that this covers invitations sent, accepted or rejected.
- **Not documented:** Google does not document the exact field layout of these entries. So the parser is strict and fails closed, and `ownership_history.py --structure` prints the actual layout (key paths and value classes only, no values) so the rules can be confirmed against your real entries.
- **Reading of the sequence [Inference]:**
  - U2 created LIVE and was automatically Owner.
  - U2 invited U1 as Owner, and U1 accepted.
  - Four minutes later U2 swapped U1's Owner for Admin.
  - U2 then invited U1 as Owner again, and U1 accepted a second later.
  - That explains U1 holding both roles today.

### 2. Strict reconciliation (`verify_findings.ownership_evidence`, used by both tools)
An acceptance counts as evidence **ACCEPT** (Owner held from then on) only if:
- the method is exactly `AcceptProjectOwnership`;
- it succeeded (no non-zero `status.code`, not ERROR severity);
- it is for **this** project (resource label or resource name);
- the actor is the invitee; if the entry has an invitee field, it must agree;
- it comes **strictly after** a successful `InsertProjectOwnershipInvite*` for this project that names **exactly one** invitee (a field whose key contains `invitee`), equal to that principal;
- that invite was not cancelled in between (an ownership method containing Delete/Revoke/Cancel/Reject/Decline).

**How invites are consumed:** one acceptance consumes every earlier pending invite of that principal, because the console logs the same invitation twice (`…ForPantheon` and plain). A **later acceptance needs a new invite**. Without this rule, the second acceptance would have been matched to the leftover duplicate from 08:57.

**What fails closed:**
- These never count: failed entries, entries for another project, and acceptances by someone else.
- These count as evidence "?", which makes the result **AMBIGUOUS → U-g NOT MET**:
  - an acceptance without a fresh matching invite;
  - an invite with zero or several identifiable invitees;
  - an invitee field that disagrees with the actor;
  - any other ownership method naming the principal.
- A later REMOVE/ABSENT still overrides an acceptance.
- `CheckInvitationRequired`, `Get*` and `List*` carry no state.
- The verifier's audit filter now also includes `ProjectOwnership` methods.

U-g is not weakened. It passes only when the last evidence for each current privileged role is unambiguous and matches the current policy. If the real entries do not identify the invitee as above, U1's Owner stays UNEXPLAINED. Your `--structure` output will then show what to adjust in a later revision.

### 3. Least privilege: U1 holds Owner and Admin (recommendations only; no change)
- Owner (legacy) and Admin are both owner-level basic roles: each can set the project's IAM policy, and so grant itself anything. **Holding both adds no meaningful capability, only another binding to review.** The command below shows the exact permission difference.
- The sequence suggests the Admin grant was a step U2 took before re-inviting U1 as Owner. So Admin is probably a leftover; you confirm the intent.
- **Recommendation 1:** keep **one** owner-level role for U1. Keep Owner if you manage Firebase through the console, which shows and expects Owner. The alternative is Admin, which supports IAM Conditions. Removing the other is a separate change for later, with its own approval.
- **Recommendation 2:** keep a second owner-level account only if it is yours and needed, for example as a recovery account. Never remove owner-level access from both. Make the change from the account that keeps it, and only after confirming the other still works.
- **Recommendation 3:** STG and SEC need no change for this. U1 is Owner there, and U2 has no role.
- Any role change also changes the privileged-users finding id, which then needs a fresh review.

### 4. Owner commands
**A. Paste OK:**
```
bash proposals/infra/inspect/owner_checks.sh <SHA>
python3 proposals/infra/inspect/verify_findings.py --audit
python3 proposals/infra/inspect/ownership_history.py --structure
for r in owner admin; do gcloud iam roles describe roles/$r --format='value(includedPermissions)' | tr ';' '\n' | sort -u > /tmp/role-$r.txt; done
echo "Owner-only permissions: $(comm -23 /tmp/role-owner.txt /tmp/role-admin.txt | wc -l)"; echo "Admin-only permissions: $(comm -13 /tmp/role-owner.txt /tmp/role-admin.txt | wc -l)"
comm -13 /tmp/role-owner.txt /tmp/role-admin.txt | head -20
```
The role commands print only Google's public role metadata.

**Expected:**
- `ownership_history.py`: `U1 (you) roles/owner: … EXPLAINED (last evidence ACCEPT 2026-11-06T09:06:49…)`.
- `verify_findings.py`: `[MET] U-g` for the privileged-users finding (`31dec0e455ef`, unless a binding changed), which then shows only OWNER items.
- If instead it shows `ambiguous` or REMOVE, paste the `--structure` section.

## 30. Revision 14 (revision 13 rejected): root causes and corrections (proposal; nothing is accepted for you)
**Owner-reported from revision 13 ([Owner], commit 4f41a9b):**
- Owner checks: O1 PASS; O2 UNVERIFIED; O3 FAIL (exit 2); O4 PASS; O6 PASS; O5 not run.
- Diagnostics: DATA complete; nothing accepted or changed.
- **Regressions:**
  - T3b failed in STG, SEC and LIVE.
  - U-g still NOT MET: "invite with 0 identifiable invitees", "acceptance without an earlier successful invite", and mismatches for U1 (09:06:49) and U2 (09:06:48).
- The structure dump showed the invitee in `protoPayload.request.member`.

### Root causes
1. **T3b regression (introduced in revision 12).**
   - Revision 12 began using the full policy that a `SetIamPolicy` entry records (its response) as evidence. It folded that evidence into the same "last evidence" as real changes, together with **the actor of that entry**.
   - Every later policy change in a project therefore became the "last grant" of the Admin SDK roles, attributed to whoever changed something else. For example, in LIVE that was U2's 09:02 change to U1's roles.
   - T3b then saw "last evidence PRESENT by a human" and failed. No test covered T3b with later policy changes.
2. **Invitee not recognised (revision 13).**
   - The parser only read fields whose key contains `invitee`, inferred from the CIS benchmark filter. Your real entries use `request.member`.
   - Both invites were therefore unusable, and both acceptances had no matching invite, so they became "?".
3. **U2 blamed (revision 13).** "Named" principals were taken from the **whole** entry, including `authenticationInfo` (the actor). An ambiguous invitation sent by U2 was therefore attributed to U2's own Owner role.
4. **Timestamp order.** Entries were sorted as text. RFC 3339 fractions of different lengths sort wrongly as text: `…48.5Z` sorts after `…48.50001Z`.

### Corrections (`verify_findings.py`; `ownership_history.py` now uses the same model)
- **Changes vs observations** (`role_history`):
  - **Changes** are ADD/REMOVE deltas and ACCEPT (a strictly matched ownership acceptance).
  - **Observations** are the PRESENT/ABSENT state of a policy recorded with an entry.
  - **Provenance comes only from changes.** An observation never attributes a grant to the actor of the entry that recorded it.
  - Each observation must agree with the state the changes imply. A disagreement (an unlogged removal or re-grant) is a problem, and it stays a problem even if the state later matches again.
- **T3b** (`provenance`) is MET only if:
  - the last **change** for each role is an ADD by a Google-managed service agent;
  - the implied state is "held";
  - there is no problem.

  It prints how many later recorded policies were consistent. A real removal and re-grant by a person fails; a re-grant by the Google agent passes.
- **U-g** uses the same model. A role is OK only if its last change, or an unchanged recorded state, matches the current policy with no problem.
- **Invitations:**
  - The invitee is `request.member` (with or without `user:`), plus any field whose key contains `invitee`. All of these must agree on exactly one user.
  - The actor who sends an invite is never the invitee.
  - An unusable invite carries no state for anyone; it is only noted.
  - Unknown ownership methods mark only principals named in the request/response, never the actor.
  - A cancellation without an identifiable invitee clears all pending invites (fail closed).
  - Acceptance rules are unchanged: successful, this project, by the invitee, strictly after an unconsumed successful invite, and an invitation alone never counts.
- **Exact time.** Events are ordered by (UTC seconds, nanoseconds) parsed from the timestamp, and outputs print the full timestamp.
  - Entries without a valid timestamp make DATA incomplete (exit 2).
  - At the same instant, opposite changes, changes by different actors, or an ambiguous ownership event are a problem. No order is invented.

### Finding ids
- **Token Creator ids** `4e536c0332cf` (STG), `c9c55a8da437` (SEC) and `9ab5540199f4` (LIVE) are fingerprints of (project, scope, role, member, condition). They have not changed since revision 9.
- **The privileged-users id** is a fingerprint of every (user, privileged role, condition) row.
  - Revision 11 made `roles/admin` and `roles/writer` privileged, which added the row (U1, `roles/admin`). So `4863c61ea10d` became `31dec0e455ef`.
  - The verifier now recomputes the id of the **current** policy under the revision-10 rule:
    - if that reproduces `4863c61ea10d`, it prints **EXPECTED fingerprint change (rule change only; same users, nothing missing)**;
    - otherwise it prints **NOT reproduced**, meaning the users or roles themselves changed and need review.
  - Which line appears is confirmed by your run.

### O3 exit 2: investigated
- **Code path:** `darts_infra.py plan` builds the same inventory as `inspect`. If any **required UNVERIFIED** row exists, it prints `BLOCKED: N required inspection(s) …` and returns 2 before planning.
- Each unaccepted relevance finding is such a row. With four unaccepted findings, exit 2 is the gate working as designed, not a fault.
- `owner_checks.sh` now says this in the summary: `blocked by design (exit 2): K unaccepted finding(s): <ids>; other unverified items: M`. If M > 0, something besides the findings is blocking and needs review.
- O3 will pass only when no required item is unverified and the counts are STG 14 / SEC 6 / LIVE 0, which requires your explicit decisions on the findings.

### Owner commands (paste OK), after the clean checkout
```
bash proposals/infra/inspect/owner_checks.sh <SHA>
python3 proposals/infra/inspect/verify_findings.py --audit
python3 proposals/infra/inspect/ownership_history.py --structure
```

**Expected if the real logs match the observed sequence:**
- The Token Creator findings show `[MET] T3b`, with "ADD … by Google agent gcp-sa-firebase; N later recorded policies consistent".
- `31dec0e455ef` shows `[MET] U-g`, and `U1 (you) roles/owner: … EXPLAINED (last change ACCEPT 2026-11-06T09:06:49…)`.
- The id section says `previous id 4863c61ea10d: EXPECTED fingerprint change`.
- O3 says `blocked by design (exit 2): 4 unaccepted finding(s) … other unverified items: 0`.

**If anything else appears:** paste the relevant lines; they contain labels only.

## 31. Revision 15: permissions whose API the plan itself enables (proposal; nothing applied)
**Owner-reported from revision 14 final checks ([Owner]):**
- O1 PASS; O2 PASS (all four findings accepted, nothing unverified; acceptance in issue #10 comment 7491895192); O3 FAIL (exit 1); O4 PASS; O6 PASS; O5 not run.
- O3 planned enabling `iam.googleapis.com`, `iamcredentials.googleapis.com` and `sts.googleapis.com` in STG. It then stopped on `iam.workloadIdentityPools.list/get` and `iam.workloadIdentityPoolProviders.list/get`. Each was reported as "SUPPORTED (field omitted = API default), apiDisabled".

### Cause (confirmed in the code and reproduced)
- **Read-only plan vs order of steps.** The plan prints the API enablements but does not perform them. So when it reads `list-testable-permissions`, the IAM API in STG is still off, and Google marks that API's permissions `apiDisabled: true`.
  - The read-only verifier role `dartsReadOnlyVerifier` contains the four workload identity permissions, so its check failed.
  - Revision 8 made `apiDisabled` not usable (fail closed), so `plan` STOPped with exit 1 (`SystemExit` message) before reaching the role.
  - SEC was not affected: its IAM API is already enabled.
- **Apply had a related weakness.** It enables the APIs and immediately reads the list once. Enablement takes time to propagate, so a valid run could stop. Worse, without the revision-8 rule it could have created a role from a stale read.
- **Not a genuine lack of support.** The level is SUPPORTED (an omitted field means the API default), and the only obstacle is the disabled API.

### Correction
**Plan (read-only):** `plan_permission_status` is used only by `plan`. A permission is **DEFERRED** only if **all** of these hold:
- it has exactly one well-formed entry with support level SUPPORTED or TESTING, and is not `onlyInPredefinedRoles`;
- its **only** obstacle is `apiDisabled: true`;
- its API, from an explicit, reviewed prefix table (`PERM_API_PREFIX`: `iam.` → `iam.googleapis.com`, …), is **not enabled now**;
- **this plan** enables that API in this project.

Everything else STOPs as before, with no substitution:
- NOT_SUPPORTED, TESTING-unknown levels, predefined-only, malformed, duplicate or absent entries;
- a permission whose API is unknown;
- `apiDisabled` for an API that is **already enabled** (a contradiction);
- `apiDisabled` for an API this plan does **not** enable.

**How deferral is reported:**
- Each deferred permission is a `DEFERRED` row in the plan output.
- The plan ends with "Deferred validation: N permission(s) … apply re-checks them … and STOPs before creating the role unless all are usable".
- O3 adds "; N permission(s) DEFERRED to apply-time revalidation".

**Apply (separately authorized I2):**
- The APIs are enabled first, as before.
- Then, **before each custom role is created**, every permission of the role must be **strictly** usable. There is no deferral at apply time.
- If the only obstacles are `apiDisabled`, apply re-reads the list up to `DARTS_REVALIDATE_TRIES` times (default 10), waiting `DARTS_REVALIDATE_WAIT_S` seconds between reads (default 30), to allow for propagation.
- If any permission is still not usable, apply STOPs **before the role is created**. The enabled APIs are recorded in the manifest and stay enabled (rollback leaves APIs enabled). The run can be resumed, which re-checks again, or rolled back.
- A genuinely unsupported permission STOPs at once, without waiting.
- No predefined role is ever substituted. Tests assert that only this plan's custom roles and `roles/iam.workloadIdentityUser` are ever granted.

**Unchanged:**
- The four accepted fingerprints (`4e536c0332cf`, `c9c55a8da437`, `9ab5540199f4`, `31dec0e455ef`) and the gate. The findings check still runs **before** any planning: with an unaccepted finding, plan is BLOCKED (exit 2) and nothing is deferred.
- O4 (the Hosting permissions in STG, which are not in the IAM API).
- All masking.

### Expected plan (verified against the real-shaped mock)
**STG 14:**
- 3 API enablements (`iam`, `iamcredentials`, `sts`);
- 2 custom roles (`dartsReadOnlyVerifier`, `dartsHostingDeployer`);
- 1 pool and 1 provider;
- 2 service accounts (`github-stg-hosting`, `github-stg-verify`), each with 1 project binding;
- 3 workload identity bindings.

**SEC 6:** 1 role, 1 pool, 1 provider, 1 service account, 1 binding and 1 workload identity binding.

**LIVE 0.**

**Deferred:** 4 permissions, all in STG `dartsReadOnlyVerifier`.

### Owner commands (paste OK; read-only)
```
cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
test "$(git rev-parse HEAD)" = <SHA> && test -z "$(git status --porcelain --untracked-files=all)" && echo CLEAN || echo STOP
ACCEPT_BINDINGS="4e536c0332cf c9c55a8da437 9ab5540199f4 31dec0e455ef" bash proposals/infra/inspect/owner_checks.sh <SHA>
```

**Expected:**
- O1, O2, O4 and O6 PASS.
- **O3 PASS: "STG 14, SEC 6, LIVE 0 (nothing changed); 4 permission(s) DEFERRED to apply-time revalidation"**.
- OVERALL PASS. The log lists the four DEFERRED rows.

**Any other O3 result:** paste the O3 line and the plan's STOP or DEFERRED lines from the log. I2 stays separately authorized; during I2, a STOP "after revalidation" means do not substitute; report it.

## 32. Revision 16: O5 shallow reads failed (proposal; nothing changed)
**Owner-reported ([Owner]):** revision 15 owner checks OVERALL PASS (issue #10 comment 7493238942).

**O5, separately authorized and run staging-only:**
- **Worked:** staging project creation time OK; staging Auth accounts OK (34); I-A 0.
- **Failed:** `/users`, `/games` and `/cams` key reads were all UNVERIFIED ("firebase database:get … failed, exit 2"), so I-B was UNVERIFIED. VERDICT UNVERIFIED, exit 2.
- Production was not read.

### Review of the failing step
**Command:** `firebase database:get /<path> --shallow --project darts-scorer-staging --instance darts-scorer-staging-default-rtdb`.
- **Project and instance:** correct as far as the repository shows. Every staging build of the app uses `darts-scorer-staging-default-rtdb.firebaseio.com`, which is the default-instance name in `us-central1`. The diagnosis below confirms it from Google's instance list.
- **Arguments:** `--shallow`, `--project` and `--instance` are the documented `database:get` options. All three paths failed the same way, which points to something common to every call (login, CLI or network), not to a path.
- **Failure reporting (a real defect):** `sh()` discarded stderr and reported only the exit code. The Firebase CLI exits with the same code for almost every error, so the cause was invisible.
  - A missing CLI would have raised an exception instead of UNVERIFIED (fail-closed, but undiagnosable).
  - The two other reads (project creation time, Auth) use gcloud and the gcloud token, so they say nothing about the Firebase CLI's own login.
- **Most likely cause [Inference, unverified]:** the Firebase CLI in Cloud Shell has its **own** login (`firebase login`), separate from gcloud's. Nothing in this plan has logged it in, and the CLI fails with "Failed to authenticate…".
- **Other possibilities:**
  - an old CLI version or an option mismatch;
  - a permission or instance error;
  - a network error.
- **The failure was handled correctly:** it was reported as UNVERIFIED, never as empty data.

### Correction (`inspect/staging_isolation.py`)
**Classified, masked failures.** A failing command now reports `exit N, CLASS: <one masked error line>`.
- **Classes:** CLI_AUTH, PERMISSION, NOT_FOUND, CLI_USAGE, NETWORK, API_DISABLED, OTHER; plus CLI_MISSING and TIMEOUT, which are now UNVERIFIED rather than an exception.
- **Masking:** e-mail addresses, access/ID tokens, long secrets and URL query strings are removed.
- The output of a failed command is never parsed or shown.
- Counts-only output, the verdicts and the exit codes are unchanged. A failed read is still UNVERIFIED (never empty); a successful `null` read is still 0 keys.

**`--diagnose`** (read-only, staging only; it cannot be combined with `--compare-production`) runs, in order:
1. Firebase CLI presence and version.
2. Firebase CLI login state, as a **count** of accounts only.
3. Whether gcloud has an account and can produce an access token. The token is not shown.
4. The staging Realtime Database instances from the management API (`firebasedatabase.googleapis.com …/locations/-/instances`): name, type, state, location. It checks that `darts-scorer-staging-default-rtdb` exists and is ACTIVE.
5. A shallow read of `/` with the Firebase CLI. It prints exit, class and masked line, or the **shape** only: the number of top-level keys and whether `users`, `games`, `cams` exist.
6. The same shallow read via the REST API with the gcloud token (in a header, never in the URL). It prints the HTTP status and the shape only.

It ends with `DIAGNOSIS`, exit 0 if every step is OK and 2 otherwise. It never prints database keys or values, e-mail addresses or tokens, and it touches nothing in production.

### What the diagnosis decides (next revision, after your result)
| Diagnosis | Meaning | Proposed next step (each needs your approval) |
|---|---|---|
| CLI login FAIL, CLI read CLI_AUTH, REST read OK | the CLI is not logged in; gcloud credentials work | **Preferred:** revision 17 reads the three paths over REST with the gcloud token. No new credential. Same counts-only output. |
| as above, REST read FAIL (HTTP 401) | the default gcloud token is not accepted by the Realtime Database REST API (scope) | **Option:** you run `firebase login --no-localhost` once, then O5, then `firebase logout` (a temporary CLI credential, removed afterwards, like the O6 cleanup). |
| instance not found / not ACTIVE | wrong or missing instance | correct the instance (code) after you confirm it |
| PERMISSION | your account lacks database read access in staging | report; no IAM change in this plan |
| CLI_MISSING / CLI_USAGE | Cloud Shell's CLI is missing or too old | use the REST path (revision 17) |
| NETWORK / OTHER | transient or unknown | re-run once; paste the masked line |

### Owner commands (paste OK)
O5 diagnostics read staging metadata and the top-level shape only. They fall under your O5 staging-only authorization only if you confirm that.
```
cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
test "$(git rev-parse HEAD)" = <SHA> && test -z "$(git status --porcelain --untracked-files=all)" && echo CLEAN || echo STOP
python3 proposals/infra/inspect/staging_isolation.py --diagnose; echo "exit=$?"
python3 proposals/infra/inspect/staging_isolation.py; echo "exit=$?"
```
- The second command repeats O5 staging-only, now with classified reasons. Run it only if you want O5 repeated.
- **Do not** run `firebase login` unless you decide on that option.

## 33. Pre-implementation readiness and proposed I2 sequence (revision 17, documentation only)
### O5 result, staging only ([Owner], commit 836ae06)
**`--diagnose`:** every step OK; CLI and REST shallow reads OK (HTTP 200); exit 0.

**O5:**
- All five required reads were OK.
- Counts: staging Auth accounts 34; `/users` keys 34; `/games` keys 10; `/cams` keys 5.
- **I-A 0, I-B 0.** **VERDICT: NO INDICATORS FOUND**, exit 0.
- Production was not read; nothing was changed.
- Owner note: the authentication issue was resolved by the owner. The Firebase CLI and gcloud are both logged in, in Cloud Shell.

**Limitations (unchanged, §17):**
- "No indicators found" is **not proof** of isolation. These are not detectable:
  - data copied under new ids or re-keyed;
  - game or history content copied into new records;
  - accounts re-created by hand with the same e-mail;
  - copies that were later deleted;
  - anything outside Auth, `/users`, `/games` and `/cams`.
- The production comparison (`--compare-production`, I-C/I-D/I-E) was **not** run. It stays optional, with a separate approval.
- **C4 stays [Unverified] in principle.** The **D1 condition** for using the STG rules identity (I8: "O5 shows no evidence of production data in staging") **is met** by this result.

### Reconciling revision 15 checks with revision 16/17
- Revision 15 owner checks (O1–O4, O6: OVERALL PASS, issue #10 comment 7493238942) ran at `bd4265d`.
- Revisions 16 and 17 changed only `inspect/staging_isolation.py`, its tests and this document. The files I2 runs are **byte-identical** at `bd4265d`, `836ae06` and the revision-17 commit:

  | File | Blob |
  |---|---|
  | `setup/darts_infra.py` | `d6eaf99f09fb` |
  | `inspect/owner_checks.sh` | `ee3fdb57ee59` |
  | `inspect/checks_lib.py` | `b2bfa00ff35d` |

- **So the revision-15 results are still valid evidence for the I2 code.** They are, however, **point-in-time**, and O1 binds a run to one exact commit. A **re-run at the final commit, immediately before I2, in the same Cloud Shell session, is required (gate P1)**, because:
  - I2 must be run from exactly the commit that was checked;
  - the IAM state and the accepted fingerprints must still match at that moment;
  - the credential state changed after revision 15 (Firebase CLI login), and O6 checks only the GitHub CLI.
- O5 needs no re-run.

### Open items before I2
| # | Item | Status | Needed before |
|---|---|---|---|
| R1 | ChatGPT independent review of this readiness report | pending | I2 |
| R2 | Ryan's explicit written I2 authorization in issue #10 | pending | I2 |
| R3 | **Firebase CLI logout** (temporary credential from the O5 fix; I2 does not use it) | pending | I2 (recommended now) |
| R4 | Legacy Realtime Database secret counts (§21: "STG n, SEC n, LIVE n"; count only) | **not reported yet** | I6 (recommended before I2) |
| R5 | Fresh owner checks at the final commit (gate P1) | pending | I2 |
| R6 | Optional: O5 `--compare-production` | not run; optional | never required by this plan |
| R7 | Option A for the Firebase Admin SDK grants | approved with the acceptance | done |

### Credential cleanup requirements
- **Firebase CLI (R3).** In Cloud Shell:
  - run `firebase logout`, then `firebase login:list`. Expected: no authorized accounts.
  - Optionally also remove "Firebase CLI" under myaccount.google.com → Security → **Third-party apps with account access**, if it is not used elsewhere.
  - Never paste tokens or the account list.
- **Application Default Credentials (only if they were created** with `gcloud auth application-default login` during the O5 fix): `gcloud auth application-default revoke`. Then `gcloud auth application-default print-access-token >/dev/null 2>&1; echo $?` should print a non-zero exit.
- **GitHub CLI:** already removed (§20). O6 must stay PASS.
- **After each session:** `clear && printf '\033[3J'`.
- **I2 creates no keys.** `verify` fails if any `github-*` account has a user-managed key. No credential is produced by I2 for anyone to store.
- **Not covered by O6:** O6 does not check the Firebase CLI or ADC. Confirm R3 (and ADC, if used) in issue #10 by name only ("Firebase CLI: no accounts; ADC: not used / revoked").

### Proposed I2 execution sequence (each gate is a separate explicit approval)
**G0, approvals:** R1 and R2 are recorded in issue #10. Without both, nothing below runs.

**P1, pre-flight** (Cloud Shell, one session, immediately before S1):
```
cd ~/darts-prop && git fetch origin <FINAL_SHA> && git checkout --detach <FINAL_SHA>
test "$(git rev-parse HEAD)" = <FINAL_SHA> && test -z "$(git status --porcelain --untracked-files=all)" && echo CLEAN || echo STOP
firebase login:list            # R3: expect no authorized accounts (do not paste any account names)
ACCEPT_BINDINGS="4e536c0332cf c9c55a8da437 9ab5540199f4 31dec0e455ef" bash proposals/infra/inspect/owner_checks.sh <FINAL_SHA>
```
**Continue only if:**
- CLEAN;
- OVERALL PASS;
- O3 = "STG 14, SEC 6, LIVE 0 (nothing changed); 4 permission(s) DEFERRED to apply-time revalidation";
- `gcloud config get-value account` is your own owner account (U1).

**Any other result:** stop and report. If a finding id changed, it needs a new review.

**S1, apply the base phase** (you type `APPLY` yourself):
```
python3 proposals/infra/setup/darts_infra.py apply --phase base \
  --accept-binding 4e536c0332cf --accept-binding c9c55a8da437 --accept-binding 9ab5540199f4 --accept-binding 31dec0e455ef
```
- **The tool re-runs** the full inventory and the findings gate, and refuses on any unverified item.
- **It writes the manifest first:** `~/darts-infra/runs/<RUN>/manifest.json`. Note the run id; **keep the manifest**.
- **Expected order in STG:**
  1. Enable `iam`, `iamcredentials` and `sts`.
  2. **Revalidate** before `dartsReadOnlyVerifier` is created. The **four deferred permissions** (`iam.workloadIdentityPools.list/get`, `iam.workloadIdentityPoolProviders.list/get`) must be strictly usable. Apply re-reads up to 10 × 30 s while the only obstacle is `apiDisabled`.
  3. The 2 custom roles.
  4. The pool and provider.
  5. 2 service accounts with their project bindings, then 3 workload identity bindings.
- **Then SEC:** 1 role, pool, provider, service account, binding, workload identity binding.
- **LIVE: nothing.** Every write naming production is refused.
- **Expected total:** 20 changes (14 + 6).

**If S1 STOPs:**
- **"after revalidation"** (a deferred permission is still not usable): no substitution, no role created. Wait a few minutes (API propagation), then `apply --phase base --resume <RUN> --accept-binding …` (the same four ids). It re-checks.
  - If it STOPs again with the same permission, report it. Possible decisions, each separate: a smaller verifier role without the four permissions, or a later retry. **No predefined role.**
- **Any other STOP:** paste the output; do not retry blindly. Choose `--resume` after the cause is fixed, or the rollback below.

**S2, verify** (read-only):
```
python3 proposals/infra/setup/darts_infra.py verify --phase base --run <RUN>
```
- **Expect `Verify result: PASS`:**
  - exact roles, pool, provider, conditions, service accounts and bindings;
  - **no** user-managed keys;
  - **no** identity with database access (rules-phase identities do not exist yet);
  - the Hosting identity has only the custom role.
- **FAIL or BLOCKED:** stop and report; rollback is an option.
- **After I2, O3 will no longer show 14/6/0**, because there is nothing left to plan. The post-I2 evidence is `verify`, not O3.

**S3, report:** paste the S1 summary lines and the S2 result into issue #10, with the run id (no e-mails). Then do the credential cleanup check above and clear the scrollback.

**Stop after S3.** I3 (environment gates), I4 (`main` PR), I5 (rejection proof), I6 (rules phase; R4 required), I7, I8, I9 and I10 are each a separate later approval (§10).

### Rollback procedures (I2)
1. **Contain first, if needed:** disable the new providers (§13). Tokens already issued expire within 10 minutes.
2. **Preview** (read-only): `python3 proposals/infra/setup/darts_infra.py rollback-plan --run <RUN>`.
3. **Roll back** (type `ROLLBACK`): `python3 proposals/infra/setup/darts_infra.py rollback --run <RUN>`.
   - It removes only what the manifest says this run created or added, and only if the live resource still carries this run's tag or the binding was absent before the run.
   - Pre-existing resources are never touched.
   - **APIs this run enabled stay enabled.** They are listed as INFO; disable them by hand only if wanted.
4. **Verify the rollback:** `verify --phase base` should now show the pre-run state. Report the result.
5. **Interrupted runs:** the manifest records every operation. `--resume` continues; `rollback` reverses the completed operations.
6. **Pool deletion:** a deleted pool or provider enters Google's soft-delete period (about 30 days). Re-creating the same name in that window needs undelete. Report it rather than improvising.

### Approval gates, summary
| Gate | Approves | By |
|---|---|---|
| G0 | readiness review | ChatGPT |
| G0 | I2 execution | Ryan (issue #10) |
| P1 | pre-flight result | Ryan runs; must be PASS |
| S1 | typing `APPLY` | Ryan, in Cloud Shell |
| S2 | verify PASS | evidence, reported |
| Rollback | typing `ROLLBACK` | Ryan, only if needed |
| I3–I10 | each later phase | Ryan, separately |

### Not authorized by this document
I2 itself, any IAM or API change, deployments, merges, workflow activation, production changes, O5 `--compare-production`.

## 34. Phase I2 closeout (revision 18, documentation only)
**Status: COMPLETE.**
- Run `20261207T211406Z-a6cb65`, from reviewed commit `3fd8d79`.
- Authorized by Ryan (G0); evidence approved by ChatGPT's independent review (all 12 acceptance criteria).

**Original failure and recovery ([Owner]):**
- **The failure:** the first `apply --phase base` stopped on one `project_binding_added` write in STG. The manifest marked that entry `failed`, with the masked error in its `detail` field.
  - The error text is kept in the manifest and was not posted.
  - **Cause [Inference, not stated in the record]:** Google IAM's propagation delay right after a service account is created.
- **The recovery:** `apply --resume 20261207T211406Z-a6cb65` (with the four accepted ids), after a verified backup of the pre-resume manifest. The retry succeeded (1 successful retry) as a **new** entry. The `failed` entry was neither overwritten nor removed (`Manifest.op` reuses only `done` entries).
- **Why the retry is safe:** `add-iam-policy-binding` is idempotent, and `verify` PASS confirms exactly one unconditional project role per service account.

**Final evidence ([Owner], 2026-12-07):**
| Item | Result |
|---|---|
| `verify --phase base --run …` | **PASS** (snapshot after recorded: True) |
| `inspect` with the four accepted ids | **0 FAIL, 0 UNVERIFIED** |
| Manifest | **20** completed operations, **1** historical failure (kept), **0** rollback records |
| Inventory diff | SEC 32 lines, STG 47 lines, **no production differences** |
| LIVE policy members naming GitHub/principal/staging/security | **0** |
| User-managed keys on the new service accounts | **0** |
| Firebase CLI | no authorized accounts |
| GitHub CLI | not logged in to any host |

**Rollback integrity (mock reproduction of the same sequence):**
- `rollback` would make 17 writes: 20 done minus 3 APIs, which stay enabled.
- It removes the once-failed binding **once**, skips the historical `failed` entry, and keeps it.
- **Cosmetic:** `rollback-plan` previews that binding twice (18 lines). A de-duplicated preview is a candidate for a later reviewed revision.
- **Retention:** keep `~/darts-infra/runs/20261207T211406Z-a6cb65/manifest.json`, its pre-resume backup and the apply/verify logs. **No rollback is planned.**

**Deferred and still open after I2 (carried forward unchanged):**
1. **Legacy Realtime Database secrets: STG 1, SEC 1, LIVE 1.** Identify who or what uses each (read-only, never *Show*). **Blocker before I6;** removal is a separate decision.
2. **Effective-access limitations:**
   - the new identities are unusable until the trusted workflows exist on `main` (I4);
   - the broad existing SEC Hosting provider;
   - Admin SDK Token Creator reach to every service account in its project (Option A);
   - project owners;
   - group membership, conditions, deny effects, org policy and Google-internal grants are not evaluated;
   - APIs enabled by I2 stay enabled.
3. **Proofs pending by design:** verifier 401/403 (I4), rejection (I5), WIF refusal for a non-trusted workflow (I7), Hosting H3–H5 on the preview channel first (I8).
4. **Candidate tool improvements** (separate review): a retry after service-account creation; a de-duplicated `rollback-plan`.

## 35. Phase I3 proposal: GitHub approval gates (revision 18; NOT authorized)
**Goal:** create the two approval gates and prove their configuration **before** any identity with database access exists (§7). This is a GitHub settings change only: no Google Cloud, Firebase, rules, workflow or production change.

### Prerequisites
- P-a: I2 complete (§34).
- P-b: ChatGPT review of this proposal, then **Ryan's explicit written I3 authorization** in issue #10.
- P-c: Ryan signed in to GitHub as **drknss89** (the only repository admin). Claude's account has no admin and **cannot** change environments.
- P-d: Firebase CLI and GitHub CLI logged out in Cloud Shell (true at I2 close).
- P-e: Inspection credential chosen (see "Temporary credential"). Nothing else is needed.

### Security boundaries
- **Settings only:**
  - new environments `sec-rules` and `stg-rules`;
  - **optionally** `stg-hosting-live` and `stg-hosting-preview` (branch policies only).
- **No changes to:**
  - existing environments (`github-pages`), rulesets, branch protection;
  - Actions settings, secrets or variables (no environment secrets or variables are added);
  - collaborators, workflows, Google Cloud, Firebase, rules, production.
- **Nothing runs:** no workflow run, deployment or push. Creating an environment triggers nothing.
- **The gates protect nothing until I6:** no service account exists for `sec-rules`/`stg-rules`, and no trusted workflow exists until I4.

### Steps (Ryan, GitHub web UI)
**1. `sec-rules`:** Repository → **Settings → Environments → New environment** → name **exactly** `sec-rules` → **Configure environment**:
- **Required reviewers:** on; add **drknss89** only.
- **Prevent self-review:** **off**. You are the only reviewer, and rules pushes come from Claude's account.
- **Wait timer:** off.
- **Allow administrators to bypass configured protection rules:** **off**.
- **Deployment branches and tags:** **Selected branches and tags** → add a **Branch** rule `security-hardening-v1`, exactly, no wildcard.
- **Environment secrets / variables:** none.
- **Save protection rules.**

**2. `stg-rules`:** identical, with the branch rule `staging/security-hardening-v1`.

**3. Optional, recommended (§19):**
- `stg-hosting-live`: branch rule `staging/live` only.
- `stg-hosting-preview`: branch rule `staging/security-hardening-v1` only.
- Both with **no** required reviewers (routine Hosting, D2), admin bypass setting left as default, no secrets.
- If skipped, they are auto-created **unprotected** at first use in I8. WIF still restricts the ref and workflow.

### Proof (C2, read-only, Cloud Shell, as drknss89)
**Temporary credential.** Choose one; both are removed afterwards.
- **(a) Recommended:** a **fine-grained personal access token**:
  - resource owner drknss89; repository access **only** `darts-scorer`; expiry **1 day**;
  - permissions **read-only**: Administration, Environments, Secrets, Variables, Dependabot secrets, Codespaces secrets, Webhooks, Pages, Deployments, Actions, plus Metadata (automatic);
  - **no write permission of any kind.**
- **(b)** `gh auth login` as drknss89 (OAuth), as in C2 before, with the §20 cleanup afterwards.

**Commands:**
```
cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
test "$(git rev-parse HEAD)" = <SHA> && test -z "$(git status --porcelain --untracked-files=all)" && echo CLEAN || echo STOP
read -rs GH_TOKEN && export GH_TOKEN     # (a) only: paste the token, nothing is shown; skip for (b)
python3 proposals/infra/github_inspect.py | tee ~/darts-i3-inspect.txt
unset GH_TOKEN                           # (a); for (b) do the §20 cleanup instead
```

**Then delete the token** (github.com → Settings → Developer settings → Fine-grained tokens → the token → Delete). Confirm `gh auth status` exits non-zero and `printenv GH_TOKEN` prints nothing. Paste only the report lines listed below. The report contains no secrets or values.

### Acceptance criteria
| # | Criterion | Evidence |
|---|---|---|
| C1 | `approval gate sec-rules` **PASS**: exactly one required-reviewers rule whose only reviewer is User 93632931 (drknss89); `can_admins_bypass == false`; custom branch policy, exactly `security-hardening-v1` | report line |
| C2 | `approval gate stg-rules` **PASS**: as C1, with `staging/security-hardening-v1` | report line |
| C3 | No environment secrets in `sec-rules`/`stg-rules` (variables checked in the UI) | report + Ryan |
| C4 | Collaborators unchanged; `drknss89-claude` (and any automation account) is **not** admin or maintain | report "collaborator …" lines |
| C5 | Ruleset 28885379 still the only one, active; `github-pages` environment unchanged | report + Claude's read-only check |
| C6 | No workflow run or deployment was created (Actions run count unchanged at 72; latest deployment 8331828850) | Claude's read-only check |
| C7 | Optional hosting environments, if created: branch policy exactly one branch each, no secrets | report lines |
| C8 | Temporary credential removed: token deleted (or §20 cleanup); `GH_TOKEN` unset; GitHub CLI not logged in; Firebase CLI no accounts | Ryan, by name only |
| C9 | The private JSON snapshot (`~/darts-github-snapshots/<time>.json`) is kept; it is the format `apply --phase rules --gate-report` reads | Ryan |

**Note on C9:** I6 needs a gate report **less than 24 hours old**, so C2 will be repeated just before I6. The I3 report proves the configuration; it is **not** the I6 input unless I6 follows within 24 hours.

**If any C1–C2 check FAILs:** correct the setting in the UI and re-run the proof.
**If GitHub does not offer required reviewers or the admin-bypass switch:** STOP. I6 must not run; the §7 owner-controlled alternative applies.

### Rollback
- **Before I6** (now): each new environment can be deleted (Settings → Environments → the environment → **Delete environment**).
  - Nothing depends on them yet: no rules service accounts, no trusted workflows, no runs.
  - Deleting an optional hosting environment is equally harmless.
- **After I6:** **never delete or rename a rules gate** while its rules identity exists. A workflow job naming a missing environment makes GitHub auto-create it **unprotected**. Containment is instead:
  - disable the WIF provider (§13);
  - reject pending runs;
  - disable the caller workflows.
- A mis-set protection is corrected in place, then C2 is re-run.

### Outstanding risks
1. **I3 proves configuration, not enforcement.** Live enforcement is proven in I5 (Ryan rejects the first rules run while no credential exists) and in I7 (a non-trusted workflow, approved on purpose, is still refused by WIF).
2. **Environment names are case-sensitive in the WIF conditions.** A typo creates a gate that no identity uses, while the real name would be auto-created unprotected later. C1/C2 check the exact names.
3. **Admin privilege.** drknss89 can always change or bypass settings as owner. Admin bypass is off for deployments, but an admin can edit the rule itself. This is inherent; GitHub records changes in the security log.
4. **Temporary credential exposure.** Read-only, repository-scoped, 1-day token (or OAuth with cleanup); never pasted or stored in files.
5. **Prevent self-review off.** A run Ryan triggers himself could be approved by Ryan. This is acceptable: he is the sole approver by design. Rules pushes are made by Claude's account, so self-review does not arise for them.
6. **Carried forward:** the legacy database secrets (blocker before I6) and the §34 effective-access limitations.

**Not authorized by this proposal:** I3 itself (needs Ryan's written authorization after review), I4–I10, the rules phase, any infrastructure, production, workflow, rules or deployment change.

## 36. Consolidated final security review (revision 19, documentation only; 2026-12-08)
**Evidence key:**
- **[I]** independently verified by Claude now (read-only API, repository content, tests);
- **[O]** owner-provided (Ryan, Cloud Shell or console);
- **[O/C]** owner evidence reviewed by ChatGPT (screenshots or API output);
- **[Code]** guaranteed by reviewed code and its tests.

Claude cannot read environment settings, the collaborator list, repository secrets, Pages settings or any Google Cloud or Firebase data (HTTP 403 for its session). Those items rest on [O]/[O/C].

**Reviewed refs:**
- `main` 9ce2bc5; `security-hardening-v1` e034d14; `staging/security-hardening-v1` d28dc1a; `staging/scoreboard-alignment` bc8be69; `staging/professional-v2` f18edd4;
- `proposal/infra-automation` 9f4946a (tools); I2 run `20261207T211406Z-a6cb65`.

### Control results
**1. Environment isolation (production / staging / security)**
| Control | Result | Evidence |
|---|---|---|
| I2 changed nothing in LIVE | **PASS** | [O] manifest diff: no production lines; LIVE members naming GitHub/principal/staging/security 0. [Code] every write naming `darts-scorer-c9db4`/`1060133831533` is refused (tested) |
| No WIF condition, pool or service account refers to production | **PASS** | [I] `CONDITIONS`/`SAS` in `darts_infra.py`. [O] `verify` PASS |
| No cross-environment roles or impersonation principals in direct IAM | **PASS** | [O] owner verification; revision-14 data criteria T7/U-a…g MET |
| No inherited policy (organization/folder) and no deny policies | **PASS** (informational) | [O] |
| Staging holds no evidence of production data (O5, staging only) | **PASS with limitations** | [O] I-A 0, I-B 0. Not proof (§17); the production comparison was not run |

**2. GitHub branch protection and deployment restrictions**
| Control | Result | Evidence |
|---|---|---|
| `main`: ruleset 28885379 active; PR required, 1 approval, code-owner review, last-push approval, stale reviews dismissed; no deletion, no force-push; **no bypass actors** | **PASS** | [I] `GET /rulesets/28885379` |
| CODEOWNERS `* @drknss89` on `main` | **PASS** | [I] |
| Non-default branches (`security-hardening-v1`, `staging/*`) protected against force-push/deletion | **FAIL** (planned I10) | [I] the ruleset targets the default branch only → **M4** |
| `sec-rules`/`stg-rules`: required reviewers; exact branch; admin bypass off; no secrets/variables | **PASS** | [O/C] |
| …reviewer list is **only** drknss89 (no second user or team) | **NOT VERIFIED** | not stated explicitly → **L5** |
| Admin bypass disabled on all five environments | **PASS** | [O/C]. **`github-pages` change is outside the I3 scope:** ratification pending (**L4**) |
| Hosting environment exact name `stg-hosting-live` (lower case) | **NOT VERIFIED** | was `stg-hosting-Live` → **L5**; must be fixed before I8 |
| Gate **enforcement** (a run actually waits; WIF refuses an untrusted workflow) | **NOT VERIFIED** (by design) | proven in I5 and I7 |
| Automation accounts cannot change settings or approve | **PASS** | [I] `drknss89-claude` write; `drknss89-chatgpt` read |

**3. GitHub Actions workflow security**
| Control | Result | Evidence |
|---|---|---|
| No workflow on `main` (no attack surface; Pages builds from the branch) | **PASS** | [I] only `.github/CODEOWNERS` |
| `sec-hosting-deploy.yml` (`security-hardening-v1`): `permissions: {}`, job-level `id-token: write` only; actions pinned to SHAs; repository-id/ref/event guards; keyless WIF; Hosting only | **PASS** | [I] code review |
| Provider behind it trusts any push to `security-hardening-v1` | **accepted limitation** | [I] → **M3** |
| `deploy-staging.yml` (on `staging/scoreboard-alignment`, `staging/professional-v2`): unpinned `@v4`/`@v0` actions, long-lived key secret `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING`, unprotected `staging` environment (manual, `staging/professional-v2` only) | **FAIL** (low) | [I] → **L1**; removal planned (D4, I9) |
| Proposed trusted workflows (I4+) | not active | [I] proposal only |
| No pending or unexpected runs | **PASS** | [I] 72 runs, 0 not completed; none since before I3 |

**4. Firebase authentication, authorization and rules**
| Control | Result | Evidence |
|---|---|---|
| Production Realtime Database rules least-privilege | **FAIL** | [I] the observed production rules (`rules/previous/production.observed.json`) let **any signed-in user read and write any `/games/$code`** → **H1**. Not re-read live by Claude |
| Hardened rules prepared (owner-scoped games, code-format validation, separate `cams`) | **prepared, not deployed** | [I] `rules/database.rules.final.json` (`security-hardening-v1`, 053a108). Emulator tests exist; **not re-run in this review** |
| Auth providers and settings (e-mail/password, Google; sign-up policy) | **NOT VERIFIED** | console only |
| Legacy Realtime Database secrets | **FAIL** (residual) | [O] STG 1 / SEC 1 / LIVE 1; Firebase requires ≥1 → **M1** |

**5. IAM and deployment credentials**
| Control | Result | Evidence |
|---|---|---|
| I2 identities exactly as planned; no user-managed keys; no database access; Hosting has the custom role only | **PASS** | [O] `verify` PASS; [O] `inspect` 0/0 |
| Four deferred permissions revalidated; no predefined role substituted | **PASS** | [O] `verify` (exact role); [Code] apply logic + tests |
| Findings `4e536c0332cf`, `c9c55a8da437`, `9ab5540199f4`, `31dec0e455ef` | **accepted residual risk** (conditions) | [O/C] comment 7517575962 |
| Owners recognised, personally controlled, 2-step verification | **PASS** | [O] |
| Admin SDK project-level Token Creator | **accepted, latent** | → **M2**; SH-1 (option B) under evaluation |
| User-managed keys on **all other** service accounts in SEC/LIVE | **NOT VERIFIED** (counts not reported) | the tools read them; owner to report counts (command below) |
| U1 holds both Owner and Admin | **low** | → **L2** |

**6. Secrets, credentials and alternative authentication**
| Control | Result | Evidence |
|---|---|---|
| No private keys, service-account JSON, GitHub/Google/Slack/Stripe tokens or legacy database secrets in any branch tip or history (26 branches) | **PASS** | [I] pattern scan (proposal folder excluded); 0 hits |
| Firebase web API keys (3 projects) and EmailJS public key in client code | **PASS** (public by design) | [I]; hardening → **L3** |
| Apps Script mailer shared key (`MAILER.key`) is published in `main` `index.html` | **FAIL** | [I] → **M5** |
| Temporary credentials removed: fine-grained token revoked, `GH_TOKEN` unset, GitHub CLI OAuth revoked and logged out, Firebase CLI no accounts, no ADC | **PASS** | [O] |
| Repository secret `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING` removed or dead | **NOT VERIFIED** | → **L1** |
| Legacy secret dependencies (Apps Script, other services) | **NOT VERIFIED** (open; blocks I6) | → **M1** |

**8. Tests and readiness**
| Control | Result | Evidence |
|---|---|---|
| Infrastructure tool suite | **PASS: 260/260** | [I] `tests/run_all.sh` at 9f4946a, re-run 2026-12-08 |
| Rules emulator tests (`security-hardening-v1`) | **NOT VERIFIED** in this review | needs the emulator; run before any rules deployment |

### Findings by severity
**Critical:** none identified.

**High**
- **H1. Production database rules are permissive.** Any signed-in user (and anyone can sign up) can read, overwrite or delete any online game under `/games/$code`. Per-user data under `/users/$uid` is correctly owner-only.
  - **Fix prepared** on `security-hardening-v1` (final rules, owner-scoped games), not deployed.
  - **Production rollout** is outside the infrastructure plan's I2–I10 scope (D-decisions keep production unchanged) and needs its own approved rollout.

**Medium**
- **M1. Legacy Realtime Database secrets** (1 per project) bypass rules and IAM. They cannot be reduced below 1, and the dependency review is open. **Blocks I6.**
- **M2. Admin SDK project-level Token Creator** reaches every service account in its project, including the GitHub Hosting identities. Accepted under Option A; SH-1 option B under evaluation (STG first).
- **M3. The existing SEC Hosting WIF provider** trusts any push to `security-hardening-v1`. Anyone with write access can deploy SEC Hosting (no database access). Unchanged by instruction; tightening is a separate decision.
- **M4. Non-default branches unprotected** (no ruleset): force-push and deletion are possible for write collaborators. The non-production ruleset is planned in I10.
- **M5. Mailer key public.** Anyone can call the Apps Script mailer with the published key. Abuse (unsolicited mail from the owner's Gmail, quota exhaustion) depends on the script's own checks, which Claude cannot see. **Recommend:** check the script for a recipient allowlist and rate limits (owner, read-only); a separate hardening proposal.

**Low**
- **L1. Obsolete `deploy-staging.yml`** on two staging branches: unpinned actions, long-lived key secret reference, unprotected `staging` environment. STG has 0 user-managed keys, so the stored key is presumably dead [Inference]. Removal planned in I9; recommend deleting the repository secret too (separate approval).
- **L2.** U1 holds both Owner and Admin (keep one).
- **L3.** Restrict the Firebase web API keys (HTTP referrers) and the EmailJS allowed origins (console checks; not verified).
- **L4.** The `github-pages` admin-bypass change was made outside the I3 scope. It tightens protection, but needs ratification.
- **L5. Unconfirmed details:** the sole-reviewer detail on both gates, and the `stg-hosting-live` casing.
- **L6. Tool operations:** no automatic retry after service-account creation; `rollback-plan` previews a retried binding twice.

### Regression risks
- **Accepted fingerprints:** any IAM change (including SH-1 or removing U1's Admin) changes them and re-blocks the gate until reviewed. Intended.
- **Firebase may re-add** the Admin SDK grants when it re-provisions. The tools report a new Google-agent ADD (T3b).
- **The `github-pages` admin-bypass setting** must be confirmed by the next Pages build (I4).
- **Hosting environment casing:** a mismatch fails closed at I8.
- **Rules rollout:** production rules changes are not part of I2–I10.

### Readiness
- **No critical findings.** The infrastructure track (I2 complete, I3 configured) is **ready to request I4 approval** once these are recorded:
  1. the sole-reviewer and `stg-hosting-live` casing confirmations (L5);
  2. ratification or reversal of the `github-pages` change (L4);
  3. optionally, the remaining NOT VERIFIED counts.
- **I6 stays blocked** by M1's dependency review.
- **H1 and M5** are application-security items for separate proposals.

### Owner commands (read-only; paste OK)
```
cd ~/darts-prop && git fetch origin <SHA> && git checkout --detach <SHA>
test "$(git rev-parse HEAD)" = <SHA> && test -z "$(git status --porcelain --untracked-files=all)" && echo CLEAN || echo STOP
# user-managed keys on every service account, per project (counts only)
for p in darts-scorer-staging darts-scorer-security darts-scorer-c9db4; do n=0; for sa in $(gcloud iam service-accounts list --project "$p" --format="value(email)"); do k=$(gcloud iam service-accounts keys list --iam-account "$sa" --managed-by=user --format="value(name)" | wc -l); n=$((n+k)); done; echo "$p: user-managed keys on all service accounts: $n"; done
```
**Private (do not paste):**
- the GitHub repository secret list (names only): does `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING` still exist?
- Apps Script: does the mailer validate recipients/rate, and does it hold a database secret? Report "yes/no".
- `stg-hosting-live` exact name, and the reviewer list of both gates.

## 37. Phase I3 reconciliation (revision 20)
**Owner decisions recorded** (comment 7520426930, relayed by ChatGPT):
- Ryan approved all seven revision-19 recommendations.
- **L4 ratified:** administrator bypass stays **disabled** on `github-pages`. Its functioning is confirmed at the I4 Pages build.

**Evidence available in the record** (issue #10), per criterion:
| # | Criterion | Evidence in the record | Status |
|---|---|---|---|
| C1/C2 | gates: required reviewers, admin bypass off, exact branch, custom policy | owner/ChatGPT statements (screenshots and API output reviewed by ChatGPT, not posted) | **MET** for reviewers present, admin bypass off and branch restrictions |
| C1/C2 detail | reviewer list is **only** drknss89 | no exact quote or screenshot in the issue; ChatGPT reported it confirmed in chat | **OPEN** (evidence not in the record) |
| C3 | no secrets/variables in the gates | owner statement 2026-12-08 | **MET** |
| C4 | automation accounts not admin/maintain | [I] `drknss89-claude` write, `drknss89-chatgpt` read | **MET** |
| C5 | ruleset unchanged; `github-pages` | [I] ruleset; L4 ratified | **MET** |
| C6 | no run or deployment | [I] 72 runs; deployment 8331828850 | **MET** |
| C7 | hosting environments: one branch each; no secrets; **exact name `stg-hosting-live`** | branch restrictions and no secrets: owner statement; lower-case name: reported confirmed in chat, not in the record | **MET except the name: OPEN** (evidence not in the record) |
| C8 | temporary credentials removed | owner statement (token revoked, `GH_TOKEN` unset, GitHub CLI revoked/logged out, Firebase CLI none) | **MET** |
| C9 | snapshot kept | not needed (I6 needs a fresh one) | n/a |

**I3 status: not closed.** Two items need **existing** evidence posted to the record; no new owner check is needed. Either is enough:
- a screenshot of each gate's *Required reviewers* list and of the Environments list showing the names (crop anything else), **or**
- the already-taken API output lines: the reviewer ids and the environment `name` fields.

**Once posted, I3 closes.**

## 38. Phase I4 proposal: trusted workflows and CI tools on `main` (revision 20; NOT authorized)
**Goal:** put the reviewed, inert-until-called automation on protected `main` (D7). The new identities from I2 stay unusable until then.

### Prerequisites
- P1: I3 closed (§37).
- P2: **Trusted rules-test lockfile (D7).** Generated with network access by Ryan in Cloud Shell, or in a reviewed CI run, at the pinned versions (rules-unit-testing 5.0.2, firebase 12.19.0, firebase-tools 15.37.0): `npm install --package-lock-only --ignore-scripts`. Its integrity hashes are reviewed. Claude cannot generate it (no network).
- P3: **The ported rules suite** (`.github/rules-tests/`: `suite.mjs` from `e034d14` with `RULES_FILE`, a new `run.test.mjs`, `package.json`), prepared by Claude **on a branch for review**.
  - It is **run once** against SEC's final rules in the emulator by Ryan in Cloud Shell, and the result posted.
  - That run is the first evidence for the D7 suite and also covers H1's R0 rules part.
- P4: ChatGPT review, then Ryan's written I4 authorization.

### Content of the PR (one PR from a feature branch to `main`; CODEOWNERS = Ryan)
| Path on `main` | Source |
|---|---|
| `.github/workflows/trusted-rules-deploy.yml`, `trusted-stg-hosting.yml`, `env-verify.yml`, `deploy-monitor.yml` | `proposals/infra/workflows/main/` |
| `.github/ci/*.py`, `rules_test.sh`, `*.json` (incl. `rules-resolutions.json`, `rules-known-states.json`, `firebase.stg.json`) | `proposals/infra/ci/` |
| `.github/rules-tests/` (+ lockfile) | P2/P3 |
| `.github/CODEOWNERS` | **unchanged** (`* @drknss89`) |

### Security boundaries
**No secrets and no keys.**
- All Google access is keyless WIF, restricted to `job_workflow_ref` = these files `@refs/heads/main`, plus environment, event and ref.
- The trusted workflows only run when **called** from the branch callers (I5/I8), which do not exist yet.

**Two workflows can start on their own after the merge (both read-only, no database access):**
- `env-verify.yml`: weekly schedule (Monday 09:17 UTC) and dispatch. It uses `stg-verify`/`sec-verify` and the verifier identities. **Expected:** PASS, and **401/403** on database rules and data (the I4 proof).
- `deploy-monitor.yml`: every 6 hours (minute 17) and dispatch; no `id-token`, no cloud credential; reads public state only.
- **Revision 22: superseded.** Both now ship **dispatch-only**; schedules need a separate activation PR **and** the owner's variable (§41.5). Nothing can start on its own after the merge.

**Not published by Pages:** the Pages build is Jekyll on `main` with no `.nojekyll`, and Jekyll excludes dot-directories by default **[Inference]**. One Pages rebuild of **unchanged** site content follows the merge. It also confirms L4 (`github-pages` admin bypass disabled) works.

**Not included:** no caller workflows on branches, no rules identities (I6), no production access, no change to existing workflows.

### Acceptance criteria
- A1: the PR diff equals the reviewed proposal files byte for byte, plus the reviewed lockfile and suite (checksums posted).
- A2: the merge goes through the ruleset (PR, code-owner approval, last-push approval); no bypass.
- A3: the Pages build after the merge succeeds; the live site is unchanged (same `index.html` hash), and nothing under `.github` is served (404).
- A4: dispatched `env-verify` PASS for SEC and STG; the verifier gets **401/403** on rules and data reads.
- A5: `deploy-monitor` runs read-only, with no failure attributable to the change.
- A6: no other workflow runs; no deployment except Pages. (Revision 22: no workflow has a schedule trigger, so no run can appear without a dispatch.)
- A7 (revision 22): `verifier_envs.py` PASS for `sec-verify` and `stg-verify` **before** the A4 dispatch (§41.6).

### Rollback
- Revert the merge with a PR on `main` (same review path). The workflows disappear; the identities become unusable again.
- **Containment without a PR:** disable the workflows (Actions → workflow → Disable) or the WIF providers (§13).
- A Pages problem rolls back with the same revert.

### Risks
- ~~A scheduled `env-verify`…~~ Revision 22: removed; no schedule exists until the two-key activation (§41.5).
- Lockfile supply chain: mitigated by the review and pinned versions, and by `npm ci` refusing an unreviewed tree.
- Pages: an unexpected build difference; A3 checks it.

## 39. Roadmap after this review (revision 20; each item separate, none authorized)
| Priority | Item | Next step |
|---|---|---|
| 1 | **H1 production rules rollout** | proposal `proposals/security/H1-PRODUCTION-RULES-ROLLOUT.md`, for review. R0 tests first |
| 2 | **M1 legacy database secret dependency review** (blocks I6) | Ryan: Apps Script and other services, "used / not used" (§36) |
| 3 | I3 close (§37) → I4 (§38) → I5 → I6 → I7 → I8 → I9 → I10 | per plan |
| 4 | **M5 mailer hardening and dependency review** | `MAILER-CHECKLIST.md` (read-only, Ryan), then a hardening proposal: server-side checks such as a recipient allowlist tied to the signed-in account, rate limits and no arbitrary HTML/recipient from the client; or a move behind authenticated calls |
| 5 | SH-1 Token Creator narrowing (option B, STG first) | proposal after I8 |
| 6 | L1 old staging workflow and key secret | I9 plus a separate owner decision to delete the repository secret |
| 7 | M3 SEC Hosting provider tightening; M4 non-production ruleset (I10) | separate decisions |
| 8 | L3 API key referrer and EmailJS origin restrictions; L6 tool retry/preview fixes; L2 keep one of U1's Owner/Admin | small separate proposals |

**Key-count check, read-only and fail-closed** (`inspect/sa_key_counts.py`):
- It lists every service account in STG, SEC and LIVE, then each account's user-managed keys.
- **Any listing error makes that project UNVERIFIED with keys UNKNOWN, never 0.** A malformed listing is also UNVERIFIED.
- Labels only: `github-*`, Firebase Admin SDK, App Engine/Compute default, "other account #n".
- Exit 0 = complete with no keys; 1 = keys present (by label); 2 = incomplete.

```
python3 proposals/infra/inspect/sa_key_counts.py; echo "exit=$?"
```

## 40. Revision 21: authorized preparation (ChatGPT comment 7521123646; nothing executed in the cloud)
**Authorized and done here:** I3 evidence documentation; read-only key-count and legacy-secret dependency instructions; H1 plan expansion (R0 only authorized); I4 content on a **review branch** with lockfile preparation. **Not authorized:** merge to `main`, deployments, production changes, IAM/secret changes, live workflow runs. **I6 stays blocked.**

### I4 review branch `infra/i4-review` (from `main` 9ce2bc5; no PR, no merge)
- **22 files copied byte-for-byte** from this branch (4 workflows from `workflows/main/`, 18 from `ci/`), checksums posted in issue #10. `CODEOWNERS` unchanged.
- **`.github/rules-tests/`:** `suite.mjs` byte-identical to `tests/rules/suite.mjs` at `e034d14` (sha256 `36fa3d5a…`); `run.test.mjs` (new entry point: `RULES_FILE` + `RULES_CLASS` ∈ {final, transitional}, anything else throws; class checks copied from `final.test.mjs`/`transitional.test.mjs` at `e034d14`; version-marker checks: one self-consistent id, readable unauthenticated only at that id, never writable, ASCII-only canonical form so the JS id equals `rules_marker.py`); `package.json` (three pinned devDependencies, no axe-core); `README.md`.
- **The JS marker id matches `rules_marker.py`** on both `e034d14` rules files (final `f10c7e3a…`, transitional `90707bf9…`).
- **Lockfile (P2):** generated by Ryan, uploaded to the review branch, then checked with `inspect/lockfile_review.py` (lockfileVersion 3; root and direct deps exactly pinned; every entry a `registry.npmjs.org` tarball with sha512 integrity; no git/file/link; install-script packages listed, not run). Its sha256 must equal Ryan's Cloud Shell value.

### I4 review-plan checks (added to §38)
- **Pages exclusion (A3 pre-check):** `main` already has `.github/CODEOWNERS` (no workflows yet). Owner check now: `curl -s -o /dev/null -w '%{http_code}\n' https://drknss89.github.io/darts-scorer/.github/CODEOWNERS` → expect **404**; repeat after the merge for `.github/ci/rules_target.py` and `.github/rules-tests/package.json`.
- **Scheduled workflows:** GitHub runs `schedule` triggers only from the **default branch**, so nothing runs from `infra/i4-review` (verified: the Actions run count stayed 72 after the push). ~~After a merge: … disable both in Actions immediately after the merge~~ **Revision 22 replaces this manual step** with a fail-closed mechanism (§41.5); `workflow_call` workflows never run on their own.


## 41. Revision 22: ChatGPT's six required corrections to revision 21 (approved by Ryan; nothing executed)
**Boundaries unchanged:** no merge to `main`, deployment, live workflow run, production change, IAM change or credential rotation/deletion. **I3 stays open** (L5 evidence). **I6 stays blocked** (legacy secret dependency review).

### 41.1 Fail-closed owner commands (item 1)
- Revision 21's commands piped test output into `tail`/`grep`, so the visible exit status could be the filter's, not the test's. **Withdrawn.**
- New runner `inspect/owner_r22.py`: runs every command **without a shell and without pipes**, writes the full output to a log, echoes summary lines only, and decides from the command's **own exit status plus a positive summary**:
  - `node --test`: exit 0 **and** exactly one `# pass N` with N > 0 **and** `# fail 0`, no `not ok`, no cancelled/todo;
  - client suites: exit 0 **and** the expected number of `TOTAL a/a PASS` lines (compat, phase2, phase3, phase6: 1; phase4: 3; phase4b: 2; phase5: 2), no `FAIL` line;
  - audits are reports: exit 0 and no failure text;
  - a missing program, a timeout or an unexpected state = **NOT VERIFIED** (exit 2), never PASS.
- Exit status: 0 PASS, 1 FAIL, 2 not verified. Owner commands end with `; echo "exit=$?"` directly after the runner, so the printed status is the runner's.
- `tests/run_all.sh` itself was fixed the same way: each suite runs once and its own exit status decides (it was run twice, once only for display).

### 41.2 Stop at the first failed test (item 2)
- The runner reads test output line by line. At the first `not ok`, `FAIL` or Python traceback it stops the **whole process group** (test client, emulator and browser), SIGTERM then SIGKILL after 15 s.
- Kept for diagnosis: the full log `W/logs/<step>.log`, the suite's own `tests/out/` (screenshots, result JSON), and the last 40 log lines printed for review. Later suites are **not run**.
- Tested: a fake suite printing `not ok` is stopped within seconds, its child process is stopped too, and the verdict is FAIL.

### 41.3 Working directories (item 3)
- No `rm -rf` anywhere. Step 0 creates one private directory: `mktemp -d "$HOME/darts-r22.XXXXXX"` (unique, mode 0700).
- The runner refuses any other directory (must be directly under `$HOME`, named `darts-r22.*`, owned by the user, mode 0700, not a symlink) and **never reuses or overwrites** a sub-directory (`r0`, `i4`, `i4-uploaded`): if one exists, start a new working directory. Nothing is deleted; Ryan can remove old working directories himself when he chooses.

### 41.4 Lockfile integrity (item 4)
`lockfile_review.py` now requires, for every package entry, **exactly one** integrity value that is a complete SHA-512 SRI string: `sha512-` + canonical standard Base64 (86 characters + `==`), decoding to **exactly 64 bytes**, re-encoding identically. Rejected (tested): prefix-only, short/long digests (32, 63, 65 bytes), sha1/sha384, upper-case prefix, missing or extra padding, URL-safe alphabet, invalid characters, whitespace, two hashes, option suffixes, non-canonical padding bits, non-strings. `inBundle: true` entries without their own `resolved`/`integrity` are accepted (they are inside the parent's verified tarball) and counted; with their own URL they are checked normally.

### 41.5 Scheduled workflows: two-key activation (item 5)
- **I4 content is dispatch-only:** `env-verify.yml` and `deploy-monitor.yml` have **no `schedule` trigger**, so after the I4 merge nothing can start on its own (no manual disabling needed).
- **Key 1, code:** a separate, reviewed activation PR adds only the `schedule:` lines (`workflows/activation/schedules.diff`; a test applies it and proves it changes nothing else). Allowed only after A4 and A7 pass.
- **Key 2, owner setting:** every job also requires `github.event_name == 'workflow_dispatch'` **or** (`schedule` **and** repository variable `DARTS_SCHEDULED_CHECKS` == exactly `enabled`). An unset variable evaluates to empty, so the job is skipped. Repository variables are managed by the owner (repository admin) [per GitHub documentation; Claude's account has write only].
- **Deactivation:** delete the variable (immediate, no PR). **Containment:** revert the activation PR.
- `verifier_envs.py` (V5) checks the variable is **absent** until activation is approved.

### 41.6 Verifier environments `sec-verify` and `stg-verify` (item 6)
**Required configuration (each):**
| # | Setting | Required | Why |
|---|---|---|---|
| V1 | Name | exactly `sec-verify` / `stg-verify`, lower case | WIF compares `assertion.environment` exactly; a job naming a missing environment makes GitHub auto-create it **unprotected** |
| V2 | Deployment branches | **Selected branches and tags** → exactly one rule: branch `main` | only trusted, ruleset-protected code on `main` can enter the environment |
| V3 | Protection rules | branch policy only: **no** required reviewers, **no** wait timer | read-only checks run unattended; a reviewer rule would hold every scheduled run |
| V4 | Environment secrets / variables | **none** | credentials come only from WIF |
| V5 | Repository variable `DARTS_SCHEDULED_CHECKS` | absent until the separately approved activation | key 2 of §41.5 |

**Credential boundary (already in place, verified by tests and I2's `verify`):**
- **WIF (I2, `darts_infra.py CONDITIONS`):** repository id **and** environment `<env>-verify` **and** ref `refs/heads/main` **and** event `workflow_dispatch`/`schedule` **and** `job_workflow_ref` = `env-verify.yml@refs/heads/main` **and** GitHub-hosted runner. Each verifier account is bound only to its own environment (`SAS`).
- **Role:** custom `dartsReadOnlyVerifier` (list/get metadata only; no `firebasedatabase.instances.get`, no data, no auth configuration). Expected 401/403 on rules and data (A4).
- **Keys:** none (user-managed keys counted by `sa_key_counts.py`).
- **Workflow (`test_workflow_steps.py` VerifierBoundary):** job permissions exactly `contents: read`, `id-token: write`; no `secrets.` and no other `vars.`; OIDC claims checked before authentication; 300 s token, no credentials file, no exported variables; no persisted git credentials; after authentication only `verify_env.py` runs.
- **Dispatch:** collaborators with write (Claude's account) can dispatch `env-verify` on `main`. That runs only the reviewed code on `main` with a read-only token; accepted, recorded here.

**Status:** the two environments were **not part of I3**; per the record they do not exist yet (new finding **N1**). Creating them is a GitHub settings change and is **not authorized**. Proposal for a separate approval (prerequisite P5 of I4): Settings → Environments → New environment → `sec-verify` → Deployment branches and tags: *Selected branches and tags* → Add rule → branch `main`; no reviewers, no wait timer, no secrets or variables; then the same for `stg-verify`; then `verifier_envs.py` must PASS (A7).

### 41.7 New findings
| Id | Severity | Finding | Proposal |
|---|---|---|---|
| N1 | medium | `sec-verify`/`stg-verify` not created in I3; a dispatch before they exist would auto-create them unprotected (the WIF condition still limits the token to `env-verify.yml` on `main`) | P5 before any `env-verify` run; A7 |
| N2 | medium | R0, P3 and lockfile generation run third-party code (npm packages, Playwright, Chromium, the emulator) in Cloud Shell, which holds Ryan's Google credentials (and a GitHub token while signed in) | owner decision: (a) accept, with the credentialed steps first, `gh auth logout` before any third-party step, `--ignore-scripts`; or (b) run them in a credential-free machine or container; or (c) a reviewed credential-free CI job (needs workflow approval) |
| N3 | low | `security-hardening-v1` has no test lockfile: R0's transitive npm dependencies resolve at run time | the runner checks the three direct versions; the trusted suite on `main` (I4) uses the reviewed lockfile |
| N4 | low | revision 21 owner commands: piped exit codes, `rm -rf`, one wrong step reference ("Step 7" for the Pages check, which was step 8) | withdrawn and replaced by §41.1–41.3 and the new steps |

### 41.8 Branches
- `infra/i4-review` at `1310b48e38b06633e71a4e92acbedf600c51e6a2` (from `91031ad`): the two workflows updated, byte-identical to `workflows/main/`; still no lockfile, no PR.
- Owner runner constants: R0 `e034d14d018d59546967451f1174e14528f357d8`, I4 `1310b48…`.


## 42. Revision 23: credential-free emulator CI (owner decision N2 = option C; proposal only)
**Authorized:** proposal preparation only (ChatGPT comment 7522629083, Ryan's decision relayed). **Not authorized:** adding the workflows to `main`, setting the activation variable, any dispatch, merges, deployments, production changes, IAM/settings/environment creation, secret rotation, live credentialed tests. **Option B** stays a fallback needing separate approval. Revision 24 correction: option B means running the tests on a **credential-free machine or container** (with `owner_r22.py` there), **not** in Cloud Shell, which holds Ryan's credentials. Cloud Shell was option (a), which was not chosen. Revision 22's source-level review is still outstanding.

### 42.1 What runs where
| Kind | Where | Credentials | Examples |
|---|---|---|---|
| **Owner read-only evidence** | Ryan, Cloud Shell / GitHub UI | Ryan's own, read-only | revision 22 steps 1–5: I3 evidence, key counts, legacy secret review, verifier environments, Pages |
| **CI tests (this section)** | GitHub-hosted runner, sandbox user | **none** | dependency preparation; R0 (rules, client suites, audits); P3 |

### 42.2 Workflows (proposed placement on `main`, each added only by a separately approved PR)
| File | Purpose |
|---|---|
| `.github/workflows/emulator-deps-prepare.yml` | resolve lockfiles and hashed Python requirements for **review**; runs no package code |
| `.github/workflows/emulator-tests.yml` | R0 then P3 from **reviewed** lockfiles; stops at the first failed test |
| `.github/ci/ci_sandbox.sh`, `ci_isolation_check.py`, `ci_targets.py`, `emulator_runner.py`, `evidence_sanitize.py`, `lockfile_review.py` | trusted tools |
| `.github/ci-tests/targets.json` | reviewed commits and versions (`r0_sha` `e034d14`, `i4_base_sha` `1310b48`, `i4_test_sha` null until the lockfile commit, `playwright` 1.59.0) |
| later PR: `.github/ci-tests/r0/package-lock.json`, `.github/ci-tests/requirements.txt` | the reviewed outputs of the prepare run |

### 42.3 Trust boundary (workflow and ref)
- **Trigger:** `workflow_dispatch` only, **no inputs**. No `push`, `pull_request`, `pull_request_target`, `schedule` or `workflow_call`, so forks and PRs can never start it.
- **Job gate (every job):** repository id **and** `github.ref == refs/heads/main` **and** event `workflow_dispatch` **and** `github.triggering_actor == drknss89` **and** repository variable `DARTS_EMULATOR_CI == enabled` (owner-managed; unset = skipped). Two keys: the reviewed file on `main` plus the owner's setting; deactivate by deleting the variable.
- **Code that runs:** the workflow and tools from `main` at `github.sha` (ruleset: PR + code-owner review), the code under test at the full SHAs in `targets.json` (changed only by reviewed PRs). No caller input reaches any command.
- **Permissions:** top level `{}`; job `contents: read` only. **No** `id-token`, no `environment`, no `secrets.`, no cloud authentication action, no deployment step. `concurrency: darts-emulator-ci` (no parallel runs).
- **Checkout:** pinned `actions/checkout@3d3c42e…` (v7.0.1), `persist-credentials: false`. The GitHub token is used only inside the checkout action, before any third-party code exists on the machine.

### 42.4 Credential isolation (fail closed)
1. `ci_sandbox.sh` (root, trusted, before any third-party code):
   - creates a **new unprivileged user `darts-test`** (no sudo; not in sudo/adm/docker/lxd/systemd-journal);
   - makes the runner's home unreadable to others (workspace, `_temp` with the event payload);
   - copies the trees under test to the sandbox (the trusted tools root-owned, read-only);
   - sinkholes the app's production and Google auth endpoints in `/etc/hosts`;
   - rejects the cloud metadata and wire-server addresses for that user.
2. `ci_isolation_check.py`, run **as darts-test with an empty environment** (`sudo -u darts-test env -i HOME PATH LANG JAVA_HOME`), **demonstrates** I1–I9:
   - I1: no other environment variables;
   - I2: not root or the runner user, no privileged groups, sudo refused;
   - I3: other users' `/proc/*/environ` and memory unreadable;
   - I4: runner home, workspace, `_temp` and event file unreachable;
   - I5: Docker socket unusable;
   - I6: no credential files;
   - I7: no git credentials, extraheader or userinfo URLs in the checkouts;
   - I8: production endpoints resolve to the sinkhole;
   - I9: metadata and wire-server unreachable.

   **Any FAIL or UNVERIFIED = exit ≠ 0 = the job stops before any dependency is installed.**
3. All third-party code (npm, Node packages, Python packages, Playwright, Chromium, the emulator) runs **only** as darts-test with that empty environment. It never sees `GITHUB_TOKEN`, `ACTIONS_RUNTIME_TOKEN` or the event payload.
4. **Before any step that holds a runtime token** (artifact upload), every darts-test process is killed and `pgrep` must find none. Evidence is read **as darts-test** with `tar` (so planted links cannot make root copy other files), then sanitized by the runner.
5. **Local demonstration (this container, not a GitHub runner):**
   - the sandbox script plus the check as darts-test gave **15/15 PASS**;
   - with the runner home made readable and an extra variable injected, the result was **FAIL, exit 1**;
   - as root, **FAIL**.

### 42.5 Dependency and lifecycle-script policy
- **npm:** `npm ci --ignore-scripts` only, from **reviewed lockfiles**. Lifecycle scripts never run. This covers R0's transitive dependencies: `security-hardening-v1` has no lockfile (N3), so the prepare run generates `r0-package-lock.json` for review.
- **Lockfile checks:** `lockfile_review.py` checks every lockfile:
  - direct versions exact: R0 = rules-unit-testing 5.0.2, firebase 12.19.0, firebase-tools 15.37.0, axe-core 4.11.0; the trusted suite has the same minus axe-core;
  - npm registry tarballs only;
  - one canonical sha512 per entry (§41.4);
  - no non-dev dependencies.
- **Python:** `pip download --only-binary=:all:` in prepare (wheels only, so no `setup.py` runs), then a reviewed `requirements.txt` with one sha256 per wheel. Install with `--require-hashes --only-binary=:all: --no-deps`.
- **Fetched at run time and not hash-pinned by us** (residual risk; sha256 recorded in the evidence; can be pinned in `targets.json` after the first reviewed run):
  - the Chromium build of the pinned Playwright version;
  - the Database emulator jar of the pinned firebase-tools.
- **Toolchain:** the preinstalled runner image's Node (≥ 20) and Java 21 (`JAVA_HOME_21_X64`). Versions are printed; older versions = NOT VERIFIED.

### 42.6 Network requirements
| Needed | For |
|---|---|
| `github.com` (checkout, before the sandbox) | code |
| `registry.npmjs.org` | npm metadata/tarballs (prepare, deps) |
| `pypi.org`, `files.pythonhosted.org` | wheels |
| Playwright's browser CDN | Chromium for the pinned Playwright |
| `storage.googleapis.com` (firebase-tools emulator downloads) [expected] | Database emulator jar |
| `www.gstatic.com`, `fonts.googleapis.com`, `fonts.gstatic.com` | the app pages load the Firebase JS SDK and fonts |
| 127.0.0.1 | emulator, test web server |

**Blocked for the job:** the app's production database, Hosting and web origins; Apps Script; EmailJS; Google auth/token endpoints (`/etc/hosts`). Metadata and wire-server are rejected for darts-test. The projects are `demo-*`, emulator only. The sinkhole is defence in depth, not proof: direct-IP or DNS-over-HTTPS traffic is not covered.

### 42.7 Evidence and artifact permissions
- **Kept:** each job uploads **sanitized text only**: logs, `summary.json`, and the prepared lockfiles and requirements (byte-identical). Pinned `actions/upload-artifact@cf430e0…` (v7.0.2), 14-day retention, error if empty.
- **Sanitizing:**
  - e-mail addresses outside example.com and web API keys are redacted;
  - **credential-like values** (GitHub/npm tokens, OAuth access tokens, JWTs, private keys) are redacted **and fail the run**, because finding one means isolation leaked;
  - screenshots and binaries are not uploaded.
- **Visibility:** the repository is **public**, so these artifacts and the job logs are readable by others [per GitHub documentation]. That is why only summaries are echoed and only sanitized text is kept. No job has `actions: write`.

### 42.8 Sequence (each step needs its own approval; gates preserved)
1. **C1:** PR adding the workflows and tools to `main` (code-owner review). Merging rebuilds Pages with unchanged content; check as in I4 A3. Nothing runs (dispatch-only, variable unset).
2. **C2:** Ryan sets `DARTS_EMULATOR_CI=enabled`. **C3:** Ryan dispatches **prepare**. **C4:** review of the three prepared files.
3. **C5:**
   - Ryan uploads the rules-test lockfile to `infra/i4-review`, giving a commit;
   - PR to `main` with `.github/ci-tests/r0/package-lock.json`, `requirements.txt`, and `i4_test_sha` = that commit.
4. **C6:** Ryan dispatches **tests**, which give R0 + P3 evidence. **C7:** Ryan deletes the variable.

**Gates kept:**
- R0 before R1 (H1);
- P3 before I4;
- P5/A7 before any `env-verify` run;
- I3 open until L5 evidence;
- I4 not merged until P1–P5;
- I6 blocked on the legacy secret review.

**Ordering:** C1 must merge before I4 (P3 runs from it). C1 and I4 both add files under `.github/ci/`; no file overlaps.

### 42.9 Tests (local)
`tests/test_ci_tests.py`, 20 tests:
- static workflow checks: triggers, gate, permissions, no credentials, pins, `persist-credentials: false`, isolation before any third-party step, every third-party step as darts-test with `env -i`, kill before upload, `tar` as darts-test, retention;
- `targets.json` handling;
- the isolation checks, with positive and negative fakes;
- the sanitizer (redaction, credential failure, verbatim lockfiles, symlinks/dot-dirs/binaries skipped);
- the requirements builder and checker (sdists refused).

Also `lockfile_review.py` gained exact-pinned-set support (+1 test). `owner_r22.py` now imports the shared fail-closed core from `ci/emulator_runner.py`; its tests are unchanged and pass.


## 43. Revision 24: five required corrections to revision 23 (approved by Ryan; proposal only)
Source: ChatGPT comment 7523224017 (partial independent source review of `50ce586`). Option C is kept. **Not authorized:** C1 PR creation or merge, activation, dispatch, production changes, IAM/settings/environment changes, deployments, secret rotation, any live execution. The full independent source reviews of revisions 22 and 23 remain outstanding. §42 stays the design basis; this section supersedes it where they differ.

### 43.1 Network isolation: acquisition separated from offline execution (item 1)
- **Every** sandbox command runs through one trusted wrapper, `ci/ci_run.sh` (installed root-owned in `/opt/darts-ci`), in one of two modes:
  - **online:** only trusted code and package managers that run **no package code**:
    - `npm install --package-lock-only` / `npm ci --ignore-scripts`;
    - `pip download` / `pip install` of hashed wheels with `--only-binary=:all: --no-deps`;
    - `fetch_binaries.py`.
  - **offline:** a **new network namespace** with only loopback, and a new mount namespace with an **empty `/run`**. Every step where package code runs uses it: the Playwright dry run, R0, P3, evidence collection.
- **What offline blocks:**
  - IPv4 and IPv6, TCP and UDP: there is no interface or route except `lo`;
  - direct-IP traffic;
  - DNS: no resolver in the namespace. The `/etc/resolv.conf` stub `127.0.0.53` is not served there, and the D-Bus, systemd-resolved, nscd and avahi sockets are hidden, so names cannot be resolved through a local daemon either.
- **Proved inside that namespace** by `ci_isolation_check.py --offline`, before any package code runs:
  - I10: only loopback;
  - I11: public IPv4/IPv6 unreachable by TCP and UDP (DNS port included);
  - I12: public names do not resolve;
  - I13: no DNS or D-Bus daemon socket.
- **Changed versus revision 23:** `playwright install` and `firebase setup:emulators` (package code with network) were **removed**. Binaries now come from `fetch_binaries.py` (43.3).
- **Every `ci_run.sh` invocation ends** by killing all sandbox processes and checking that none remain. Nothing survives from an offline phase into an online one, or into a step that holds a token.
- **Adversarial tests** (`test_ci_tests.py`) cover these offline failures: a second interface, direct IPv4 TCP, direct IPv6 TCP, UDP to port 53, a name that resolves, a D-Bus socket, and the resolved varlink socket. Each one fails.

### 43.2 No raw third-party output in public logs (item 2)
- `ci_run.sh` runs the command with stdin `/dev/null`. Its stdout and stderr go to a **root-only file** `/var/lib/darts-ci/<name>.out`, created under `umask 077` in a 0700 directory, so the sandbox user cannot reopen it through `/proc`.
- The public log shows only:
  - `<name> exit=<n>`;
  - for the two isolation steps only, lines matching the checker's fixed vocabulary. No third-party code has run before those steps.

  All of this is printed inside a `::stop-commands::<random>` block, so nothing can act as a workflow command.
- **No failure tails, tracebacks or test output are printed anywhere.** `emulator_runner.py` catches every exception and prints its class only, and that output is private too.
- **What is published:** only validated evidence (43.5). The failing test's name appears only after a strict character allowlist (letters, digits, ` _.:/()#,+=-`), at most 120 characters, never starting with `::`.
- **Limitation:** raw diagnostics are **not kept**, because the repository is public. A failure is reported as the failing step plus the filtered test name and counts. Deeper diagnosis means re-running the same pinned commit under option B.

### 43.3 Reviewed SHA-256 for Chromium and the emulator before execution (item 3)
- `targets.json` gains `binary_hosts` (allowlisted HTTPS host and path prefix) and `binaries` (name, kind, URL, destination, **sha256**, **size**).
- **Tests refuse to start** if `binaries` is not a non-empty list of full sha256 values (`ci_targets.py`). `fetch_binaries.py install` also re-checks **every** expectation before downloading anything. **There is no trust on first use.**
- **Download rules:**
  - HTTPS only; no credentials, port, query or fragment in the URL; no `..`;
  - a redirect away from HTTPS fails;
  - size is bounded;
  - sha256 **and** size must match before anything is written to its destination.
- **Archive extraction:** regular files and directories only. Symlinks, devices, absolute paths, `..`, backslashes and duplicate names are refused, with entry-count and expansion bounds. Files are created with `O_EXCL|O_NOFOLLOW`. A marker file is written last.
- **How the expected values are obtained:**
  1. The **prepare** job asks the pinned Playwright, **offline** (`--dry-run`), for its download URLs and install paths.
  2. The job reads firebase-tools' own emulator description as data.
  3. Trusted code downloads the candidates and hashes them (`binaries-candidates.json`), executing and installing nothing.
  4. Ryan computes the same sha256 **independently in his own environment** (download only).
  5. Only when both match does a reviewed PR set `binaries`.
- **To confirm in the first prepare run** (the run fails closed if wrong):
  - the location of firebase-tools' emulator description;
  - the Playwright install layout and marker;
  - the exact CDN host names.

### 43.4 Trusted tools outside the sandbox user's control (item 4)
- `ci_sandbox.sh` installs the tools, `targets.json` and the reviewed lockfiles to **`/opt/darts-ci`**: root-owned, 0755 directories, 0644 files. Every ancestor (`/`, `/opt`) must be root-owned and not writable by group or others.
- `trusted_path.py` verifies the ancestors and every entry (root owner, no group/other write, no symlinks, regular files with one link) at install time and **again before every `ci_run.sh` use**. Since nothing on that path is writable by the sandbox user, a rename or symlink substitution after the check is impossible.
- Tools run as `python3 -I` (no environment, no user site directory, no script-directory imports). The sandbox user's own check I14 confirms the tools and ancestors are not writable from its side.
- **Revision 23's copy of the tools under the sandbox user's home was removed.** That copy was a real weakness: the user owned the parent directory, so it could rename the tools away.

### 43.5 Evidence handling (item 5)
- **Collection, as the sandbox user, offline, after every other sandbox process is dead** (`evidence_collect.py`):
  - only an **allowlist** of names is read: tests: `logs/summary.json`; prepare: the two lockfiles, `requirements.txt`, `binaries-candidates.json`;
  - each path is opened component by component with `O_NOFOLLOW`; the file must be regular, have one link and the expected owner, and be within its size bound; reads are bounded; strict UTF-8 without NUL is required;
  - anything else is reported as rejected **without being read**;
  - no privileged read of an attacker-controlled path: root only copies the root-owned output file.
- **Publication, as the runner user** (`evidence_publish.py`):
  - the bundle must have exactly the expected shape and file set, and be within its size bound;
  - **summary:** fixed keys, a fixed step vocabulary, integers, fixed reason vocabulary, consistent verdicts, and the filtered test name;
  - **lockfiles:** pass `lockfile_review.py` (exact pinned sets, registry tarballs, full sha512) and a package-entry key allowlist (no `scripts`). Any string, checked after JSON decoding, containing a credential-like value, an e-mail address, a web API key or control characters is **rejected**, never redacted and published;
  - **`requirements.txt`:** the exact line format;
  - **binary candidates:** a fixed schema.
- Rejected content makes the step fail (exit 1). The public log shows only names, sizes, sha256 values and counts. Revision 23's `evidence_sanitize.py` (redact-and-publish, and `tar` extraction) was **removed**.

### 43.6 Tests and local demonstration
**Unit and adversarial tests.** `tests/run_all.sh` → **338 tests pass in 20 suites**. `test_ci_tests.py` now has 37 tests:
- wrapper, offline and order checks on the workflows;
- isolation checks: online, offline negatives, I14;
- `trusted_path.py`: 9 attack cases;
- `fetch_binaries.py`: URL allowlist, verified install, no trust on first use, mismatch installs nothing, redirect, 7 unsafe archives, destination patterns;
- the dry-run parser and the filtered test names;
- `evidence_collect.py`: symlink, hardlink, FIFO, oversize, invalid UTF-8, NUL, symlinked ancestor, missing, allowlist;
- `evidence_publish.py`: 8 summary tamperings, bundle shape, 9 prepare rejections, nothing echoed.

**Local demonstration (Claude's container, root; not a GitHub runner):**
- **Isolation checks:**
  - `ci_sandbox.sh` with a simulated runner user;
  - `ci_run.sh online` isolation: **16/16 PASS**;
  - `ci_run.sh offline` isolation: **17/17 PASS**, including I10–I13.
- **Adversary run offline:** the script printed `::set-env`/`::error` lines and a forged vocabulary line. It also tried, and was **blocked** from, each of these:
  - IPv4/IPv6 connections;
  - DNS lookups;
  - writing, creating in and renaming `/opt/darts-ci`;
  - reading `/var/lib/darts-ci` and `/proc/1/environ`;
  - writing through its parent's stdout.

  The public output was **only** `adversary exit=0` inside the stop-commands block. Its background process was killed (0 remaining).
- **Evidence:** a symlinked `summary.json` was **rejected** (publish exit 1); a valid one was published.
- The container was restored afterwards: users, `/opt`, `/var/lib`, `/etc/hosts`, iptables, the Java link.

### 43.7 Residual risks (revision 24)
- **Self-reported results:** the code under test produces its own pass/fail lines, so a malicious dependency could forge passing output. That is inherent to running the tests. The reviewed lockfiles and offline execution limit what such code can reach.
- **Forged vocabulary:** `--show isolation` echoes the checker's vocabulary lines. It is used only where no third-party code has run; the demonstration shows a forged line would otherwise appear, which is why it is never used elsewhere.
- **Online acquisition:** this phase has network access. It runs package managers and trusted code only, but the npm and pip clients from the runner image are trusted as tools.
- **Hosted runner:** the kernel, sudo and runner image are GitHub's. The check verifies the properties it can observe.
- **Shared filesystem:** only `/run` is replaced offline. Other world-readable system files remain readable, but they hold no credentials (I4 and I6 check the runner's paths).
- **First prepare run:** the binary layouts and the firebase-tools description path must be confirmed in it, or it fails closed.
- **No private diagnostics:** see 43.2.

### 43.8 Owner sequence (each step separately approved; gates unchanged)
1. Owner read-only evidence, revision 22 steps 0–5 (unchanged).
2. **C1:** PR adding the CI files to `main`.
3. **C2:** Ryan sets `DARTS_EMULATOR_CI`. **C3:** Ryan dispatches prepare.
4. **C4:**
   - review of the lockfiles, `requirements.txt` and **binary candidates**;
   - Ryan independently computes the binary sha256 values;
   - Ryan uploads the rules-test lockfile to `infra/i4-review`.
5. **C5:** PR with the R0 lockfile, `requirements.txt`, `i4_test_sha` and the reviewed `binaries`.
6. **C6:** Ryan dispatches tests, giving R0 + P3 evidence. **C7:** Ryan deletes the variable.

**Gates kept:**
- R0 before R1;
- P3 before I4, so C1 merges before I4;
- P5/A7 before `env-verify`;
- I3 open until L5 evidence;
- I6 blocked.


## 44. Revision 25: consolidated review-ready revision (approved by Ryan; proposal only)
Source: ChatGPT comment 7523748811. Option C is kept. **No new OIDC or write permissions.** **Not authorized:** PR creation or merge (C1 is prepared as a diff only), activation, dispatch, deployment, production/IAM/settings/environment/secret changes. ChatGPT's independent source review is outstanding, and Claude's own review is not a substitute for it. The full review package is `proposals/infra/REVIEW-MANIFEST-R22-R25.md`.

### 44.1 Isolation proved inside the same namespace, immediately before every offline workload
- `ci_run.sh offline` creates the network and mount namespaces. **Inside them**, as the same dropped identity, it runs `ci_isolation_check.py --config /opt/darts-ci/isolation.json --offline` (I1–I7, I10–I14) and then `exec`s the workload, in that order.
- **If the check does not pass, the workload never starts** (exit 97).
- The check's output goes to a separate root-only file (`<name>.pre`) that the workload cannot open. Only its fixed-vocabulary lines are shown publicly.
- The separate "offline isolation" workflow steps of revision 24 are **removed**: a check in a different namespace proved nothing about the workload's own.
- The check's parameters (runner uid, protected paths, trees) are written by `ci_sandbox.sh` to the root-owned `/opt/darts-ci/isolation.json`, which is covered by `trusted_path.py`.
- Each invocation **refuses to start while any sandbox process is alive**, so every workload starts from nothing.

### 44.2 Fail-closed cleanup on timeout, signal, cancellation and abnormal exit
- **`ci_run.sh`:**
  - a hard time limit per step (`timeout`, TERM then KILL after 20 s), below the step's `timeout-minutes`;
  - the child runs in the background and the wrapper `wait`s, because bash defers traps while a foreground child runs. Found by the local test: the first version did not react to SIGTERM until the workload ended;
  - INT/TERM/HUP traps; `unshare --kill-child`;
  - on **every** exit path, all sandbox processes are killed and their absence verified, then `<name>.clean` is written. `<name>.started` is written before anything runs.
- **`cleanup_verify.py`** (workflow step `clean`, `if: always()`) kills again, then requires: no sandbox process, and a `.clean` marker for **every** started step. A wrapper killed with SIGKILL (job timeout, hard cancellation) leaves no marker, so the result is FAIL.
- **Upload:** `if: always() && !cancelled() && steps.clean.outcome == 'success' && steps.ev.outcome == 'success'`. Publishing requires the same. **Nothing is uploaded after a cancellation or without verified cleanup.**
- Hosted runners are single-use VMs. Anything that survives the job dies with the VM. The risk window is the token-holding upload step, which is gated as above.

### 44.3 Binary provenance: authenticity is not the same as two matching downloads
| Binary | Authenticated upstream checksum | Rule |
|---|---|---|
| **Database emulator jar** | firebase-tools publishes its expected checksum **inside its own package** (`lib/emulator/downloadableEmulatorInfo.json`). That package's tarball is pinned by the reviewed lockfile's sha512 from the npm registry. | `provenance: upstream-package`. The prepare run requires the download to match the package's sha256. The tests job re-checks the reviewed value against the installed package **before downloading**. **[sha256 key name to confirm in the first prepare run; md5 alone is not accepted]**; without a sha256 the emulator falls under the row below. |
| **Chromium / Chrome for Testing** (Playwright CDN) | **None known**: no checksum or signature published for these builds that we can verify. | `provenance: none` is allowed **only** with `risk_acceptance: "issue-10#<comment id>"`, Ryan's separately recorded risk acceptance. `ci_targets.py` and `fetch_binaries.py` refuse otherwise. |

The owner's independent download plus a matching hash still guards against tampering in transit or on a CDN edge. It is **recorded as consistency, not authenticity**.

### 44.4 Evidence classes
| Class | What | Status |
|---|---|---|
| Local unit and adversarial tests | `tests/run_all.sh`, 20 suites | **348 pass** |
| Local integration (Claude's container, root, opt-in) | `tests/integration_ci_run.sh`: A normal / B failed pre-check / C timeout / D SIGTERM / E SIGKILLed workload / F detached daemon / G wrapper SIGKILLed / H start refused while alive | **8/8 PASS**; container restored |
| **GitHub-hosted runner evidence** | none: no workflow has run | **none exists**; it is the C3/C6 outcome, each separately approved |

### 44.5 C1 review diff (not a PR)
`proposals/infra/c1/C1-review.diff` is based on `main` `9ce2bc5`. It adds 15 files: 2 workflows, 12 trusted tools, and `targets.json`.
- A test applies it to an empty repository and proves each file is byte-identical to its proposal source.
- A second test checks that the two workflows add no `id-token`, write permission, secrets, environment or new trigger.


## 45. Revision 26: targeted corrections to revision 25 (approved by Ryan; proposal only)
Source: ChatGPT comment 7524410450 (independent inspection of `ea91a5f`). Option C is kept. No unrelated redesign.

**Not authorized:**
- creating or merging the C1 PR;
- activation or dispatch;
- deployment;
- production, IAM, settings, environment or secret changes;
- browser substitution;
- residual-risk acceptance.

The full independent review is still outstanding.

### 45.1 Process detection: found / none / NOT VERIFIED
- **The three answers.** `pgrep` exit **0 = found**, **1 = none**, anything else (2 syntax, 3 fatal, 126/127 missing, a signal, no answer) = **NOT VERIFIED**. `pkill` exit 0 or 1 is fine; anything else is NOT VERIFIED.
- **Where this lives.** New `ci/ci_lib.sh` (installed root-owned, sourced only by `ci_run.sh`, absolute `/usr/bin/pgrep` and `/usr/bin/pkill`). It holds:
  - `procs_state`: 0 none, 1 found, 2 not verifiable;
  - `kill_and_verify`;
  - `cleanup_marker`: writes `<name>.clean` **only** after "none" was positively observed.
- **Effect on each check:**
  - **initial check:** found means refuse; error means refuse ("state NOT VERIFIED"). Either way the `.started` marker is never created;
  - **polling:** an error at any poll means NOT VERIFIED;
  - **final check:** an error means NOT VERIFIED.

  `ci_run.sh` contains no direct `pgrep`/`pkill` call any more (tested).
- **`cleanup_verify.py`:** the same three-way rule for `pgrep` and `pkill`. A detection failure is reported as a problem, so the workflow step fails and **publish and upload are skipped** (their conditions require `steps.clean.outcome == 'success'`).
- **Regression tests:**
  - `CiLib`, real bash with fake `pgrep`/`pkill`: exits 0/1/2/3/126/127/141; found→found→none; errors at the first poll, during polling and at the final check; pkill error and missing pkill. A marker is written only in the verified cases;
  - `Cleanup`: 11 cases including `pgrep` 2, 3, 127 and no answer, errors during polling, and pkill errors;
  - **local integration I/J:** `/usr/bin/pgrep` swapped for a failing script in the throwaway container. The start is refused with nothing started; a cleanup failure gives exit 2, no marker, and `cleanup_verify` reports NOT VERIFIED.

### 45.2 Redirects validated hop by hop before connecting
- **One request per hop.** `fetch_binaries.py` no longer uses `urllib.request` (which follows redirects itself). Each request is a single `http.client.HTTPSConnection` request with a verified certificate and host name, and it never follows a redirect.
- **Every hop is checked first.** `download()` follows redirects itself, at most `MAX_REDIRECTS = 5`, and validates **every** target **before** contacting it: the first URL, each intermediate Location, and the final one. A target must be HTTPS, on an allowlisted host **and** path prefix, with no userinfo, port, query or fragment, nothing outside a strict character set, no `..` (also percent-encoded), no encoded slashes, and no `//`.
- **Refused:** an unapproved host or path, a downgrade, a malformed Location (bad IPv6, `javascript:`, `data:`, scheme-relative to another host, spaces, control characters, a non-ASCII host), a 3xx without a Location, too many hops, and any final status other than 200.
- **`binary_hosts` narrowed** to path prefixes:
  - `cdn.playwright.dev` `/builds/` and `/dbazure/download/playwright/builds/`;
  - `playwright.download.prss.microsoft.com` `/dbazure/download/playwright/builds/`;
  - `storage.googleapis.com` `/chrome-for-testing-public/` (the Playwright CDN may redirect Chromium there) and `/firebase-preview-drop/emulator/`.

  All of these are still to confirm in the first prepare run.
- **Tests** (the fake transport records every contacted URL):
  - an allowed multi-hop chain (CDN → CDN → Chrome-for-Testing bucket);
  - a relative Location;
  - 18 rejected targets, each **never contacted**;
  - rejection at an intermediate hop;
  - no Location; a redirect loop stopped after 6 requests; a 404; a disallowed first URL (no request made);
  - the default transport never follows redirects.

### 45.3 Chromium provenance investigation (report only; nothing substituted, no risk accepted)
**Findings** (web research 2026-12-08; sources in issue #10):
- **What Playwright downloads.** Playwright 1.59.x downloads Google's **Chrome for Testing** builds ("playwright chromium v1217" = CfT 147.0.7727.15) from `cdn.playwright.dev/builds/cft/...`. Per Docker's sandbox-kit documentation, the CDN redirects amd64 Chromium to Google's Chrome-for-Testing bucket on `storage.googleapis.com`.
- **What Google publishes.** Google's CfT JSON API (`known-good-versions-with-downloads.json` and others) publishes the download **URL** per platform and asset. **No checksum or signature field was found** in the documented schema, and no Playwright checksum feature was found.
- **What the runner image has.** GitHub's `ubuntu-24.04` runner image includes Google Chrome, ChromeDriver and Chromium. For example, image 20260804 lists Chrome 151.0.7922.75 and Chromium 151.0.7922.0.

| Option | Authenticated provenance | Compatible without changing the tests? | Tradeoffs |
|---|---|---|---|
| A. Playwright CDN (current proposal) | **No** (TLS to Microsoft's CDN only) | yes | needs Ryan's recorded risk acceptance |
| B. The same CfT build from **Google's origin bucket** (`chrome-for-testing-public`) | **No signature**. TLS to the publisher's own origin; the prepare run could compare its sha256 with the Playwright CDN copy (two independent operators) | yes, **if** the bytes are identical (to confirm) | stronger consistency evidence than A, still not cryptographic; changing the source needs approval |
| C. Google Chrome stable from Google's **signed apt repository** (or the copy in the runner image) | **Yes** for the apt route (signed Release file, package SHA256). The image copy's provenance is GitHub's image build | **no**: the client tests launch Playwright's default Chromium. Using Chrome needs `channel="chrome"` or an executable path, which is a change to the code under test | different build (branded Chrome vs CfT), version not pinned to Playwright's revision, drifts with image updates; **browser substitution needs separate approval** |
| D. Ubuntu Chromium snap (signed assertions) / Debian `.deb` (signed archive) | **Yes** | **no** (same test change) | different builds and versions, snap confinement in CI; not recommended |
| E. Build Chromium from source | yes (own build) | possibly | impractical (hours, large toolchain) |

**Result:** no option gives authenticated provenance **and** stays compatible without changing the tests. That choice is Ryan's:
- (A) or (B), with a recorded risk acceptance (B adds cross-operator consistency evidence);
- or a separately approved substitution (C), with its test change.

**Nothing has been changed.** `provenance: none` still requires `risk_acceptance`.

### 45.4 Evidence
| Class | Result |
|---|---|
| Local unit and adversarial tests (`tests/run_all.sh`) | **353 pass, 20 suites** (`test_ci_tests.py` 52) |
| Local integration (`tests/integration_ci_run.sh`, Claude's container, root) | **10/10 PASS** (A–H, plus I/J pgrep failures) |
| GitHub-hosted runner evidence | **none** |


## 46. Revision 27: Chromium option B comparison procedure (approved for preparation and comparison only)
Source: ChatGPT comment 7527418961. Ryan approved Chromium **option B** for **preparation and comparison only**. CI option C is unchanged. **Not authorized:** executing any binary, substituting the browser, accepting residual risk, activating C1, PR/merge/dispatch/deployment, production/settings/IAM changes. All gates stay. This is the smallest change that makes the procedure exact; there is no redesign.

### 46.1 Pinned inputs
- **Playwright:** 1.59.0 (`targets.json` `playwright`).
- **Chrome for Testing version:** whatever that pinned Playwright reports in the **offline** dry run of the prepare job. Public reports show Playwright 1.59.1 downloading CfT **147.0.7727.15** ("chromium v1217"). For 1.59.0 that is **to confirm by the dry run**, never assumed.
- **Platform:** `linux64` only (`ubuntu-24.04`, x86_64).
- **Assets:** `chrome-linux64.zip` and `chrome-headless-shell-linux64.zip`. Any other asset, platform or URL shape cannot be compared and **fails**.

### 46.2 URLs compared (exact)
| Copy | URL |
|---|---|
| Google origin | `https://storage.googleapis.com/chrome-for-testing-public/<V>/linux64/<asset>` |
| Playwright CDN | `https://cdn.playwright.dev/builds/cft/<V>/linux64/<asset>` (the URL from the dry run; the `/dbazure/download/playwright/builds/cft/` form maps to the same origin URL) |

### 46.3 CI step (prepare workflow only; trusted code; nothing executed)
`fetch_binaries.py compare <candidates> /opt/darts-ci/targets.json <out>` runs through `ci_run.sh online compare`, after the candidates step.
- For each Chromium candidate it derives the origin URL from the CDN URL (strict pattern), then downloads **both** copies through the hop-by-hop validated `download()`. It records each copy's **final URL**, sha256 and size.
- **It fails closed (exit 1) on:**
  - origin ≠ CDN;
  - either ≠ the candidate;
  - the candidates disagreeing on the CfT version;
  - a non-comparable candidate;
  - an unapproved redirect.
- **Output:** `out/chromium-origin-comparison.json`. Publication accepts only all-MATCH records with a strict schema.
- **If the CDN's final URL is on Google's host:** the record says `independent_paths: false`, and the log says **COMMON ORIGIN, not independent**.

### 46.4 Owner's independent hashes (read-only download; on Ryan's own machine; after the prepare run)
Nothing is unpacked or executed. Take `<V>` from the published `chromium-origin-comparison.json`.
```
V=<cft_version>; D="$(mktemp -d "$HOME/darts-cft.XXXXXX")" && echo "D=$D"
for A in chrome-linux64.zip chrome-headless-shell-linux64.zip; do
  curl -fsS --proto '=https' --tlsv1.2 --max-redirs 0 -o "$D/origin-$A" "https://storage.googleapis.com/chrome-for-testing-public/$V/linux64/$A"; echo "origin $A exit=$?"
  curl -fsS --proto '=https' --proto-redir '=https' --tlsv1.2 -L --max-redirs 5 -w 'cdn final URL %{url_effective}\n' -o "$D/cdn-$A" "https://cdn.playwright.dev/builds/cft/$V/linux64/$A"; echo "cdn $A exit=$?"
done
sha256sum "$D"/*; stat -c '%s %n' "$D"/*
```
**Post:** every `exit=` line, the four sha256 lines, the four sizes, and the CDN final URLs.

**Stop at the first non-zero exit.** The values are accepted for review only if **all of these are identical per asset:** CI origin, CI CDN, CI candidate, owner origin, owner CDN. **Any difference means stop:** no `binaries` entry, and the tests job keeps refusing.

### 46.5 Common-origin limitations
1. **The CDN may simply serve Google's object.** Docker's documentation says `cdn.playwright.dev` redirects amd64 Chromium to Google's Chrome-for-Testing bucket. Then both "copies" are the **same object**, and a match proves only transport consistency. It is recorded as `independent_paths: false`.
2. **One upstream build.** Even when the CDN serves its own copy, it mirrors Google's build. A compromise in Google's build or publishing pipeline would appear identically in both.
3. **TLS authenticates servers, not builds.** No published checksum or signature exists for these assets (§45.3).
4. **The owner's second download** (another network, another time) rules out tampering at one runner, edge or path. It does not add authenticity.

**Conclusion:** option B gives **consistency evidence, not authenticated provenance**. `provenance: none` keeps requiring a recorded owner risk acceptance before C5. **Nothing is accepted here.**

### 46.6 Changes and tests
- **Changed:**
  - `ci/fetch_binaries.py`: the `compare` mode, `origin_pair()`, and `download()` now also returns the final URL;
  - the prepare workflow: one step;
  - `ci/evidence_collect.py` / `ci/evidence_publish.py`: one allowlisted file plus a strict schema;
  - the C1 review diff and the manifest, regenerated.
- **Tests** (`OptionB` and `Publish`):
  - URL mapping, including 6 non-comparable inputs and a version pin;
  - a match with independent paths;
  - a **common origin** reported;
  - **fail closed** on origin ≠ CDN, CDN ≠ candidate, a forged size, a non-comparable candidate, mixed versions, no Chromium candidate, and an unapproved redirect from the origin (never followed);
  - workflow placement (prepare only);
  - publication rejects a mismatch, a forged match, another origin, an extra key, and another platform.


## 47. Owner evidence steps 0–5: reconciliation (2026-12-08; documentation only)
**Source:** ChatGPT comment 7528344781 (owner evidence relayed; Ryan authorized reconciliation and C1 review preparation only).

**Evidence class:** **[Owner]** throughout, transcribed from Ryan's screenshots and terminal output. Claude did not observe these directly. Where Claude re-checked something read-only, it is marked **[I]**.

**Not authorized:** merges, dispatch or activation, environment creation, secret rotation or removal, IAM or settings changes, deployment, production changes.

### 47.1 Evidence → gates
| Step | Evidence | Gate / finding | Result |
|---|---|---|---|
| 0 | private `mktemp` directory; detached proposal `aea3c32` verified; READY | runner prerequisites | **MET** |
| 1 | `sec-rules`, `stg-rules`: **one** required reviewer, `drknss89`; prevent self-review off. `stg-hosting-live`, `stg-hosting-preview`: no required reviewers (self-review n/a). All four: admin bypass disabled, wait timers off. Names as recorded, lower case | **I3 C1/C2 detail (sole reviewer)** and **C7 name `stg-hosting-live`** (the two items **L5** left open, §37) | **MET [Owner].** Both L5 items now have explicit evidence in the record. **Recommendation: close I3** once ChatGPT and Ryan accept the transcription. Earlier owner statements already covered the hosting branch policies and no secrets (§37) |
| 2 | key counts: STG 3 accounts / **0** user-managed keys, SEC 3 / **0**, LIVE 1 / **0**; PASS, exit 0 | user-managed key check (§39); context for L1 | **MET.** No user-managed key exists in any project. *Note:* the account counts were not compared with a reviewed inventory; the check gates on keys, not accounts |
| 3 | only listed Apps Script project: Darts Mailer; no script properties; searches `firebaseio`, `auth=`, `FirebaseApp`, `getDatabaseByUrl`: **0**; `secret`: 2 matches, the mailer's own request-authentication constant and its comparison, **not** a Firebase secret; owner confirms no other external integration accesses the database directly | **M1 dependency review** (was blocking I6) | **Done [Owner]: legacy database secret "not used".** This is **not exhaustive proof of absence**, as recorded by the owner. M1's residual risk stays: the secrets exist (1 per project), and Firebase requires at least one |
| 3 (side note) | the mailer's shared constant may appear in a screenshot | **M5** | The same constant is already **published** in `main` `index.html` (`MAILER`, finding M5), so the screenshot adds no new exposure. Rotation is pointless while the client ships the key: it needs the **M5 hardening** proposal (a coordinated script and client change). **Not authorized now; value not reproduced** |
| 4 | `verifier_envs.py`: `sec-verify`, `stg-verify` **missing** (V1 FAIL ×2); V5 schedule variable absent PASS; exit 1 (expected); `gh` logged out (`signed-in=1`), fine-grained token list empty after revocation | **N1 / P5 / A7**; credential cleanup | **N1 confirmed.** P5/A7 stay **blocked** until separately approved creation and configuration, followed by a `verifier_envs.py` PASS. Credential cleanup **MET** |
| 5 | Pages: `.github/CODEOWNERS` 404, `.github/` 404, `index.html` 200; PASS, exit 0 | I4 A3 pre-check; C1 Pages exclusion | **MET** (pre-check). Repeat after any merge for the new paths |

### 47.2 Gates after reconciliation
- **I3:** both L5 items are evidenced. **Closable**, subject to acceptance of the transcribed evidence.
- **I6:** the M1 dependency review is **no longer the blocker**. I6 is still **sequenced behind I4 and I5**. Its own requirements also stand (a fresh gate report < 24 h, R0 before the rules phase). M1 stays as residual risk.
- **I4:** prerequisites P1 (I3 closed), P2 (lockfile, via C3/C4 under option C), P3 (via C6) and **P5 (blocked, N1)**.
- **C1:** review materials ready (`c1/C1-REVIEW.md`). It still needs the **independent consolidated source review** and a **separate approval**.
- **Evidence acceptance for C3/C6** (retained): **E1** no evidence from timed-out or cancelled runs; **E2** audits are informational until a positive audit summary exists (`c1/C1-REVIEW.md` §6).

### 47.3 Exact remaining blockers
1. **Independent consolidated source review** of R22–R27. Blocks C1 and everything after it.
2. **Separate approvals,** each in order:
   - C1 PR/merge → C2 variable → C3 prepare dispatch → C4 review, owner hashes (option B) and lockfile upload → C5 PR → C6 tests dispatch → C7 variable removal.
3. **Chromium decision before C5:** the option B comparison evidence, then a recorded risk acceptance or a separately approved substitution.
4. **P5/A7:** `sec-verify`/`stg-verify` creation and configuration (separate approval), then a `verifier_envs.py` PASS. Required before any `env-verify` run and for I4.
5. **I3 formal close:** acceptance of the step 1 transcription.
6. **H1:** R0 evidence (C6) before R1.
7. **E1/E2 evidence-acceptance conditions** apply to C3/C6 results.
8. **Not blockers but open:** M1 residual risk; M5 hardening (including the mailer constant); L1 (old staging key secret; no user-managed keys exist in STG); L2, L3, L6, M2–M4 per §36.


## 48. Revision 28: accepted reconciliation; three targeted corrections (proposal only)
**Sources:**
- ChatGPT comment 7528535475: reconciliation accepted; **I3/L5 transcription accepted and formal closure authorized**; M1 recorded complete, residual risk retained;
- ChatGPT comment 7528589173: owner authorized three proposal-only corrections after independent review.

No unrelated redesign. The full independent review is still incomplete.

**Not authorized:** PR/merge, activation, dispatch, environment creation, IAM, settings or secret changes, deployment, production changes.

### 48.1 Recorded
- **I3: CLOSED** (2026-12-08). All acceptance criteria C1–C9 are met or not applicable (§37, §47). L5 is resolved by the accepted owner transcription.
- **M1 dependency review: COMPLETE** ([Owner], not exhaustive). Residual risk is retained: one legacy secret per project, and Firebase requires at least one. I6 sequencing is unchanged: after I4 and I5, with a fresh gate report under 24 hours.
- **C1** stays review-only until the independent consolidated review and a separate approval.

### 48.2 Inconclusive isolation evidence = UNVERIFIED (blocks the workload)
**`ci_isolation_check.py`:** only the **expected** denial or unreachability counts as evidence.
- **Expected outcomes, which count:**
  - EACCES/EPERM for files, `/proc` and sudo (sudo exit 1);
  - ECONNREFUSED, ENETUNREACH, EHOSTUNREACH, EADDRNOTAVAIL, EACCES, EPERM or EAFNOSUPPORT for network connections (EAFNOSUPPORT: no IPv6 stack, so nothing can be reached; found by the local integration test);
  - a `gaierror` for DNS offline.
- **Everything else is UNVERIFIED.** That includes other OS errors, timeouts, empty DNS answers, unknown socket or file state (a strict `lstat`, no `exists()` that swallows errors), unresolvable groups, an incomplete enumeration (`os.walk` errors are now recorded, `/proc` stat errors are counted), a check that raises (`guarded`), and a check that never reported (I0).
- **Effect:** UNVERIFIED exits 2. In the offline namespace that stops the workload (exit 97); online it fails the step.

**`trusted_path.py`:** a failed property gives exit 1; anything that could not be examined (an `lstat` error, a walk error, an empty tool directory) gives exit 2. Both block every use.

### 48.3 Audits need a positive summary
- **Rule:** `r0-audits` is **PASS** only with a positive summary for both audits (`AUDIT a11y PASS checked=N violations=0` and the same for `contrast`, N ≥ 1).
- **Otherwise:** **INFO**. Its only reason is "no positive audit summary (informational)", and it is never counted as passing evidence. A failure is still FAIL.
- **Today:** the audit scripts at the pinned commit print no such summary, so audits are **informational**.
- **Where this applies:** `owner_r22.py` (option B) reports audits the same way. `evidence_publish.py` accepts INFO only for `r0-audits` and records it in `status.json`.

### 48.4 Evidence classes: PASS, DIAGNOSTIC, or excluded
- **Recording exit statuses:** `ci_run.sh` writes the workload step's real exit status to a root-only `<name>.status`, and only after verified cleanup. `cleanup_verify.py --status-json … --steps …` hands these to the publisher, together with the `.clean` markers.
- **Classification by `evidence_publish.py`, checked before anything is written:**
  - **Excluded:** any workload step that timed out or was interrupted (exit 124/3/137). Nothing is published (exit 1). A cancelled job already skips publish and upload (`!cancelled()`).
  - **PASS:** every workload step completed with exit 0 after verified cleanup, every expected file is present and valid, and (tests) the summary contains every gating step as PASS, with audits PASS or INFO.
  - **DIAGNOSTIC:** anything else. Files the collector reports "missing" are allowed and only make the run DIAGNOSTIC. Hostile rejections (symlink, hard link, …) still block publication.
- **How the class is shown:** a `status.json` in every published bundle states `evidence_class` (`PASS` or `DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE`), the reasons and the audit status. The artifact name contains `pass` or `diagnostic`.

### 48.5 Tests
- **Unit and adversarial:** `tests/run_all.sh`, 20 suites (count in the issue #10 report). New:
  - `Isolation.test_inconclusive_is_unverified`;
  - `test_guarded_and_completeness`;
  - `TrustedPathInconclusive`;
  - `EvidenceClass`: pass, 8 diagnostic cases, 3 excluded, bad run status, hostile rejection, INFO rules, `judge_audit`, the run-status reader, ordering in `ci_run`;
  - workflow checks for the class output and the run-status steps.
- **Local integration** (Claude's container, root): **11/11 PASS**. New **K**: recorded statuses 0, 124, 3, and none for the SIGKILLed wrapper. The stricter checks first blocked the real offline workload (exit 97) because of the container's missing IPv6 stack: fail-closed behaviour confirmed, then the errno was classified.
- **Hosted evidence:** none.


## 49. Revision 29: evidence summary consistency (proposal only)
**Sources:**
- ChatGPT comment 7529115947: owner variable evidence accepted ("This repository has no variables"; re-check before the C1 merge); the C1 patch at `b35ae01` is identical to `ef5b9bd`; the checklist clarification is accepted;
- ChatGPT comment 7529186889: owner authorized this focused correction.

No unrelated redesign. Independent regression execution and the consolidated independent review are still outstanding.

**Not authorized:** PR/merge, dispatch, activation, environment creation, settings/IAM/secret changes, deployment.

### 49.1 What `evidence_publish.py` now rejects
The rules derive from the **trusted runner**. `ORDER` and the expected positive counts come from `emulator_runner.SUITES`, not from a hand-kept list.
- **Duplicate summary steps.**
- **Out-of-order steps,** or steps not in the trusted run order (including skipped steps and a summary not starting with `r0-rules`).
- **Entries after a FAIL** (the runner stops at the first failure).
- **PASS or INFO with a non-zero exit,** or with a failing test name.
- **PASS/INFO counts that differ from what the runner requires:**
  - node steps (`r0-rules`, `p3-*`): exactly `pass ≥ 1` and `fail = 0`, with no client totals;
  - client suites: exactly the suite's number of `TOTAL a/a PASS` lines (compat, phase2, phase3, phase6: 1; phase4: 3; phase4b: 2; phase5: 2);
  - audits (INFO or PASS): no failures in the counts.
- **Malformed counts:** `totals_ok` greater than `totals`, or one without the other.
- **Inconsistent FAIL entries:**
  - a FAIL with exit 0, no failing test, fully positive counts and no failure reason;
  - an `exit N` reason that differs from the recorded exit, or a non-zero exit not stated;
  - "stopped at a failed test" without a failing test name;
  - duplicate reasons.

### 49.2 What stays valid
- **Legitimate partial summaries** (a prefix of the run order whose last entry is the first FAIL, or a run cut short) are **DIAGNOSTIC**.
- **Audit INFO semantics** are unchanged: INFO is allowed only for `r0-audits` and is never passing.
- **PASS classification** additionally requires the **complete summary in exactly the trusted order**.

### 49.3 Tests
- **`SummaryConsistency` (8 tests):**
  - valid complete and partial summaries;
  - duplicates, order, after-FAIL;
  - PASS/INFO with a non-zero exit;
  - 9 count violations against the runner's requirements;
  - 6 FAIL inconsistencies;
  - classification by order;
  - a **round trip**: entries built exactly as `emulator_runner` records them (passing run, stopped run, crashed run, partial client totals, audit failure) are accepted;
  - order and counts derived from the trusted runner.
- **`EvidenceClass`:** updated to runner-shaped summaries, plus one new legitimate partial DIAGNOSTIC case.
- **C1 patch:** regenerated (only `evidence_publish.py` differs), with the review table and manifest refreshed.


## 50. Revision 30: cross-filesystem-safe binary installation (proposal only)
**Source:** ChatGPT comment 7530375746. Owner-authorized narrow correction after the **independent owner regression run** at `68d7f1d`. That run used a restricted non-admin WSL account, a cleared environment and a loopback-only namespace, with the C1 hash matching.
- **Result:** 380 tests reported, **1 skipped, 1 error**, exit 1.
- **The error:** `Binaries.test_install_verified` failed at `fetch_binaries.py:195 os.replace(path, dest)` with **EXDEV**. The download was staged in `$HOME` (ext4) and the destination was a `/tmp` (tmpfs) directory.
- **With `TMPDIR` on the same filesystem:** the 79 tests passed.

No unrelated redesign. **Not authorized:** PR/merge, dispatch, activation, environment creation, settings/IAM/secret changes, deployment.

### 50.1 Defect and fix (`ci/fetch_binaries.py`)
- **Defect:** `download()` always staged in `$HOME`, then `install()` used `os.replace` into the destination. That is a rename that cannot cross filesystems. The same pattern also left downloaded files in `$HOME`, and partial files were never removed.
- **Fix (`install_one`):**
  1. **Refuse an existing destination** before any download, so nothing is overwritten.
  2. **Create an exclusive staging directory next to the destination:** `mkdtemp(prefix=".darts-stage-", dir=<destination parent>)`, mode 0700, on the **same filesystem**. Refuse if `st_dev` differs.
  3. **Download into it,** verifying sha256 and size while streaming.
  4. **Re-hash the staged file** (sha256 and size) and compare with the reviewed values **before publication**.
  5. **Publish atomically without overwriting:**
     - a file uses `link(2)`, which fails with EEXIST and never replaces, then the staged name is unlinked;
     - an archive is extracted completely inside the staging directory, the destination is re-checked as absent, then `rename(2)` within the same filesystem. The parent is writable only by the sandbox user, and no other sandbox process runs during acquisition (`ci_run.sh`).
  6. **On every failure:** the staging directory is removed with all partial files, and the destination stays **absent**. Publication errors (including EXDEV, should it ever occur) fail closed with exit 2.
- **Hash-only downloads** (`candidates`, the option B `compare`) now write **no file at all**.
- **`os.replace` is no longer used.**

### 50.2 The skipped test (identified; no safety check bypassed)
- **The test:** `tests/test_ci.py` `Isolation.test_on_real_builds_if_present`. It runs the I4 tool `env_isolation_check.py` against a **locally built staging site** at `/tmp/stgt/dist`, and skips when no such build exists. The owner's clean environment has none; Claude's container still has one from an earlier session, so there it runs.
- **What it is not:** a gate or a bypass. It is optional extra coverage, and no safety check depends on it.
- **The real gap:** in a clean environment `env_isolation_check.py` has **no unit test** of its own. A fixture-based test would close that gap. It is **not added here** (outside this correction); it is a proposed follow-up.
- **New conditional skip:** `CrossDevice.test_real_cross_device_if_available` skips only when the machine has no second writable filesystem. Its mocked counterpart, `test_no_cross_device_rename`, always runs.

### 50.3 Tests
**`CrossDevice` (7 tests):**
- staging is created next to the destination, nothing goes to `$HOME`, and `os.replace` is absent;
- a **real cross-filesystem install** (tmpfs vs ext4 here);
- a whole-archive publication;
- **failure paths:**
  - download mismatch;
  - staged bytes changed;
  - destination appeared (EEXIST, not overwritten);
  - EXDEV at publication (file and archive);
  - an unsafe archive;
  - a mid-stream connection reset (partial file removed).

  In each case the destination is absent and no staging or partial file remains.
- **no overwrite** before any download;
- **hash-only** downloads write nothing.

`Binaries.test_mismatch_installs_nothing` now asserts destination absent and nothing left behind; the parent directory may exist.

**Reproduced locally:** with `HOME` on tmpfs and `TMPDIR` on ext4, and the reverse, the `CrossDevice` and `Binaries` suites pass in both layouts.


## 51. C1.1: A1 incident 1 correction P1–P5 (proposal only)
**Source:** owner approval 7532113383 and the review requirements in 7532056100. **Implementation and evidence:** `activation/C1.1-IMPLEMENTATION.md`. **Patch for `main`:** `c1/C1.1-review.diff` (base `17943c7`, 12 files).

**What changed:**
- **P1:** the trusted tools move to `/usr/lib/darts-ci`.
- **P2:** a read-only preflight runs before any system change.
- **P3:** commands are called by absolute path, and the root execution closure is verified.
- **P4:** every sandbox step sees a read-only system, proved by I15.
- **P5:** a partial setup is reported with a stage line.

**What did not change:** no existing check is relaxed. The gate, permissions, targets and evidence classification are unchanged. **A1 remains FAIL** until a new approved run.


## 52. C1.1 Revision 2: H1 regression tests (test-only) and the security backlog
**Source:** owner approval 7533512745, which accepts 7533126231.

**Tests added** (`tests/test_ci_tests.py`):
- **`OnlineInvariant`:** the actual step order and modes, parsed from both workflows; the online tool allowlist before and after the first package-code step; the command allowlist of the online runner modes, read from `emulator_runner.py`'s AST; no other command after sandbox setup.
- **`PostPackageTools`:** `fetch_binaries.py` imports no subprocess/runpy/importlib/ctypes/pickle and reads no home or environment configuration (AST). `candidates` and `compare` are run under `/usr/bin/python3 -I -S` with an audit hook in a **hostile home**: planted shadow modules, `.pth`, `sitecustomize`/`usercustomize` and config files. Nothing is spawned, executed or imported from the home.
- **`UntrustedDiscovery`:** URL, redirect, structure and path/link handling of the untrusted `discovered.json`.

**Runtime:** unchanged. `c1/C1.1-review.diff` keeps the same sha256.

**Deferred hardenings H2, H2b, H3, H4 and H5:** recorded in `SECURITY-BACKLOG.md`.

## 53. C1.1 Revision 3: D1 and D2 (runtime corrections; proposal only)
**Source:**
- owner approval 2026-12-08 (`7533967065` review, approval comment on issue #10);
- re-confirmed by the owner on 2026-12-11 (communication log #27, item 6).
- Base: `da9fddc`. No merge, PR, dispatch, activation, settings change or C2.

**D1 (`ci/ci_isolation_check.py`, `_userns`):**
- **What changed:** the forked child is wrapped in `try: _userns_child() finally: os._exit(2)`. Any unexpected exception in the child now ends it as *inconclusive*, and it never continues the parent's code.
- **Regression test:** `ReadOnlyCheck.test_userns_child_never_continues`, using a real fork with an injected `RuntimeError`. Only the parent's pid is recorded, and the result is 2.

**D2 (`ci/sandbox_fs.py`, `check()`; also used by I15):**
- **Writable entries:** every writable `mountinfo` entry, whether visible, stacked under another, or moved, must be an allowlisted mount with its required properties. Otherwise the check reports "writable mount outside the allowlist" or "unexpected writable mount at an allowlisted path".
- **Visible mount:** at each allowlisted path and at `/`, the mount is identified by mount id from `/proc/self/fdinfo` (`visible_mounts()`), never by mountinfo order. An unidentifiable path counts as a problem (fail closed).
- `parse_mountinfo()` now also returns the mount id.
- **Regressions** (`SandboxFs`):
  - `test_normal_construction_stacked_ro_under_allowlist`;
  - `test_hidden_or_moved_writable_mounts`: a hidden writable entry outside the allowlist; a moved writable mount keeping its older id; a moved non-tmpfs mount at `/tmp` with the visible id; visibility unknown or belonging to another path;
  - `test_visible_mounts_real`.
- The former assertion "only the visible (last) mount counts" is replaced by the stricter rule.

**Patches** (regenerated by the same method; the generator reproduces the previous patches byte-for-byte from `da9fddc`):
- `c1/C1.1-review.diff` sha256 `2f7d2c4858bbfaed16c24335d69feb8b70d8e02c4cf408d7c5fd8816c38827fd` (base main `17943c7`).
- `c1/C1-review.diff` sha256 `f7fb6f5367e7d5aec56f8e9f1d9365e3e29775d6bfba2fff5f60faa8709cb8cd`.
- The C1.1 patch also applies cleanly to the current main `70215c3`. Main has changed since `17943c7` only in `index.html` and the retention test.

**Unchanged:** the H2–H5 backlog, gates, permissions, triggers, pins and evidence classification.
