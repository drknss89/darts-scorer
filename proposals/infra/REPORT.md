## Infrastructure preparation, revision 2 (corrections), issue #10

**Nothing was executed against any real environment.**
- No GitHub setting, IAM, Firebase, rules, Hosting, mailer or credential change.
- No workflow activated.
- The only writes are this report and the docs-only branch `proposal/infra-automation`. Every file there is under `proposals/infra/`; there is no `.github/` path.

Tags: ✅V = verified by me; 🟡A = assumption, proven only at implementation; ⛔N = cannot be inspected from this session.

### 1. Executive summary
1. **Two automations act as Ryan today, not one** (✅V).
   - On this repository, both Claude (GitHub App `claude`) and ChatGPT (GitHub App `chatgpt-codex-connector`) act as `drknss89`.
   - ChatGPT opened issues #1–#10 and PRs #1–#5, and posted 12 comments on #10.
   - So no GitHub rule can tell Ryan from either automation, and production approval is not technically personal today.
   - **The fix covers all automation:**
     - CODEOWNERS = Ryan only, plus a `main` ruleset requiring a code-owner approval that isn't from the last pusher.
     - Claude on its own **collaborator** machine account.
     - ChatGPT on its own **non-collaborator** account: public repo, so it can still read and comment, but its approvals carry no weight.
     - Ryan revokes both apps' authorisations on his own account.
   - Compatibility is mostly established from documentation. The parts that need Ryan are listed (§3).
2. **The setup tool is rewritten in Python and fails closed** (`setup/darts_infra.py`).
   - Every gcloud answer is classified **OK / NOT_FOUND / DENIED / ERROR**.
   - Only explicit `NOT_FOUND` counts as absence. Lists count as empty only when the command succeeded and returned a well-formed list.
   - Any unverifiable required item **blocks** `apply` (exit 2) and fails `verify`.
   - **Durable manifest:** the pre-run inventory, every operation with its state, tags on created resources, resume after interruption.
   - **Rollback** reverses only this run's own changes, and refuses to touch anything without this run's tag.
3. **Exact verification throughout:**
   - Pools, providers, attribute mapping, condition, issuer, audience, enabled state.
   - Exact role and permission sets; exact impersonation principals and binding conditions; keys.
   - Pagination is followed to the last page.
   - Direct allow policies are explicitly separated from inherited and effective access.
4. **No secret-bearing permission.**
   - `firebaseauth.configs.get` is removed: the auth admin API also returns OAuth client secrets.
   - Authentication is checked only through the **public** endpoints the web client already uses (web API key, no IAM). Provider switches are best-effort and documented.
   - Every other verifier permission was reviewed (§5).
5. **Privileged CI is bound to trusted workflow definitions, not branch names.**
   - Every new Workload Identity condition requires `job_workflow_ref == <trusted reusable workflow>@refs/heads/main`, in addition to repository id, ref, event and GitHub environment.
   - The trusted tools are checked out at the exact `job_workflow_sha`.
   - Caller branches build and test **without** credentials. Credentialed steps run only trusted, standard-library Python: no npm, no caller scripts.
6. **Rules deploys are bound to the database and to evidence.**
   - The "currently live" rules are established from the last *successful* deployment record, or a trusted baseline. Anything else blocks with no write.
   - Single-process check → publish → verify, with automatic restore on a failed verification.
   - Exact tested bytes only; one deploy per database; environment derived from the trusted side.
   - **SEC proof first.**
7. **STG Hosting:**
   - Two explicit targets.
   - **The shared-database compatibility safeguard is kept** and enforced before any credential exists. Both Hosting environments need Ryan's approval.
   - REST deployer: an existing preview channel is updated, never created.
8. **Mailer:** confirmed exposure, unconfirmed abuse. Read-only checklist for Ryan, with containment for both scenarios (`MAILER-CHECKLIST.md`).
9. **Tests:** 70 local and mocked tests, all passing (§6). They are **not** real-infrastructure verification.

