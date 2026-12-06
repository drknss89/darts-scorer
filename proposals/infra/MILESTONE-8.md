# Milestone 8: consolidated non-production infrastructure (proposal; nothing executed)

> **Revision 3 (Milestone 8 review of `98c7d7f`): see `REVISION-3.md`, which supersedes sections 2.1, 2.3, 2.4, the STG rows of 3, 4, step 5 of 6, 7 and the rules part of 8.** In particular there is no longer a rules-reader identity, and no staging data access is described as accepted.

## 1. Reconciliation with completed milestones
| Done | Effect on this design |
|---|---|
| M6 production ruleset 28885379 + CODEOWNERS on `main` | Trusted workflows and `.github/ci` on `main` can only change through a PR that Ryan approves. `job_workflow_ref == …@refs/heads/main` therefore binds every privileged CI identity to owner-reviewed code |
| Identity separation (`drknss89-claude` write; ChatGPT not a collaborator; no owner app/PAT tokens) | Pushes to STG/SEC branches by Claude can run only trusted logic; no automation can approve its own PRs |
| M7: no staging secret, no user-managed keys in STG | Nothing to retire. Retiring the never-run `deploy-staging.yml` is just a file removal on the staging branches |
| SEC Hosting automation (`sec-hosting-deploy.yml`, pool `github-actions-security`) | **Untouched.** The setup tool never modifies it, and `verify` asserts it equals the pre-run snapshot |
| Evidence branch `evidence/issue-10-ruleset-trial` | Included in the proposed non-production ruleset (`refs/heads/evidence/**`) |
| Full-SHA enforcement off (Pages) | Unaffected. Our actions are SHA-pinned; reusable-workflow calls by `@main` are allowed by the policy |

## 2. Changes since the reviewed proposal (`c678918`)
1. **STG compatibility uses the ACTUAL rules.**
   - New job `attest` (identity `github-stg-rules-reader`, custom role `dartsRtdbRulesReader` = `firebase.projects.get` + `firebasedatabase.instances.get`, read-only) reads the live staging rules.
   - It names them **only** from trusted evidence: the last successful `stg-rules` deployment, or owner-reviewed baselines in `rules-known-states.json` v2. The baselines are the observed original plus transitional/final @ `e034d14`, the pinned contents `staging-rules.sh` publishes.
   - It passes on only `class` + `hash`. The Hosting identity never gets database access.
   - A `reattest` job fails loudly if the rules changed during the deploy.
2. **Routine STG Hosting is automatic** (no human approval) because of 1. Approvals remain for rules deploys, production, IAM and destructive actions.
3. **Rules-deploy recovery** (`rules_deploy.py`): every outcome is resolved by **reading** the live rules, never by the write status.
   - **Ambiguous write** (timeout, 5xx) → re-read.
   - **Rejected write** → re-read confirms nothing changed.
   - **Malformed reads** (3 tries) → restore + verify.
   - **Interrupted earlier run** (live equals the target of a newer failed run) → STOP with diagnosis.
   - **External change** → STOP.
   - **Failed restore** → **`NOT RECOVERED: ACT NOW`**, exit 3.
   - Exit codes: 0 ok, 1 stopped/unchanged, 2 restored and verified, 3 not recovered. Recovery is reported only after a verified read.
4. **Concurrency:** the STG Hosting jobs and the STG rules deploy share the group `stg-shared-database`; SEC rules use `sec-database`.
5. **Fewer manual GitHub settings:** only `sec-rules` and `stg-rules` need configuration (Ryan as required reviewer, one deployment branch each). Every other environment name is still enforced by the WIF condition and needs no settings (GitHub creates it on first use, without protection, which is acceptable because it gates nothing).

## 3. Exact Google change inventory (`darts_infra.py apply`, STG + SEC only)
`setup/PLAN-INVENTORY-mock.txt` is the `plan` output against the mock: **34 changes** (revision 3; was 38 with the reader identity). On the real projects, `plan` prints the real list; APIs that are already enabled are skipped.

