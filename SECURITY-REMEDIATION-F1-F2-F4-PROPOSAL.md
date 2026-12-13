# Security remediation proposal: F1, F2, F4 (QA runner assessment), reconciled with the actual workflows

**Status:** proposal only. No setting, ruleset, cloud configuration or workflow has been changed, and none is authorised by this document. Every step below needs the owner's separate, explicit approval. PR #35 and PR #36: merge and activation stay on HOLD.

**Inputs:**
- owner read-only inspections relayed by ChatGPT on #27: F1 7663070370, F2 7663121752, F4 7663130280 (raw screenshots withheld);
- the workflow files at `main` `70215c3`, `security-hardening-v1` `204f2f2`, `test/sec-wif-negative`, `infra/qa-runner-design` `c4dd11c`;
- the prepared rulesets on `proposal/infra-automation` (`proposals/infra/rulesets/`).

## 1. What actually holds tokens today (workflow-level grants vs defaults)
The repository default `GITHUB_TOKEN` is **read-only** (contents/packages; F4 confirmed), and Actions may not create or approve PRs. Every workflow also sets its own permissions explicitly:

| Workflow (branch) | Trigger | Job permissions | Third-party actions (pinned) | Cloud credentials |
|---|---|---|---|---|
| `sec-hosting-deploy.yml` (security-hardening-v1) | push to that branch | `contents: read`, **`id-token: write`** | `actions/checkout@3d3c42e…`, `google-github-actions/auth@7c6bc77…` | **yes**: WIF → `github-security-deployer` (Hosting, SEC project only) |
| `sec-wif-negative.yml` (test/sec-wif-negative) | push to that branch | `contents: read`, `id-token: write` | `google-github-actions/auth@7c6bc77…` | none: expected refusal (wrong ref) |
| `emulator-deps-prepare.yml`, `emulator-tests.yml` (main) | owner dispatch + variable | `contents: read` | checkout, upload-artifact (pinned) | none |
| `qa-tests.yml` (PR #36, not on main) | owner dispatch + variable | `contents: read`; report job `issues: write` | checkout, upload-artifact (pinned) | none |
| `pages-build-deployment` (GitHub-managed, dynamic) | push to main | GitHub-managed (Pages) | GitHub's own (not pinned by us) | Pages only |

**Conclusion:** the only workflow that can obtain cloud credentials is the SEC deploy, through WIF. **F1** is about which workflow may do that; **F2** is about who can put a workflow (or code) on the branch that triggers it.

## 2. Findings, as confirmed
- **F1 (confirmed open):** the provider's CEL condition checks the repository id, the `security-hardening-v1` ref and the push event. It does **not** check `workflow_ref` or `job_workflow_ref`. Any workflow file present on `security-hardening-v1` that runs on push and requests `id-token: write` would receive the deployer identity. This is not evidence of exploitation; today only `sec-hosting-deploy.yml` exists on that branch.
- **F2 (confirmed open):** one active ruleset, targeting the default branch `main` (LIVE); no classic branch protection. **Nothing protects `security-hardening-v1`, `staging/*`, `backup/*` or the evidence branches.** Both assistant accounts have branch write (ChatGPT's verified; Claude's used for PR branches). A direct push to `security-hardening-v1` deploys SEC, and a push that adds a workflow file there combines with F1.
- **F4 (confirmed):**
  - **Fine:** read-only default token; Actions PR creation and approval off.
  - **Weaker than wanted:** all actions and reusable workflows allowed; full-SHA pinning not required; approval only for *first-time* contributors; log retention 90 days.
- **Still unknown (not in the relays):**
  - the collaborator roles of `drknss89-chatgpt` and `drknss89-claude`;
  - the bypass list and rules of the existing `main` ruleset.

  Both are needed before step 3 (section 3).

## 3. Ordered remediation (each step its own approval; lowest risk first)

**Step 0: baseline (read-only).** The owner keeps private copies, for rollback, of:
- the current WIF condition text;
- the `main` ruleset (Settings → Rules → the ruleset → ⋯ → **Export**, a JSON download);
- the Actions settings page (screenshot).

Nothing is changed. Also send the two collaborator roles and the `main` ruleset's bypass list (names only).

**Step 1: F4a, fork pull-request approval** (no compatibility risk)
- *Owner:* Settings → Actions → General → "Approval for running fork pull request workflows from contributors" → **Require approval for all external contributors** → Save.
- *Check:* no workflow in this repository runs on `pull_request` or `pull_request_target` (none does today), so nothing changes for us.
- *Rollback:* select the previous option.

**Step 2: F2, protect the deploying and non-production branches** (prepared rules, extended)
- **New ruleset "Deploying branches"**, enforcement Active:
  - *targets:* `refs/heads/security-hardening-v1`, `refs/heads/staging/**`, plus the test-only pattern `refs/heads/ruleset-test/**` for the negative tests;
  - *rules:* restrict deletion; block force pushes; **require a pull request** (1 approval, code-owner review, dismiss stale approvals, approval of the most recent push);
  - *bypass:* **Repository admin only, "For pull requests only"**, with no bot accounts or apps. This is the same model as the prepared `live-main.json`.
- **Existing prepared `nonprod-branches.json`**, for `backup/**`, `qa-evidence`, `evidence/**`: no deletion or force push. Pushes are still allowed, because the assistants write evidence there. `security-hardening-v1` and `staging/**` move to the new ruleset instead.
- **`main`:** unchanged (preserve LIVE protection). Only verify it has no bot bypass.
- **Compatibility:**
  - Claude already delivers everything to `security-hardening-v1` and `staging/*` as PRs merged by the owner. Unchanged.
  - The SEC deploy still runs on the merge push. The owner's merge is a PR merge, allowed under "pull requests only".
  - `docs/project-management`, `qa/reviewer/**` and feature branches are not targeted, so the assistants keep working there.
  - **Personal repositories have no "Evaluate" mode,** so the trial uses the `ruleset-test/**` pattern.
- **Negative tests** (Claude and ChatGPT, on `ruleset-test/deploy-check` only):
  - a direct push is refused;
  - a force push is refused;
  - branch deletion is refused;
  - a PR into it is mergeable by the owner and **not** by either assistant;
  - **positive:** the next real PR merged into `security-hardening-v1` deploys normally, and the served-build check is 11/11.
- **Rollback:** the ruleset → Enforcement **Disabled** (instant), or Delete. The owner is admin, so there's no lockout.

**Step 3: F1, bind the deployer identity to the deploy workflow** (after F2, so a new workflow file can't be slipped in meanwhile)
- **New condition** = the current condition **AND** `assertion.job_workflow_ref == "drknss89/darts-scorer/.github/workflows/sec-hosting-deploy.yml@refs/heads/security-hardening-v1"`.
  - Use the exact existing text plus this clause.
  - `job_workflow_ref` is a standard claim in GitHub's OIDC token. For a non-reusable workflow it equals `workflow_ref`.
  - `check_oidc.py` in the deploy job already prints `workflow_ref`, so the value can be confirmed from the last deploy log first (read-only).
- **Owner, browser:** Cloud console → IAM & Admin → Workload Identity Federation → `github-actions-security` → provider `github-actions` → **Edit** → Attribute condition → append the clause → **Save**.
- **Or Cloud Shell:**
  ```
  gcloud iam workload-identity-pools providers update-oidc github-actions --workload-identity-pool=github-actions-security --location=global --project=darts-scorer-security --attribute-condition='<current condition> && assertion.job_workflow_ref == "drknss89/darts-scorer/.github/workflows/sec-hosting-deploy.yml@refs/heads/security-hardening-v1"'
  ```
- **Compatibility:**
  - the deploy workflow file name and branch are unchanged, so the deploy keeps working;
  - renaming the deploy workflow later needs a matching condition change (document it in `SECURITY-V1-RELEASE.md`);
  - `sec-wif-negative.yml` keeps being refused (wrong ref).
- **Tests, after the change:**
  1. **Positive:** the next real merge to `security-hardening-v1` deploys (run green, served 11/11).
  2. **Negative (new):** a PR, merged by the owner under the new ruleset, adds a temporary `.github/workflows/sec-wif-negative-workflow.yml` to `security-hardening-v1`. It runs on push with `id-token: write` and only attempts the WIF exchange, expecting **refusal**. Run it only **after** the change: before it, the exchange would succeed. It does nothing else.
  3. A follow-up PR removes it.
  4. The existing ref test (`test/sec-wif-negative`) is still refused.
- **Rollback:** paste the saved previous condition. The deploy works again immediately.

**Step 4: F4b, limit which actions may run** (after a compatibility check; the risky part is GitHub Pages)
- **Proposed:** "Allow enterprise, and select non-enterprise, actions and reusable workflows" → allow **actions created by GitHub** plus `google-github-actions/auth@7c6bc770dae815cd3e89ee6cdf493a5fab2cc093`. That covers every action in section 1, including GitHub's own Pages actions.
- **"Require actions to be pinned to a full-length commit SHA": do NOT enable yet.**
  - The GitHub-managed `pages-build-deployment` workflow (which publishes LIVE) uses GitHub's own actions by tag. Whether it is exempt from that policy isn't verified, and testing it would need a push to `main`.
  - Our own workflows are already all pinned, and PR #36's self-tests enforce that for `qa-tests.yml`.
  - Revisit with a docs-only LIVE change when one is approved anyway.
- **Compatibility check before saving:** compare the allow-list with the `uses:` in every workflow on every branch (section 1) and confirm the last Pages build succeeded.
- **After:** the next merge to `security-hardening-v1` deploys; the next Pages build (whenever LIVE changes) succeeds.
- **Rollback:** select "Allow all actions" again.

**Step 5 (optional): log retention** 90 → 30 days (Settings → Actions → General → Artifact and log retention). Artifacts already set 14 days in our workflows. No compatibility risk.

## 4. What this does not change
- LIVE `main` protection is preserved.
- No workflow is activated or dispatched.
- C1 and PR #36 runner gates are unchanged.
- P1–P6, the 48-hour adoption window and rollback procedures are unchanged.
- PR #35 stays on hold until the runner's acceptance stage Q5.

## 5. Owner decisions needed (in this order)
| # | Decision |
|---|---|
| 0 | Provide the collaborator roles and the `main` ruleset bypass list |
| 1 | Approve step 1 (F4a) |
| 2 | Approve step 2 (F2 ruleset), its negative tests, and the import file (Claude prepares `deploying-branches.json` on approval) |
| 3 | Approve step 3 (F1), the temporary negative workflow PR, and its removal |
| 4 | Approve step 4 (F4b); SHA pinning stays off for now |
| 5 | Optional: approve step 5 |