### 2. Response to each correction
| # | Requested | Done |
|---|---|---|
| 1 | Independent identities, all automation | §3: findings, compatibility, migration order, residual credentials; CODEOWNERS + ruleset make Ryan's approval the only one that counts |
| 2 | Fail-closed script | Python rewrite: no `\|\| true`, no process substitution, no suppressed errors. 5 result states (§6 tests T-inspect) |
| 3 | Exact IAM/WIF verification | `verify` + `ci/verify_env.py`: exact sets, conditions, mapping, issuer, audience, state, keys, pagination; scope stated |
| 4 | Auth secrets | Permission removed; public endpoints only; admin check only by Ryan on demand |
| 5 | Manifest and rollback | `~/darts-infra/runs/<run>/manifest.json` (0600, in a 0700 dir), resume, ownership-checked rollback, token-expiry note |
| 6 | Rules safeguards | §4.3: binding, integrity, evidence-based expected state, concurrency, exact tested bytes, trusted workflow, approval before credentials |
| 7 | STG Hosting | §4.2: exact branches/channels, trusted workflow, concurrency, credential isolation, allowlist, compat safeguard, rollback by version |
| 8 | Mailer | `MAILER-CHECKLIST.md` (§8) |
| 9 | Manual checklist | §9, split by type, with dependencies instead of time estimates |
| 10 | Tests | §6 |
| 11 | Boundaries | Respected (§13) |

### 3. GitHub identity compatibility findings
**What runs as whom today (✅V, this repository's API):**

| Actor | Evidence | Acts as |
|---|---|---|
| Claude | issue comments `performed_via_github_app: claude`; `GET /user` = `drknss89`; merged PR #12 (`merged_by: drknss89`); repo `permissions.admin: true` | **drknss89 (admin)** |
| ChatGPT / Codex | issues #1–#10, PRs #1–#5 and 12 comments on #10 `performed_via_github_app: chatgpt-codex-connector`, user `drknss89` | **drknss89** |
| PR #1–#5 merges | `merged_by: drknss89`; who pressed merge (Ryan or Codex) cannot be told apart | ambiguous |

**Consequence:** with today's setup, a "Ryan approval" or a merge by `drknss89` may come from either automation. The production mechanism must therefore move **all** automation off Ryan's identity.

**Can Claude's integration use a separate, non-admin account?**
- Claude's GitHub App acts with *user access tokens*. GitHub limits a user access token to resources both the user and the app can access.
- Anthropic's docs say a cloud session can access any repository the connecting GitHub account can see. Project threads additionally need the Claude GitHub App installed on the repository, and it already is, on Ryan's account.
- So a collaborator account connected to Claude should reach this repository with write rights and **no admin** (personal-repository collaborators never get admin).
- 🟡A until proven: the claude.ai connector accepting a second GitHub account for the same claude.ai user. If it doesn't, the alternative is a separate claude.ai login for the machine account.
- **Capabilities kept:** clone, push branches, open PRs, comment, read Actions, merge *after* Ryan's approval.
- **Capabilities lost on purpose:** admin, bypass, approving its own pushes, deleting protected branches.
- **Ownership or admin required by the integration?** No for using it. Installing the app on the repository is an owner action that is already done.
- **Existing sessions:** this session holds Ryan's credentials. Whether a running session keeps them after Ryan revokes the authorisation is ⛔N. GitHub returns `401` to an app using a revoked user token. So: finish or close sessions, revoke, then start new ones.

**ChatGPT:**
- Its role is plan, review and comment. The repository is public, so a GitHub account that is **not a collaborator** can read everything and comment on issues and PRs.
- Its PR approvals would not count toward required approvals (only reviewers with write access count), and it can never be an environment reviewer.
- If ChatGPT/Codex must push code, it gets its own collaborator account like Claude's. CODEOWNERS then prevents the two automation accounts approving each other's PRs.
- Whether its connector can use a second account is ⛔N (OpenAI side). Ryan checks it in ChatGPT's connector settings before anything is revoked.

**Restricted GitHub App alternative:**
- A Ryan-owned app with minimal permissions is good for CI, but Claude's and ChatGPT's connectors use their vendors' apps and cannot use a private app's key.
- The equivalent restriction is the machine account (+ CODEOWNERS + rulesets).
- For Claude Code CLI sessions, a fine-grained token of the machine account limited to this one repository is a narrower option (🟡A for claude.ai).

**Credentials that could keep admin after migration (Ryan checks; ⛔N to me):**
1. User authorisations of the Claude and ChatGPT apps on **Ryan's** account (8-hour tokens plus refresh tokens) → revoke in Settings → Applications → Authorized GitHub Apps.
2. **Installation permissions** of both apps on Ryan's account. These act as the app itself, not as a user. If they include *Administration*, an app could change settings → check them with `github-settings.sh show` (lists each installed app's permissions) and remove the repository from any app that doesn't need it.
3. Classic or fine-grained personal access tokens, OAuth apps, SSH keys on Ryan's account; deploy keys on the repository (`show` lists deploy keys).
4. The `gh` token Ryan would create in Cloud Shell for `github-settings.sh` → `gh auth logout` afterwards.