| Project | Created |
|---|---|
| darts-scorer-staging | APIs if missing; roles `dartsRtdbRulesDeployer`, `dartsReadOnlyVerifier`, **`dartsRtdbRulesReader`**; pool `github-stg` + provider `github`; SAs `github-stg-hosting`, `github-stg-rules`, `github-stg-verify`, **`github-stg-rules-reader`**; one project role binding each; `workloadIdentityUser` bound to environment principal sets only |
| darts-scorer-security | APIs if missing; roles `dartsRtdbRulesDeployer`, `dartsReadOnlyVerifier`; pool `github-sec-ops` + provider `github`; SAs `github-sec-rules`, `github-sec-verify` |
| darts-scorer-c9db4 (LIVE) | **nothing**: read-only isolation evidence; every write refuses its id and number |

**WIF condition (STG):** repository id **AND** one of:

| Environment | Event | Ref | Trusted workflow (`job_workflow_ref`) |
|---|---|---|---|
| `stg-hosting-live` | push | `staging/live` | `trusted-stg-hosting.yml@main` |
| `stg-hosting-preview` | push | `staging/security-hardening-v1` | `trusted-stg-hosting.yml@main` |
| `stg-rules-attest` | push | either STG branch | `trusted-stg-hosting.yml@main` |
| `stg-rules` | push | `staging/security-hardening-v1` | `trusted-rules-deploy.yml@main` |
| `stg-verify` | dispatch or schedule | `main` | `env-verify.yml@main` |

**WIF condition (SEC):**

| Environment | Event | Ref | Trusted workflow |
|---|---|---|---|
| `sec-rules` | push | `security-hardening-v1` | `trusted-rules-deploy.yml@main` |
| `sec-verify` | dispatch or schedule | `main` | `env-verify.yml@main` |

## 4. IAM and data access
| Identity | Role | Data access | Gate |
|---|---|---|---|
| `github-security-deployer` (existing) | Hosting Admin | none | unchanged |
| `github-stg-hosting` | Hosting Admin | none | trusted workflow; automatic |
| `github-stg-rules-reader` | `firebase.projects.get`, `firebasedatabase.instances.get` | **read** of STG rules **and data** (unavoidable: no rules-only permission) | trusted workflow; automatic; token 5 min; outputs only hash + class |
| `github-sec-rules` / `github-stg-rules` | + `instances.list`, `instances.update` | **read/write** of that one database | trusted workflow + **Ryan's approval** |
| `github-sec-verify` / `github-stg-verify` | IAM/WIF/Hosting/Firebase metadata only (no `instances.get`, no `firebaseauth.*`) | none | trusted workflow on `main`; read-only |

**Superseded (revision 3):** the reader identity is removed; attestation is credential-free. Residual data access per identity and decision D1: `REVISION-3.md`, Finding 1.

**To prove at implementation (no escalation if it fails):**
- `instances.get` alone can read `/.settings/rules.json`. This is a read, so it is proven on STG directly.
- The verifier gets 401/403 on rules and data.
- The rules deployer is sufficient (SEC first).

## 5. GitHub changes (each a separate approval)
| # | Change | Who | Side effects |
|---|---|---|---|
| G1 | Environments `sec-rules` (branch `security-hardening-v1`) and `stg-rules` (branch `staging/security-hardening-v1`): required reviewer **drknss89**, admin bypass off | Ryan (Settings → Environments) | none |
| G2 | PR to `main`: `.github/workflows/{trusted-stg-hosting,trusted-rules-deploy,env-verify}.yml` + `.github/ci/*` | Claude opens, Ryan approves | **one Pages build/deploy of unchanged content** (`.github` is not published) |
| G3 | SEC: `rules.yml` + `rules/deploy-target.json` on `security-hardening-v1` | Claude push | **also triggers the existing SEC Hosting deploy (same content redeployed)**; the rules job waits for approval |
| G4 | STG: create `staging/live` at `bc8be69`; add `stg-hosting.yml` + `firebase.stg.json`, remove `deploy-staging.yml` on `staging/live` and `staging/security-hardening-v1` | Claude push | first automatic STG Hosting deploy (attested) |
| G5 | Non-production ruleset `nonprod-branches.json` (incl. `evidence/**`) | Ryan import | none; Claude can no longer force-push or delete those branches |

