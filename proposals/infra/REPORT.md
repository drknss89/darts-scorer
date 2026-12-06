## Development infrastructure & automation: preparation report (issue #10)

**Nothing in this report has been executed.** No environment, setting, credential, permission, workflow or application code was changed. Every script and workflow below is a proposal for review.

The full code is in this report and its follow-up comments. The same files are on the docs-only branch [`proposal/infra-automation`](https://github.com/drknss89/darts-scorer/tree/proposal/infra-automation/proposals/infra).
- That branch holds only `proposals/infra/`.
- It has no `.github/workflows` files, so GitHub runs none of them.

Tags: ✅V = verified by me; 🟡A = assumption to be proven during implementation; ⛔N = cannot be inspected from this session.

---

### 1. Executive summary

1. **Production approval cannot be enforced technically while Claude uses Ryan's GitHub identity.**
   - ✅V: Claude's GitHub actions run as `drknss89` with admin rights. Comments show "via claude"; PR #12 shows `merged_by: drknss89`.
   - Any rule that Ryan can satisfy, Claude can also satisfy. That covers PR approvals, admin bypass, and (🟡A) environment approvals through the API.
   - **Recommendation:** give Claude a separate **GitHub machine account** with write access only (no admin). Then protect `main` with a ruleset that requires one approval from someone other than the last pusher. After that, only Ryan can authorise a production change, and Ryan cannot be locked out (he stays owner).
2. **A single Cloud Shell script sets up everything Google-side** for STG and SEC (`darts-infra-setup.sh`, §4).
   - Modes: inspect, plan, apply, verify, rollback-plan.
   - Explicit project ids and numbers, and it refuses to write to production.
   - It is idempotent and fails closed.
   - It creates one Workload Identity pool per project, keyed on GitHub **environments**, and five keyless service accounts: one per environment and purpose.
3. **STG Hosting workflow (§5):** a push-triggered workflow on the staging branches. It has an explicit branch-to-channel map, build and served-asset isolation checks, and a recorded rollback point. It replaces the `workflow_dispatch` file, which could never run because it wasn't on `main`.
4. **Database rules automation (§6):**
   - Emulator tests first.
   - Then **Ryan approves** in the GitHub environment.
   - Then: back up the live rules, publish, verify, and keep the backup as an artifact.
   - Rules identities are separate from the Hosting identities.
   - **Unavoidable:** Realtime Database has no permission that covers rules only. Any identity that can publish rules can also read and write all data in that database. It is therefore confined to non-production, to one instance, to one approved branch, and to Ryan's approval.
5. **Read-only verification (§7)** runs as a weekly or on-demand CI job using a custom role. That role has no database-data and no user-record permissions.
6. **The exposed mailer is an open relay risk: HIGH urgency, to be confirmed** (§8.4).
   - The production client sends `{key, to, subject, html}` to the Apps Script. Anyone can read the key in the public code.
   - Unless the script restricts recipients, anyone can send arbitrary HTML e-mail from Ryan's Gmail.
   - Immediate containment is read-only for now: Ryan checks the script's Executions log and Gmail's Sent folder.
7. **Ryan's remaining manual work is two short sessions** (§9):
   - GitHub, about 15 minutes, on a phone or desktop. Can be scripted.
   - Cloud Shell, about 10 minutes: run `inspect`, then after approval `apply` and `verify`.
   - After that: approvals and device testing only.

### 2. Recommended production approval mechanism (LIVE)

| Control | Setting | What it stops |
|---|---|---|
| **Separate identity for Claude** | A new machine account (e.g. `drknss89-claude`), 2FA on, invited as a **collaborator** (write). Claude's GitHub connection in claude.ai is switched to it. | Claude acting as Ryan; Claude using admin bypass; Claude approving its own work |
| **Ruleset "LIVE production: main"** | Target: default branch (+ `ruleset-test/**` for safe testing). Enforcement: Active. Rules: restrict deletions; block force pushes; require a pull request with **1 approval**, dismiss stale approvals, **require approval of the most recent reviewable push**; merge methods merge/squash. Bypass: **Repository admin, "for pull requests only"**. | Direct pushes, force pushes and deletion of `main`; merging without Ryan's approval; commits sneaked in after approval |
| **Ruleset "Protect non-production, backup and evidence branches"** | `security-hardening-v1`, `staging/**`, `backup/**`, `qa-evidence`: restrict deletions, block force pushes; admin bypass always | Losing rollback branches or tested history |
| **Production deploy path unchanged** | GitHub Pages deploys from `main`/root, so a gated `main` = gated production. No CI identity has any production Google access (✅V: no WIF in production today; the script verifies this). | Any CI path into production |

**How Ryan authorises a release:**
1. Claude (machine account) opens the PR.
2. Ryan taps **Approve** in the GitHub app.
3. The merge then happens; either of them can press it.

Claude cannot approve its own PR: GitHub forbids approving your own PR, and "most recent push" approval blocks approving after pushing. It also cannot bypass, because it isn't admin.

**Emergency rollback:**
- Claude opens a revert PR (or uses the `backup/*` branches); Ryan approves it with one tap.
- If Claude is unavailable, Ryan opens his own revert PR and merges it with his admin bypass, which works through PRs only.
- As owner, Ryan can also disable the ruleset in Settings at any time. **No lockout is possible.**

**Limitations:**
- 🟡A: switching the Claude connector to a second GitHub account is untested. It is proven at implementation with the checks in §11. If the connector cannot use it, fall back to the interim below and tell me.
- **Interim, if the machine account isn't wanted:** the same rulesets still stop force pushes, deletion and *accidental* direct pushes. They **cannot** stop deliberate self-merging by any automation that holds Ryan's token. That is procedural only, which ChatGPT correctly ruled insufficient.
- Approval of environment deployments through the API is allowed for an identity that is a listed reviewer. That's why the reviewer list must contain Ryan only, never the machine account.
- GitHub ToS allows one free machine account per person.

### 3. GitHub identity and approval-control findings
| Finding | Evidence |
|---|---|
| Claude acts **as `drknss89`** | ✅V `GET /user` → `drknss89`. Issue comments: `user: drknss89`, `performed_via_github_app: claude`. PR #12: `merged_by: drknss89`. |
| Same rights as Ryan, including **admin** | ✅V repository `permissions: {admin: true, push: true, …}` |
| Claude can merge PRs | ✅V merged PR #12 (2026-12-06) |
| Commits are attributed to GitHub user `claude` and signed (verified), but pushed with Ryan's token | ✅V e034d14: author/committer `claude`, verification `valid` |
| Settings APIs are blocked for Claude by the session proxy (secrets, environments, Pages, Actions permissions, collaborators, deploy keys, hooks, ref deletion) | ✅V HTTP 403 "not permitted through this proxy". This is an Anthropic-side restriction, not something Ryan controls, so it is not relied on. |
| Reading deployment approvals is allowed (`GET …/pending_deployments` → `[]`) | ✅V. Writing (approving) was **not tried** (⛔N, would be a write). Assume possible. |
| Rulesets and branch protection are available | ✅V `GET rulesets` → `[]` (available, none configured); `main` "Branch not protected". The repo is public on GitHub Free: rulesets, protected branches and environments with required reviewers are all available for public repositories. |
| A workflow that references a non-existent environment auto-creates it **without protection** | GitHub behaviour. So environments must be created and protected **before** any workflow that uses them lands (§10 order). |

### 4. Consolidated Cloud Shell setup script
- **File:** `proposals/infra/darts-infra-setup.sh`; full text in the next comment.
- **Testing so far:** `bash -n` clean. Run against a stub `gcloud` in `plan`, `inspect`, `verify` and `rollback-plan` modes: 35 planned changes, 0 write commands executed outside `apply`, people's e-mail redacted, the staging-key finding flagged.

**Summary:**
- **Preflight:** gcloud present and signed in; prints the account (redacted); validates the numbers of all three projects (STG 743665199590, SEC 77242497342, PROD 1060133831533); refuses if the active project is production.
- **inspect (read-only):** for STG and SEC, lists service accounts with their user-managed keys and project roles, WIF pools and providers with conditions, custom roles, and owner/admin-style holders (people redacted). Includes the staging credential investigation (§8.3) and a cross-project isolation check that reads all three IAM policies, flags members from another Darts project, and confirms production has no WIF pool.
- **plan:** inspect plus every command `apply` would run, printed as `WOULD …`.
- **apply:** asks you to type `APPLY`. Every write goes through one function that refuses any argument naming the production id or number. Idempotent: existing items are checked, never altered. A role or provider that exists *with different content* stops the run. A permission that can't be used in custom roles also stops the run, with no silent fallback to a broader role.
- **verify (read-only):** exact provider conditions, issuer and state; each new service account has exactly its one role, is impersonable only through its one environment, and has zero keys; custom roles are present; **the existing SEC Hosting provider condition and the `github-security-deployer` role are unchanged**; isolation is re-checked.
- **rollback-plan:** prints the undo commands only.
  - **Fast stop:** `providers disable` cuts off every new CI identity instantly and is reversible.
  - **Full undo:** SA disable, then delete (undelete within 30 days); pool soft-delete (30 days); custom role delete (7 days).

**What it creates:**
- STG pool `github-stg` and SEC pool `github-sec-ops`, each with provider `github`.
- Attribute mapping: subject, repository_id, environment, ref, event_name.
- Conditions:
  - **STG:** repository id 1447799420 **and** one of:
    - `stg-hosting` + push + `refs/heads/staging/*`
    - `stg-rules` + push + `refs/heads/staging/security-hardening-v1`
    - `stg-verify` + (main + dispatch/schedule, or push + staging/*)
  - **SEC:** repository id **and** one of:
    - `sec-rules` + push + `security-hardening-v1`
    - `sec-verify` + (main + dispatch/schedule, or push + security-hardening-v1)
- **Service-account bindings:** each SA is bound to `principalSet://…/attribute.environment/<one env>` with `roles/iam.workloadIdentityUser` only. A token for `stg-hosting` therefore cannot impersonate the rules or verify SA.
- The existing SEC pool `github-actions-security` stays separate and untouched.

### 5. Proposed STG Hosting workflow
**File:** `workflows/stg-hosting-deploy.yml` (+ `firebase.stg.json`, `ci/check_oidc.py`, `ci/env_isolation_check.py`); full text in the comment after next.

**Placement and trigger:**
- It goes on each deploying staging branch as `.github/workflows/stg-hosting-deploy.yml`, triggered by `push`.
- A push runs the workflow file from the pushed branch. A `workflow_dispatch` file must exist on `main`, which is why the old one never ran (✅V: 0 runs; not registered).
- The old `deploy-staging.yml` and its SA-key secret reference are removed from the staging branches in the same change.

**Targets (explicit; anything else is refused):**

| Branch | Target |
|---|---|
| `staging/live` | live channel (the permanent site). New branch created from the current permanent-site commit **bc8be69**, so the site is preserved. |
| `staging/security-hardening-v1` | existing preview channel `security-v1`, 14-day expiry, same as today |

**Steps:**
1. OIDC claim check (issuer, repo id, event, ref, environment, GitHub-hosted runner).
2. Allowlist build (`scripts/build-staging.sh`).
3. **Build isolation check:**
   - STG project id exactly once, STG API key.
   - No production or SEC id, number or key; no production mailer or EmailJS.
   - `MAILER`/`EMAILJS` null; robots meta.
   - ✅ Tested: passes on both current staging builds; correctly rejects the SEC build and catches the permanent site's missing robots meta. That's why `staging/live` uses `--robots header`, which then requires the `X-Robots-Tag` header after deploy.
4. WIF auth as `github-stg-hosting` (600 s token, identity asserted).
5. **Record the release being replaced** (rollback point).
6. firebase-tools 15.37.0 `--ignore-scripts`.
7. Deploy with `--only hosting:darts-scorer-staging --project darts-scorer-staging --config firebase.stg.json`, or `hosting:channel:deploy security-v1 --only darts-scorer-staging`.
8. **Served checks:** hashes equal the build for 6 files; isolation check on the served files; `X-Robots-Tag`.
9. Job summary with commit, target, URL, replaced version and the rollback command.

**Rollback:** push a revert commit (redeploys), or `firebase hosting:clone darts-scorer-staging:@<replaced version> darts-scorer-staging:<channel>`.

**Approval:** the `stg-hosting` environment has no reviewer, because STG is non-production. It is restricted to `staging/*` branches. Add a reviewer if Ryan prefers one tap per staging deploy.

**Note:** the old `deploy-preview.sh` also checked the shared staging **rules state** before preview deploys. That check moves into the rules workflow's verify step. The Hosting workflow never changes rules.

### 6. Proposed SEC and STG database rules workflow
**File:** `workflows/nonprod-rules-deploy.yml` + `tools/rules_deploy.py`; full text in the following comments.

**Placement and trigger:**
- On `security-hardening-v1` (SEC) and `staging/security-hardening-v1` (STG: the branch with `rules/`, `tests/` and the V1 client).
- Push only, and only when `rules/**` changes.
- Never on `main`: **production rules stay with Ryan.**

**Job 1 `test` (no credentials):**
- Checks `rules/deploy-target.json` (`{"env": "sec", "file": "rules/database.rules.final.json"}`) matches the branch.
- `npm run rules`: the existing emulator suite S1–S12 against final **and** transitional, with demo project ids.
- The rebuilt rules must equal the committed files.

**Job 2 `deploy`:**
- Needs `test`, and **waits for Ryan in environment `sec-rules` / `stg-rules`** (reviewer Ryan only, admin bypass off).
- Then: OIDC check → WIF as `github-sec-rules` / `github-stg-rules` (scopes `firebase.database` + `userinfo.email`, 600 s) → identity assertion → **backup** of the live rules (raw text + SHA-256, artifact kept 90 days) → publish → **verify** live = file (parsed JSON equality) → record.
- `rules_deploy.py`:
  - Fixed instance URL per environment; refuses production names.
  - Refuses to publish without a backup taken in the same run.
  - Never prints the token; puts it in a header, not the URL.
  - On HTTP 401/403 it stops with "do NOT widen permissions; report".
  - ✅ Tested against a local mock database: refuses to publish without a backup; stops on a bad token; backup, deploy and verify pass; restore + verify pass; a mismatch is detected; a project mismatch is refused; a non-local test base is refused.

**Rollback:**
- Push a commit restoring the previous target or file (tests + approval again).
- Or `rules_deploy.py restore` with the artifact's `*-rules-before.txt`.
- STG also keeps Ryan's existing sealed-backup tool (`staging-rules.sh`) as an independent fallback.

**Narrower permissions investigated:**
- Google's Realtime Database roles are only Admin (`firebasedatabase.*`: create/delete/disable/get/list/reenable/undelete/update) and Viewer (get/list). There is **no rules-only permission**. Rules and data both go through the database REST API, authorised by these instance permissions.
- Proposed **custom role `dartsRtdbRulesDeployer`** = `firebase.projects.get`, `firebasedatabase.instances.get`, `.list`, `.update`. That drops create/delete/disable/reenable/undelete, so it **cannot delete or disable the database**.
- 🟡A: that this exact set is sufficient (and necessary) for rules GET/PUT must be proven in SEC first (§11). If it fails, the run stops and I report back. No fallback to `roles/firebasedatabase.admin` without separate approval.
- **Unavoidable data access:** an identity that can read or write rules can read and write **all data** in that database instance. Mitigations:
  - Non-production only; one instance; separate SA per environment.
  - Usable only from one branch, by the push event, in an environment that needs Ryan's approval.
  - 10-minute tokens; no keys.
  - The rules job never reads data paths.
  - The Hosting and verify identities have no data access.
- Firebase Security Rules roles (`firebaserules.*`) apply to Firestore and Storage, not the Realtime Database, so they don't help here.

### 7. Read-only verification and the IAM permission matrix
**Verification:** `workflows/env-verify.yml` + `tools/verify_env.py`.
- Lives on `main` (via a PR Ryan approves); dispatch plus weekly schedule; matrix SEC and STG; environment `sec-verify` / `stg-verify`.
- **Checks:**
  - IAM policy: no member from another Darts project or production; no Owner/Editor/IAM-admin on our own SAs; exact roles of every CI SA; human principals counted, not named.
  - SAs: CI SAs have 0 user-managed keys and are impersonable only via WIF; other SAs are listed with key counts.
  - WIF: exact provider conditions (including the existing SEC Hosting provider), issuer, ACTIVE, no unexpected pools.
  - Custom roles: present, and without forbidden permissions.
  - Web app config matches the deployed client.
  - Auth: email + Google enabled, own domains authorised, no other environment's domain.
  - Hosting: sites, channels, latest release version, time and commit message.
  - Database instances: metadata only.
- **Public-log safety:** e-mails are redacted. The Google provider response contains the OAuth client secret, so only `enabled` is read and the object is discarded.
- ✅ Tested with a mocked API: all checks pass, and the secret is never printed.

| Identity (keyless, 10-min tokens) | Project | Role | Data access | Usable from |
|---|---|---|---|---|
| `github-security-deployer` (existing) | SEC | Firebase Hosting Admin | none | push to `security-hardening-v1` (existing provider) |
| `github-stg-hosting` | STG | Firebase Hosting Admin | none | env `stg-hosting`, push, `staging/*` |
| `github-sec-rules` | SEC | custom `dartsRtdbRulesDeployer` | **yes (unavoidable)** | env `sec-rules` (Ryan approves), push, `security-hardening-v1` |
| `github-stg-rules` | STG | custom `dartsRtdbRulesDeployer` | **yes (unavoidable)** | env `stg-rules` (Ryan approves), push, `staging/security-hardening-v1` |
| `github-sec-verify` | SEC | custom `dartsReadOnlyVerifier` | none | env `sec-verify`, main dispatch/schedule or push to `security-hardening-v1` |
| `github-stg-verify` | STG | custom `dartsReadOnlyVerifier` | none | env `stg-verify`, main dispatch/schedule or push to `staging/*` |
| *(none)* | **LIVE** | — | — | **no CI identity, by design** |

**`dartsReadOnlyVerifier` permissions:**
- `resourcemanager.projects.get`, `resourcemanager.projects.getIamPolicy`
- `iam.serviceAccounts.list/get/getIamPolicy`, `iam.serviceAccountKeys.list`, `iam.roles.list/get`
- `iam.workloadIdentityPools.list/get`, `iam.workloadIdentityPoolProviders.list/get`
- `firebase.projects.get`, `firebase.clients.list/get`
- `firebasehosting.sites.list/get`
- `firebaseauth.configs.get`
- `firebasedatabase.instances.list`
- `serviceusage.services.list`

**Deliberately excluded:**
- `firebasedatabase.instances.get` (would allow reading data).
- `firebaseauth.users.*` (user records). The predefined Authentication Viewer includes `users.get`, which is why it isn't used.
- Any write.

**Deployed-rules verification** needs data-level access, so it happens only inside the approved rules job (before and after publishing).

Ryan's own account (Owner) runs the setup script once. Claude never holds any Google role.

### 8. Security and isolation safeguards
1. **SEC safeguards kept unchanged:** the existing workflow, provider condition (repository id + `security-hardening-v1` + push), 600 s tokens, explicit site, build allowlist, production/staging rejection, email off, SEC branding, noindex, and served-hash checks. `verify` mode and the CI verifier both assert the SEC provider and deployer role have not changed.
2. **Isolation:**
   - Separate pool and SAs per project; SAs bound to single environments.
   - Production has no CI identity.
   - Build checks and served-asset checks name all three environments' ids, numbers and keys.
   - Cross-project IAM checks run in the setup script (all three projects, read-only) and weekly in CI (SEC and STG).
3. **Existing staging credential (`FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING`) investigation.** Nothing is deleted or revoked until separately approved.
   - **In-repo dependencies** (✅V, all branches searched): referenced only by `deploy-staging.yml` on `staging/scoreboard-alignment` and `staging/professional-v2`. That workflow has **never run** and cannot run. `STAGING.md` describes it as *optional, not in use*, and says the owner chose Cloud Shell. If it was ever set up, the documented SA is `gh-staging-deploy` (Hosting Admin + API Keys Viewer) with a JSON key in environment `staging`. `firebase init hosting:github` would instead have made a `github-action-*` SA.
   - **GitHub side (Ryan):** look in Settings → Secrets and variables → Actions → Repository secrets, and in Settings → Environments → `staging` → Environment secrets. Note only whether the name exists and its "Updated" date; values are never visible. Alternatively, `github-settings.sh show` lists secret names and dates.
   - **Google side:** `darts-infra-setup.sh inspect` lists every STG service account with its user-managed keys (key id prefix and creation date only) and its roles, and flags any key. Optional, printed but not run: key last-authentication via the Policy Analyzer.
   - **Outside the repository:** Ryan confirms whether he used that key file anywhere else (e.g. a local script).
   - **Proposed removal, after approval:**
     1. Disable the key (reversible).
     2. Wait 7 days and watch for any failures.
     3. Delete the GitHub secret.
     4. Delete the key.
     5. Remove the SA's roles, or disable the SA.
4. **Exposed production mailer: urgency HIGH (pending confirmation of the script's own checks).**
   - **Facts (✅V):** production `index.html` posts `{key, to, subject, html}` to the Apps Script web app. The shared key and URL are in the public site and repo. The client chooses the recipient and the HTML.
   - **Risk:** if the script only checks the key, anyone can use Ryan's Gmail to send arbitrary HTML to arbitrary addresses. Consequences: phishing or spam in Ryan's name, Google suspending sending or the account, and the daily quota (about 100) being used up so real recaps fail.
   - **Rotating the key alone doesn't help:** any key a public client uses is public.
   - **Immediate containment, read-only (no production change), today:**
     1. Apps Script editor → **Executions**: look at volume and timing for the last 30 days, compared with games actually played.
     2. Gmail **Sent**: look for recipients or subjects that aren't recaps.
     3. Report what you find. I'll prepare (not apply) the next step.
   - **If abuse is seen, options needing approval** (they change production behaviour):
     - Archive the script deployment. This stops recap e-mails; EmailJS does not take over automatically.
     - Or add server-side limits in the script: per-day cap, recipients limited to registered accounts' e-mails, plain recap template.
   - **Permanent fix (Security V1 scope):** the script verifies the caller's Firebase ID token and sends only to that account's own e-mail and its saved guests, or the mail moves to a server-side function.
5. **Tracked items:** mailer (above); `test/sec-wif-negative` cleanup (step A6); IAM-level isolation (closed by `inspect` and `verify` + the weekly CI verifier); staging credential (item 3).

### 9. Consolidated manual action checklist (Ryan)
| # | Action | Required? | Why Claude can't | Scriptable? | Ends future manual work? | Expected result |
|---|---|---|---|---|---|---|
| A1 | Create a GitHub machine account for Claude (e.g. `drknss89-claude`), turn on 2FA, invite it on darts-scorer (Settings → Collaborators → Add people), accept the invite from it | **Required** for technical production protection | Account creation and invitations are owner actions; Claude must not hold admin | No | Yes: enables PR-only production with Ryan's approval | Collaborator listed with write, not admin |
| A2 | In claude.ai, reconnect GitHub signed in as the machine account | Required with A1 | Your connector login | No | Yes | Claude reports `GET /user` = machine account, `admin: false` |
| A3 | Create the two rulesets (§2) | **Required** | Settings are blocked for Claude, by design | **Yes**: `github-settings.sh apply` (does A3–A4 in one go), or the UI | Yes | `show` lists both, Active |
| A4 | Create the environments `sec-rules`, `stg-rules` (reviewer Ryan, admin bypass off) and `stg-hosting`, `sec-verify`, `stg-verify` (no reviewer), with the branch limits in the script | **Required before** any new workflow lands | Same | **Yes** (same script) | Yes: approvals become one tap | `show` lists 5 environments with their branches |
| A5 | Check whether the secret `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING` exists (repository and `staging` environment); report name + date only | **Required** | Secrets list is blocked for Claude | **Yes** (`github-settings.sh show`) | — | "present, updated <date>" or "absent" |
| A6 | Delete branch `test/sec-wif-negative` | Required (cleanup) | Ref deletion is blocked for Claude | Yes (`gh api -X DELETE repos/drknss89/darts-scorer/git/refs/heads/test/sec-wif-negative`) | — | Branch gone |
| B1 | Cloud Shell: `bash darts-infra-setup.sh inspect`, paste the output | **Required** | Claude has no Google access, by design | It *is* the script | — | Preflight PASS ×3; key and isolation findings |
| B2 | After approval: `bash darts-infra-setup.sh apply`, then `verify`, paste the output | **Required** | Same (IAM changes are Ryan's) | It *is* the script | **Yes**: no more console or IAM work for routine STG/SEC deploys, rules or verification | `verify` 0 failures |
| M1 | Mailer: check Executions and Gmail Sent (read-only), report | **Required (urgent)** | Not accessible to Claude | No | — | Normal volume, or evidence of abuse |

**Fastest path:**
1. A1 + A2 on the phone, about 10 minutes.
2. In Cloud Shell: `gh auth login`, `bash github-settings.sh apply`, then `show` (A3–A5), then `bash darts-infra-setup.sh inspect` (B1). One sitting, about 10 minutes.
3. A6 and M1 at any time.

### 10. Implementation sequence (each step needs explicit approval)
1. **Identity and production protection:** A1, A2, then A3.
   - I prove it on `ruleset-test/main` (§11).
   - No production change is involved.
2. **Investigation:** A5 + B1, then a written decision on the staging credential (no deletion yet).
3. **Environments first** (A4), **then cloud identities** (B2 apply + verify). Order matters: a workflow that references a missing environment would create it without protection.
4. **SEC rules:**
   - Add `ci/` + `tools/rules_deploy.py` + `rules/deploy-target.json` + the rules workflow to `security-hardening-v1`.
   - The test job runs.
   - The deploy waits for Ryan, then publishes to SEC's empty, deny-all database. This also proves the custom role.
5. **STG Hosting:**
   - Create `staging/live` at bc8be69 with the new workflow + `firebase.stg.json` + `ci/`, removing `deploy-staging.yml`.
   - The first run republishes the same permanent-site content and verifies hashes.
   - Then the same for `staging/security-hardening-v1` (`security-v1` channel).
6. **STG rules** (shared by the permanent site and the preview, see SECURITY-V1-RELEASE.md): only when Ryan chooses the target file. The workflow backs up the current rules first.
7. **Verification on `main`:** a PR adding `env-verify.yml` + `tools/verify_env.py` + `.github/ci/check_oidc.py`; Ryan approves; first manual run.
8. **Staging credential removal** (separate approval, §8.3).
9. **Mailer fix** (separate Security V1 item).

### 11. Testing and rollback procedures
- **Production protection test** (after A1–A3), using Claude's machine account:
  1. `GET /user` returns the machine account and `admin=false`.
  2. A direct push to `ruleset-test/main` is **rejected**.
  3. A PR into it can't be merged without approval, and Claude's own approval is refused.
  4. Ryan approves, and the merge then works.
  5. Pushing after Ryan's approval invalidates it.
  - Production `main` is never used for the test.
  - **Rollback:** Ryan disables or deletes the rulesets (owner); removes the collaborator.
- **Cloud setup:** `plan` → `apply` → `verify` (0 failures) → `inspect` (isolation PASS).
  - **Rollback:** `rollback-plan` lines; the emergency stop is `providers disable`.
- **Positive and negative WIF tests per identity** (as done for SEC Hosting):
  - Each workflow's first run proves its identity.
  - A temporary branch per pool proves refusal: wrong environment, wrong branch, wrong event. Each must give `unauthorized_client … attribute condition`.
  - A `stg-hosting` token must also fail to impersonate `github-stg-rules`, which proves the per-environment binding.
- **Custom rules role proof (SEC first):**
  - The SEC rules deploy must succeed with `dartsRtdbRulesDeployer`.
  - The verifier must get 401/403 on `/.settings/rules.json`, which proves it has no data access.
  - Any other result: stop and report.
- **STG Hosting:** the first deploy republishes identical content (served hashes equal the build); job summary records the replaced version.
  - **Rollback:** revert push or `hosting:clone …@<version>`.
- **Rules:** emulator suite → approval → backup artifact → publish → verify.
  - **Rollback:** restore commit (approval) or `rules_deploy.py restore` with the artifact.
- **Verification job:** first manual run must show 0 failures, then weekly.

### 12. Remaining limitations and blockers
1. **Blocker for technical production protection:** the machine account (A1–A2). 🟡A: the claude.ai GitHub connector works with a collaborator account.
2. 🟡A: `dartsRtdbRulesDeployer` is sufficient for rules REST GET/PUT. To be proven in SEC; no automatic widening.
3. 🟡A: all verifier permissions are allowed in custom roles. The script checks this first and stops if any isn't.
4. **Unverifiable from here (⛔N):** GitHub secrets, environments and collaborators; Google IAM, keys and auth settings; the Apps Script's own checks. These are covered by A5, B1 and M1.
5. **Realtime Database rules automation always implies data access** for that identity (§6). That is accepted only for non-production, with approval.
6. `staging/live` content: the permanent site's older overlay has no robots meta. The header is enforced and verified instead, until its overlay is refreshed.
7. **GitHub Actions logs are public** (public repository). All proposed jobs print no personal data, secrets or tokens. Keep it that way in any future job.

### 13. Confirmation
During this preparation I ran only:
- `git fetch`/`git show`/`git ls-remote` (including upstream action tags to pin SHAs: `actions/upload-artifact` v7.0.2 = `cf430e030ddbb5b0abf93d22962f4752f3646cd9`, a confirmed commit object).
- GitHub `GET` requests.
- Local tests in my sandbox (stub `gcloud`, mock database, mock APIs).
- Web documentation lookups.

**Nothing was changed:**
- No deployment, no workflow change, no IAM, rules, auth or settings change.
- No credential or branch deleted; no keys created.
- No cloud resource created.
- Production untouched.

The only write is this report and the docs-only branch `proposal/infra-automation` (files under `proposals/infra/` only; nothing GitHub executes).

**Branch heads unchanged:** `main` 7cd1445, `security-hardening-v1` e034d14, `staging/security-hardening-v1` d28dc1a, `staging/scoreboard-alignment` bc8be69.

**Stopping here for explicit approval before any infrastructure change.**