**Recommended mechanism (all automation):**
- `.github/CODEOWNERS` = `* @drknss89` (merged via PR first).
- **Ruleset "LIVE production: main":** PR required; 1 approval; **code-owner review required**; approval of the most recent push required; stale approvals dismissed; no deletion; no force push. Admin bypass for PRs only, so Ryan can always merge or revert. Ryan stays owner and can edit or disable rulesets: **no lockout**.
- **Ruleset "Protect non-production, backup and evidence branches":** no deletion or force push.
- **Environments** with Ryan as the only reviewer for anything credentialed except read-only verification.

**Limit:** whoever holds a token *as Ryan* can still approve as Ryan. The mechanism is only as strong as step 2 of §9 (revocations). That is why it comes first and is verified (§11).

### 4. Revised scripts and workflow definitions (full code in the next comments and on the branch)
#### 4.1 `setup/darts_infra.py` (Cloud Shell, run by Ryan)
- **Modes:** `inspect | plan | apply [--resume RUN] | verify [--run RUN] | rollback --run RUN | rollback-plan --run RUN`.
- **Fail-closed:**
  - DENIED/ERROR/malformed output → `UNVERIFIED`; any required `UNVERIFIED` → exit 2; `plan`/`apply` refuse.
  - Only an explicit `NOT_FOUND` or 404 status word counts as absence. "command not found", network, quota and generic errors are `ERROR`.
  - A malformed list entry invalidates that project's whole inventory.
  - Inherited policy: a project with a parent folder or organisation is `UNVERIFIED` for inherited IAM.
- **What it creates (STG and SEC only; production is read for isolation evidence and every write refuses production):**
  - APIs if missing.
  - Custom roles `dartsRtdbRulesDeployer`, `dartsReadOnlyVerifier`.
  - Pools `github-stg`, `github-sec-ops`, each with provider `github`.
  - SAs `github-stg-hosting`, `github-stg-rules`, `github-stg-verify`, `github-sec-rules`, `github-sec-verify`.
  - Project role bindings; `workloadIdentityUser` bindings to one or two GitHub-environment principal sets.
- **Never modifies pre-existing resources:**
  - A same-named SA that existed before → STOP, unless already exactly configured (then nothing to do).
  - A role or provider with different content → STOP. A deleted or tombstoned name → STOP.
  - A permission not allowed in custom roles → STOP (no substitution).
- **Manifest:** written *before* each write (`started`) and after it (`done`/`failed`), atomically. Holds the pre-run snapshot (local only: it holds IAM data). Resources carry `darts-infra:<run>` in their description.
- **Resume:** plans against a fresh inventory. Anything that appeared since the pre-run snapshot must carry this run's tag, otherwise STOP.
- **Rollback:** newest first, re-runnable.
  - Bindings are removed only if absent from the pre-run snapshot.
  - SAs, providers, pools and roles are deleted only if they still carry this run's tag. Ownership unreadable → STOP.
  - APIs it enabled are left enabled (harmless).
  - **Tokens:** disabling or deleting a provider or SA stops *new* token exchanges. Access tokens already issued stay valid until they expire. All proposed tokens last ≤ 300 s, so wait 5 minutes for full effect.
- **WIF conditions (exact):**
  - **STG:** repository id `1447799420` AND one of:
    - `stg-hosting-live` + push + `refs/heads/staging/live`
    - `stg-hosting-preview` + push + `refs/heads/staging/security-hardening-v1`
    - `stg-rules` + push + `refs/heads/staging/security-hardening-v1`
    - `stg-verify` + `refs/heads/main` + dispatch/schedule
  - **SEC:** repository id AND one of:
    - `sec-rules` + push + `refs/heads/security-hardening-v1`
    - `sec-verify` + main + dispatch/schedule
  - **Every branch** also requires `job_workflow_ref` = the matching trusted file at `refs/heads/main`.
  - **Mapping:** subject, repository_id, environment, ref, event_name, job_workflow_ref.