## 6. Sequence and approval boundaries
1. **Approve this design** (ChatGPT + Ryan).
2. **Cloud Shell (Ryan):** `inspect` → `plan` (paste) → **approval** → `apply` → `verify --run <id>` (expect PASS).
3. **G1** (Ryan) and **G2** (Ryan approves the PR); then the first `env-verify` run (dispatch by Ryan, or wait for the schedule).
4. **G3:** SEC rules deploy → **Ryan approves** in `sec-rules`. This proves the rules role on SEC's deny-all database. **Stop and report.**
5. **G4:** STG attest + Hosting. The first runs prove the reader permission (read-only) and the compatibility gate. **Stop and report.**
6. **STG rules** only when Ryan chooses transitional/final.
7. **G5** non-production ruleset.

**Automated after setup (no Ryan):** STG Hosting on pushes to `staging/live` and `staging/security-hardening-v1`; attestation; weekly verification; SEC Hosting (unchanged).

**Always Ryan:** production PRs; `sec-rules`/`stg-rules` approvals; IAM/WIF changes (Cloud Shell); rulesets; credentials; destructive actions.

## 7. Risks
| Risk | Mitigation | Residual |
|---|---|---|
| A compromised automation account pushes a malicious STG branch | It cannot change trusted code (`main` needs Ryan); the build job has no credentials; artifact digest, manifest and isolation checks; site and channel allowlist | A defaced *staging* site, detectable |
| The reader identity's data read | Read-only, STG only, trusted code only, 5-minute token, outputs only a hash | An accepted, documented data-read capability |
| Rules change between attest and deploy | Shared concurrency group + `reattest` FAIL | The window is noticed, not prevented |
| `instances.get` insufficient for rules read | The proof step stops; no automatic widening | STG Hosting stays manual-approval until resolved |
| Setup interrupted | Manifest + resume + ownership-checked rollback (tests: crash at 1/4/6/9/15 writes) | — |
| Vendor app installation permissions | Screenshot evidence; repo-scoped installations | Vendor trust |

## 8. Rollback
- **Cloud:**
  - `darts_infra.py rollback-plan --run <id>` (prints) → `rollback --run <id>`. It removes only this run's tagged resources and added bindings.
  - **Emergency:** `providers disable` (new tokens stop; issued tokens expire within 5 minutes).
- **GitHub:** revert PR on `main` (Ryan approves); delete the environments; disable the non-production ruleset.
- **Hosting:** `hosting_deploy.py rollback --version <replaced> --expect-current <new>`, or `firebase hosting:clone`.
- **Rules:** revert commit through tests + approval. The tool restores automatically on a failed verification. Exit 3 means manual action using the `before` hash.

## 9. Tests: local/mocked only, NOT infrastructure verification
- **`tests/run_all.sh`: 89 tests, all passing.**

  | Suite | Tests |
  |---|---|
  | setup tool (fake gcloud) | 32 |
  | CI tools (127.0.0.1 mock) | 42 (10 new) |
  | workflow steps / static | 6 |
  | GitHub inspection | 9 |

- **New in this revision:**
  - ambiguous write that took effect → success;
  - ambiguous write without effect → verified unchanged;
  - wrong state after write → restored and verified (exit 2);
  - malformed verification reads → restored (exit 2);
  - failed restore → NOT RECOVERED (exit 3);
  - interrupted previous run diagnosed;
  - attestation by baseline and by last deployment;
  - unknown / unreadable / denied / GitHub-failure → UNVERIFIED;
  - re-check detects change;
  - state-based compatibility matrix;
  - constants of the verifier equal the setup tool (incl. `ROLES_FOR`).
- **Not tested locally:**
  - real WIF claim acceptance;
  - real IAM sufficiency (`instances.get` for rules);
  - Firebase REST behaviour;
  - GitHub environment approvals;
  - Pages behaviour.

  These are covered by the staged proofs in section 6.