- **The existing SEC Hosting pool, provider and deployer are untouched,** and `verify` asserts they are identical to the pre-run snapshot.

#### 4.2 STG Hosting
- **`workflows/caller/stg-hosting.yml`** (on `staging/live` and `staging/security-hardening-v1` only):
  - Builds with **no credential**.
  - Writes a per-file SHA-256 manifest + the Hosting config, uploads them as an artifact.
  - Calls `trusted-stg-hosting.yml@main`.
- **`workflows/main/trusted-stg-hosting.yml`:**
  - Environment `stg-hosting-live` / `stg-hosting-preview` (both: Ryan reviews); concurrency `hosting-darts-scorer-staging`.
  - **Checks, all before any credential:**
    - Tools checked out from main.
    - OIDC claims including `job_workflow_ref` and `job_workflow_sha == tools commit`.
    - The artifact of **this run** downloaded with digest verification; manifest hash = the build job's output; every file hash; file allowlist (11 files); config = the manifest's.
    - Isolation check.
    - `stg_compat.py`: the shared-database rules state must suit this client:
      - live (older client): original or transitional;
      - preview (V1 client): transitional or final;
      - state = the rules file of the last successful `stg-rules` deployment, or "original" if none.
  - Then a 300 s token for `github-stg-hosting`, used only by `hosting_deploy.py`.
- **`ci/hosting_deploy.py`** (Hosting REST API, standard library):
  - Allowlist `darts-scorer-staging`: `live`, `security-v1` (14-day TTL as today).
  - Preview channel must already exist; it is never created.
  - Uploads only the hashes the server asks for; finalize; release.
  - Confirms the channel now serves the new version.
  - Never sends the token to a host outside `firebasehosting`/`upload-firebasehosting.googleapis.com`.
  - Records the replaced version.
  - `rollback` re-releases a FINALIZED version of the same site only, and only if the channel still serves the expected version.
- **Served checks:** byte equality for 6 files, isolation check on the served files, `X-Robots-Tag`.

#### 4.3 Database rules
- **`workflows/caller/rules.yml`** (on `security-hardening-v1`; later `staging/security-hardening-v1`; push on `rules/**`):
  - Emulator suite `npm run rules` (S1–S12 on final **and** transitional).
  - Regenerated files must equal the committed files.
  - `deploy-target.json` must be exactly `{env, file}` for the branch.
  - Outputs the SHA-256 of the **exact target bytes tested**.
- **`workflows/main/trusted-rules-deploy.yml`:**
  - Environment `sec-rules` / `stg-rules`. **Ryan approves before the job starts, so no credential exists until tests and approval are done.**
  - Concurrency `rtdb-rules-<instance>`.
  - Tools from main at `job_workflow_sha`; caller rules checked out as data only.
  - 300 s token with `firebase.database` scope.
  - **One trusted Python step holds the token.**
- **`ci/rules_deploy.py release`:**
  - **Binding:** environment → project and instance from the trusted map only, and must match the caller ref (no cross-environment release). Production cannot be named.
  - **Integrity:** the target bytes must hash to the tested value; symlinks refused; must be a rules document.
  - **Expected live state from evidence:** the rules file of the newest deployment of this environment whose latest status is `success` (all pages; any GitHub API failure → STOP), or else a trusted baseline (`ci/rules-known-states.json`: SEC locked-mode deny-all; STG = the 2026-12-03 observed staging rules).
  - **The live rules must canonically equal that state.** Otherwise STOP with no write: an unexpected change, a stale record, or a manual edit.
  - **Publish → read back → compare.** On mismatch, restore the exact pre-deploy text (already proven to be a known state) and verify the restore.
  - **The "backup"** is the pre-deploy state itself, identified by hash and provenance (git commit or trusted baseline). It is never uploaded as a public artifact. Rules text is never logged; only hashes, state names, run id and attempt appear in the job summary.
  - **Rollback** = release the previous file through the same path (tests + approval), or Ryan's existing `staging-rules.sh` for STG.
- **Trusted workflow binding:** WIF requires `job_workflow_ref` = `trusted-rules-deploy.yml@refs/heads/main`. Changing that file needs Ryan's code-owner approval on main. Branch and environment names alone are not relied on.
- **Data access, unavoidable (stated, not hidden):**
  - Realtime Database permissions are instance-level (`firebasedatabase.instances.*`). There is no rules-only permission.
  - The rules identity can therefore read and write all data in its one non-production database during its 5-minute token.
  - The custom role removes create/delete/disable/reenable/undelete.
  - Whether exactly `get/list/update` suffice is **proven in SEC first** (and that the verifier gets 401/403 on rules and data). STG equivalents are not activated before that. No automatic escalation.

#### 4.4 Verification: `workflows/main/env-verify.yml` + `ci/verify_env.py`
- Read-only, 300 s token, weekly or on dispatch; SEC and STG.
- **Checks:** exact as in §4.1, paged, five-state, **direct allow policies only** (inherited/deny/effective access stated as not evaluated).
- **Auth:** public endpoints (§5).
- **Deployed rules:** not here by design.
- **Public-log safety:** addresses redacted; no tokens; no secrets. A secret-looking field in an auth response → FAIL without printing it.

#### 4.5 `github-settings.sh` (optional, by Ryan)
- `show`: rulesets, environments, collaborators, **secret names**, deploy keys, **installed apps and their permissions**.
- `apply`: refuses unless CODEOWNERS is on main. Creates the two rulesets (code-owner review on) and six environments (exact branches; Ryan as the only reviewer on all four credentialed deploy environments).

### 5. Exact IAM permission matrix
| Identity (keyless, ≤300 s tokens) | Project | Role | Data access | Impersonable only by |
|---|---|---|---|---|
| `github-security-deployer` (existing, unchanged) | SEC | Firebase Hosting Admin | none | existing pool, push to `security-hardening-v1` |
| `github-stg-hosting` | STG | Firebase Hosting Admin | none | envs `stg-hosting-live`, `stg-hosting-preview` via `trusted-stg-hosting.yml@main` |
| `github-sec-rules` / `github-stg-rules` | SEC / STG | `dartsRtdbRulesDeployer`: `firebase.projects.get`, `firebasedatabase.instances.get`, `.list`, `.update` | **yes, unavoidable**, one non-prod instance | env `sec-rules` / `stg-rules` via `trusted-rules-deploy.yml@main` |
| `github-sec-verify` / `github-stg-verify` | SEC / STG | `dartsReadOnlyVerifier` (below) | none 🟡A (proven in SEC) | env `sec-verify` / `stg-verify` via `env-verify.yml@main` |
| *(none)* | **LIVE** | — | — | no CI identity, by design |

**`dartsReadOnlyVerifier`:**
- `resourcemanager.projects.get`, `resourcemanager.projects.getIamPolicy`
- `iam.serviceAccounts.list/get/getIamPolicy`, `iam.serviceAccountKeys.list`
- `iam.roles.list/get`
- `iam.workloadIdentityPools.list/get`, `iam.workloadIdentityPoolProviders.list/get`
- `firebase.projects.get`, `firebase.clients.list/get`
- `firebasehosting.sites.list/get`
- `firebasedatabase.instances.list`
- `serviceusage.services.list`

**Sensitivity review:**

| Permission | What it can reveal | Decision |
|---|---|---|
| `firebaseauth.configs.get` | OAuth client secret via IdP config | **removed** |
| `firebaseauth.users.*` | user records | excluded |
| `firebasedatabase.instances.get` | believed to allow data reads | excluded |
| `getIamPolicy` | member e-mails (personal data) | kept; never printed |
| `serviceAccountKeys.list` | key metadata only | kept |
| `firebase.clients.get` | public web config | kept |
| `firebasehosting.sites.get` | release metadata | kept |

### 6. Automated test results (local and mocked only; NOT real-infrastructure verification)
Run with `proposals/infra/tests/run_all.sh`: **70 tests, 70 passed** (Python 3.13, PyYAML; only 127.0.0.1 is contacted).
- **`test_darts_infra.py` (32), fake gcloud:**
  - success → verify PASS; a second run makes no change and its rollback removes nothing; `plan` makes no writes; production is never written.
  - pre-existing same-name SA → STOP; pre-existing exact role reused and kept by rollback; different permissions → STOP; permission not allowed in custom roles → STOP.
  - **DENIED SA list → BLOCKED (never "no keys")**; DENIED key list → not absence; `command not found` / network / "not found locally" → ERROR; truncated, non-list or malformed JSON → BLOCKED with zero writes; production IAM denied → isolation UNVERIFIED; parent organisation → UNVERIFIED.
  - **Exact detection:** extra role permission; extra or wrong impersonation principal; extra project role; mapping change; audience set; condition change; disabled provider; unexpected pool or provider; key on a CI SA; change to the existing SEC provider vs snapshot; cross-project member; production pool.
  - crash at writes 1/4/6/9/15 → resume completes or rollback restores the exact pre-run state; rollback keeps a binding that pre-existed; rollback refuses an untagged resource and stops when ownership is unreadable.
  - production write refused; no personal address in output; manifest private (0600/0700).
- **`test_ci.py` (32), 127.0.0.1 mock:**
  - **Rules:** baseline release; unexpected live change → no write; evidence from the last successful deployment (in_progress skipped); paging to page 2; GitHub API failure → no write; record for another environment rejected; untested bytes rejected before any request; **cross-environment attempt rejected**; symlink rejected; read 403 → "do NOT widen"; malformed live rules → no write; failed verification → automatic restore verified; production unreachable; token and rules text never printed.
  - **Hosting:** live deploy (only requested hashes uploaded, robots header carried); preview TTL; missing preview channel never created; target allowlist (including production); **token refused for a foreign upload host**; rollback to another site's version / unexpected current version refused, valid rollback works.
  - **Compatibility matrix and API failure.**
  - **Verifier:** all PASS on both environments with 1-item pages; failed later page → UNVERIFIED; IAM 403 → BLOCKED; 11 individual deviations each → FAIL; secret-looking auth field → FAIL, not printed; missing public auth endpoint → non-blocking UNVERIFIED; constants identical to the setup tool.
  - **OIDC:** good claims; 8 single-claim mismatches each rejected (including a wrong `job_workflow_ref`/`sha` and a self-hosted runner); a missing expectation fails.
  - **Isolation checker** on real staging builds.
- **`test_workflow_steps.py` (6):**
  - The real hand-over steps run in bash on a real staging build: good; tampered file; extra file; manifest-hash mismatch; swapped config.
  - **Static checks on every proposed workflow:** `permissions: {}` at top; every action SHA-pinned (only the trusted reusable workflows at `@main`); credentials only in environment-gated or trusted jobs; claims checked before auth; no npm after auth; no credentials file; 300 s tokens; no `pull_request(_target)` triggers.
- **Not locally testable:** GitHub enforcement of rulesets, CODEOWNERS and environment approvals; that WIF accepts or rejects the exact claims; IAM permission sufficiency; Hosting and Database REST behaviour beyond the documented API; Apps Script. These are covered by the implementation-time proofs in §11.

### 7. Remaining limitations and blockers
1. **Blocker:** automation acting as Ryan (§3). Until revoked, no approval is provably personal.
2. 🟡A:
   - the claude.ai connector works with a collaborator machine account;
   - ChatGPT's connector can use a separate account (⛔N, OpenAI side);
   - whether running sessions keep revoked tokens (⛔N).
3. ⛔N:
   - both apps' **installation** permissions (Ryan: `github-settings.sh show`);
   - repository secrets (including `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING`) and deploy keys;
   - Ryan's PATs and authorisations;
   - the Apps Script source.
4. 🟡A, proven at implementation in SEC before any STG equivalent:
   - `dartsRtdbRulesDeployer` suffices;
   - verifier permissions are all custom-role-allowed (the tool checks first);
   - the verifier has no data access;
   - `job_workflow_ref` is present for top-level jobs (env-verify) as for reusable ones;
   - the public auth endpoints answer from CI (the API key may be referrer-restricted → UNVERIFIED, non-blocking).
5. **Isolation evidence** covers direct allow policies of the three projects and their SAs. Deny policies, organisation policies and effective access are **not** evaluated. A parent folder or organisation makes it UNVERIFIED. I do not claim complete isolation.
6. **The STG compatibility check uses the recorded rules state.** Manual rules changes outside CI are invisible to it. The rules workflow refuses to deploy on top of them, and Ryan's approval prompt shows the recorded state.
7. **Public Actions logs:** all proposed output is limited to hashes, names, counts and statuses. Any future job must keep that.

### 8. Production mailer
See `proposals/infra/MAILER-CHECKLIST.md` (full text in part 4).
- **Confirmed:** the key and URL are public; the client controls recipient, subject and HTML.
- **Probable:** the deployment is open to anyone.
- **Unknown:** server-side checks; abuse.
- **For Ryan, read-only:** steps for source, deployment settings, Executions, Gmail Sent and bounces, account security. No test e-mails.
- **Containment:**
  - **No abuse:** a reviewed server-side fix (verify the Firebase ID token; recipients = own and saved guests; caps; a server-side template), then retire the key.
  - **Abuse:** keep evidence, archive the deployment (recaps stop; no EmailJS fallback), secure the account, then the fix on a new deployment.
- All of these need separate approval.

### 9. Final consolidated manual checklist
Dependencies are listed instead of time estimates.

**A. Only Ryan can do (identity and ownership):**

| # | Action | Required | Why not Claude | Scriptable | Ends manual work | Expected result |
|---|---|---|---|---|---|---|
| A1 | Report what ChatGPT's GitHub connector allows: account choice, read-only option | Required before A4 | OpenAI settings | No | — | "can / cannot use another account" |
| A2 | Create a machine account for Claude (+2FA); invite it as collaborator; accept | Required | Account creation | No | Yes | listed with write, not admin |
| A3 | Connect Claude's GitHub connection as the machine account (new sessions) | Required | Your login | No | Yes | Claude reports `GET /user` = machine account, `admin:false` |
| A4 | Revoke the Claude and ChatGPT authorisations on **your** account; give ChatGPT its own non-collaborator account (or a collaborator one if it must push) | Required | Your account | No | Yes | Authorized GitHub Apps no longer lists them under you |
| A5 | `bash github-settings.sh show` (after `gh auth login` in Cloud Shell): app installation permissions, secrets, deploy keys; remove admin-capable apps or repositories; report names and dates only | Required | Owner token | Yes | — | no app with Administration; secret present/absent |
| A6 | Approve the CODEOWNERS PR (opened by Claude's machine account) | Required | Code owner | — | — | `.github/CODEOWNERS` on main |
| A7 | `bash github-settings.sh apply`, then `gh auth logout` | Required | Owner | Yes | Yes | 2 rulesets, 6 environments |

**B. Cloud Shell (Ryan runs; the tool does the work):**
```
git clone --depth 1 --branch proposal/infra-automation https://github.com/drknss89/darts-scorer /tmp/p
cd /tmp/p && git rev-parse HEAD        # must equal the commit approved on issue #10
cd proposals/infra/setup
python3 darts_infra.py inspect         # paste the output; exit 0 expected, 2 = something could not be verified
python3 darts_infra.py plan            # paste
# only after approval:
python3 darts_infra.py apply           # type APPLY; note the run id
python3 darts_infra.py verify --run <run id>   # expected: "Verify result: PASS"
```
- **Depends on:** Owner on darts-scorer-staging and darts-scorer-security.
- **Expected:** `inspect` and `verify` PASS. Any UNVERIFIED line means stop and report.

**C. Automated afterwards (Claude, through approved PRs or pushes):** the caller workflows on the branches; trusted workflows + CODEOWNERS + `.github/ci` on main (one PR, Ryan approves); the SEC rules proof; the STG Hosting first deploy; weekly verification.

**D. Routine approvals (one tap each, in the GitHub app):** production PRs; `sec-rules`/`stg-rules`; `stg-hosting-live`/`stg-hosting-preview`.

**E. Optional:**
- Mailer checklist (**strongly recommended now**).
- Add a reviewer to verification environments (not needed: read-only).
- Retire the old staging Cloud Shell scripts once CI rules are proven.

### 10. Recommended implementation sequence (each step needs explicit approval)
1. **Mailer read-only checklist (parallel, no dependency).**
2. **Identities:** A1 → A2 → A3 → A4 → A5. Proof: Claude's new identity is non-admin. Ryan's Authorized Apps list is clean.
3. **Production protection:** A6 → A7. Proof on `ruleset-test/main` (§11).
4. **Cloud identities:** B (`inspect` → `plan` → approval → `apply` → `verify`).
5. **Trusted workflows:** one PR to main with the trusted workflows, `.github/ci`, `env-verify.yml` (Ryan approves). First `env-verify` run.
6. **SEC rules proof:**
   - `rules.yml` + `deploy-target.json` on `security-hardening-v1`; tests; Ryan approves; release to SEC's deny-all database.
   - Then prove the verifier gets 401/403 on rules and data.
   - **Stop and report.**
7. **STG Hosting:** `staging/live` from bc8be69 + caller workflow; first deploy republishes identical content (hashes equal); then the preview branch.
8. **STG rules:** only after the SEC proof, with Ryan choosing transitional/final and the compatibility consequences accepted.
9. **Staging credential:** decision after A5 + `inspect` evidence (disable → observe → delete, separately approved).
10. **Mailer fix:** as approved after the checklist.

### 11. Rollback and recovery procedures
- **Identity:** re-authorise an app on Ryan's account if something breaks (undoes A4); remove the collaborator; nothing else changes.
- **Rulesets:** Ryan edits or disables them (owner); CODEOWNERS revert PR.
  - **Proof before relying on them:** Claude's account pushes directly to `ruleset-test/main` → rejected; its own approval → not counted; a second automation account's approval → not counted; Ryan's approval → merge allowed; a push after approval → approval dismissed.
- **Cloud setup:** `rollback-plan --run <id>` (prints) → `rollback --run <id>`, re-runnable, ownership-checked.
  - **Interrupted `apply`:** `apply --resume <id>` or `rollback --run <id>`.
  - **Emergency stop for all new CI identities:** `gcloud iam workload-identity-pools providers disable github --workload-identity-pool <pool> --location global --project <project>` (blocks new exchanges; issued tokens expire within 5 minutes).
- **WIF negative proofs at implementation, per identity:**
  - wrong environment, branch or event, and a workflow other than the trusted file → `unauthorized_client`;
  - a `stg-hosting` token cannot impersonate `github-stg-rules`.
- **Hosting:** `hosting_deploy.py rollback --version <replaced version> --expect-current <new version>`, or `firebase hosting:clone …`, or a revert push.
- **Rules:** a revert commit through tests + approval; on a failed verification the tool restores automatically; STG fallback `staging-rules.sh` (sealed backups).
- **Mailer:** unchanged until separately approved.

### 12. Proposal branch
- Branch `proposal/infra-automation`: previous head `15d79e6`; this revision is the next commit (hash in the comment below).
- **Changed files** (all under `proposals/infra/`):
  - **Added:** `setup/darts_infra.py`, `ci/{rules_deploy,hosting_deploy,stg_compat,verify_env}.py`, `ci/rules-known-states.json`, `workflows/caller/{stg-hosting,rules}.yml`, `workflows/main/{trusted-stg-hosting,trusted-rules-deploy,env-verify}.yml`, `workflows/main/CODEOWNERS`, `tests/*`, `MAILER-CHECKLIST.md`, `.gitignore`.
  - **Changed:** `ci/check_oidc.py`, `github-settings.sh`, `REPORT.md`.
  - **Moved:** `workflows/firebase.stg.json` → `workflows/caller/`.
  - **Removed (superseded):** `darts-infra-setup.sh`, `tools/rules_deploy.py`, `tools/verify_env.py`, `workflows/{stg-hosting-deploy,nonprod-rules-deploy,env-verify}.yml`.

### 13. Confirmation
LIVE, STG and SEC are unchanged:
- **Branch heads:** `main` 7cd1445, `security-hardening-v1` e034d14, `staging/security-hardening-v1` d28dc1a, `staging/scoreboard-alignment` bc8be69.
- **Not changed:** no workflows activated; no GitHub settings, IAM, Firebase, rules, auth, credentials or mailer; no branches deleted.
- **What I did:** GitHub `GET` requests, `git ls-remote`/fetch of upstream action tags (`actions/download-artifact` v8.0.2 = `9000827ccba6bdab643e8b6fd33ac0654aef8333`, a confirmed commit object), web documentation lookups, and local tests.

**Stopping here for explicit implementation approval.**
