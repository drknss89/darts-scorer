# Security remediation proposal: F1, F2, F4 (QA runner assessment), reconciled with the actual workflows. Revision 2

**Revision 2** (after ChatGPT review 7663203918 and the owner baseline 7663223938 / 7663233775):
- F2 now enforces owner-only merge, and is qualified on a disposable ref before the real targets.
- F1 uses the claim proven in our own deploy log (`workflow_ref`) and adds read-only identity checks; the negative test is exchange-only.
- F4 inventories the managed Pages workflow.
- Logs stay at 90 days during qualification.
- The lockout claim is removed.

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
- **Baseline now known** (owner screenshots and export, 7663223938 / 7663233775; the raw files stay private):
  - **Collaborators:** exactly two direct collaborators, `drknss89-chatgpt` and `drknss89-claude`, both "Collaborator". In a personal repository that is **write** access; there's no granular role to pick.
  - **`main` ruleset:** active on the default branch; deletion and force push blocked; PR required with 1 approval, stale dismissal, code-owner review, latest-push approval and approval of unattributed changes; merge or squash; bypass = Repository admin, **pull requests only**; no required checks, no thread resolution. The export is kept privately, but restoring from it has **not** been tested.
  - **Consequence:** on `main`, a PR still needs the owner's code-owner approval, but a write collaborator could press **Merge** on a PR the owner has already approved. The rules above don't stop that.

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

**Step 2: F2, owner-only changes to the deploying branches.** Two separately approved stages.
- **Design:** a ruleset whose **"Restrict updates"** rule allows only bypass actors to move the branch. The bypass is **Repository admin, "For pull requests only"**:
  - the owner can merge PRs, but can't push directly;
  - the two write collaborators can open PRs but can't merge or push.

  This is on top of: PR required (code-owner review, stale dismissal, latest-push approval), no force push, no deletion. Requiring a PR alone doesn't make the merge owner-only, which is why the update restriction is needed.
- **Stage 2a, qualify on a disposable ref only:** the ruleset targets **only** `refs/heads/ruleset-test/**`.
  - **Tests:**
    - each assistant: direct push refused; force push refused; deletion refused; merging an owner-approved PR refused (the button is disabled, or the API returns 405/422);
    - the owner: PR merge works; direct push refused;
    - CODEOWNERS (`* @drknss89`) is read from the base branch;
    - the effective permissions of both assistant tokens (read via the API by each assistant).
  - **Stop and redesign** if the owner can't merge, or an assistant can.
- **Stage 2b, separate approval after 2a passes:** the same rules on `refs/heads/security-hardening-v1` and `refs/heads/staging/**`.
  - Positive check: the next real merge deploys SEC, served 11/11.
  - `nonprod-branches.json` (no deletion or force push) covers `backup/**`, `qa-evidence` and `evidence/**`, where the assistants still push evidence.
- **`main` (LIVE) is not touched by this step.** Adding owner-only merge there (the same update restriction) is a separate, later decision, taken after 2a has shown how it behaves.
- **Compatibility:** the assistants already deliver by PR. `docs/project-management`, `qa/reviewer/**` and feature branches aren't targeted. Personal repositories have no "Evaluate" mode, which is why the disposable ref is used.
- **Rollback:** Settings → Rules → the ruleset → Enforcement **Disabled** (or Delete). This needs the owner's admin access to the repository settings. Rulesets don't restrict settings pages, but **losing access to the owner account is a separate risk this doesn't address.** No claim is made that a lockout is impossible.

**Step 3: F1, bind the deployer identity to the deploy workflow** (after stage 2b, so no new workflow file can reach the branch meanwhile)
- **Which claim:**
  - The deploy job's `check_oidc.py` prints claims decoded from the **actual OIDC token** (claim values only, never the token). The deploy of PR #34's merge (run 49013696020) shows `"workflow_ref": "drknss89/darts-scorer/.github/workflows/sec-hosting-deploy.yml@refs/heads/security-hardening-v1"`.
  - `workflow_ref` is therefore proven to exist with that exact value for this direct (non-reusable) workflow. **Use `assertion.workflow_ref`.**
  - `job_workflow_ref` isn't printed by our check, so its presence and value are unproven here. It isn't used. If it's ever wanted, first add it to the printed claim list through a reviewed change.
- **New condition** = the current condition text, unchanged, **AND** `assertion.workflow_ref == "drknss89/darts-scorer/.github/workflows/sec-hosting-deploy.yml@refs/heads/security-hardening-v1"`.
- **Read-only checks first (Cloud Shell):**
  - `gcloud iam workload-identity-pools list --location=global --project=darts-scorer-security`
  - `gcloud iam workload-identity-pools providers list --workload-identity-pool=github-actions-security --location=global --project=darts-scorer-security`: every pool and provider. Any other provider that trusts GitHub needs the same review.
  - `gcloud iam service-accounts get-iam-policy github-security-deployer@darts-scorer-security.iam.gserviceaccount.com --project=darts-scorer-security`: who may impersonate the deployer. Expected: only the `principalSet` for this pool, restricted to this repository.
  - `gcloud projects get-iam-policy darts-scorer-security --flatten=bindings --filter="bindings.members:github-security-deployer" --format="value(bindings.role)"`: the deployer's roles (expected: Hosting only).
  - Send the role names and principal types, with identifiers redacted.
- **Owner change, separate approval:** console → IAM & Admin → Workload Identity Federation → `github-actions-security` → `github-actions` → Edit → Attribute condition → append the clause → Save. Or `gcloud iam workload-identity-pools providers update-oidc github-actions … --attribute-condition='<current text> && assertion.workflow_ref == "…"'`.
- **Positive test:** the next real merge to `security-hardening-v1` deploys; served 11/11.
- **Negative test (exchange-only; separate approvals to add it to `security-hardening-v1` and to remove it):**
  - A temporary workflow `sec-wif-negative-workflow.yml` on push, with `id-token: write` and **no** service-account impersonation. It does one STS token exchange (as the existing `sec-wif-negative.yml` "direct" step does) and prints **only** the HTTP status and the STS `error` / `error_description` fields:
    - **PASS** only if STS refuses with the attribute-condition rejection;
    - any other refusal (network, audience, malformed) is **INCONCLUSIVE**, and the job fails;
    - **success** is **FAIL**: the returned federated token is never printed, stored or used, and the job fails immediately.
  - No resource is read or written. Run it only after the change (before it, the exchange would succeed).
- **Rollback:** paste the saved previous condition. The deploy works again on the next push.

**Step 4: F4b, limit which actions may run** (after a compatibility check; the risky part is GitHub Pages)
- **Proposed:** "Allow enterprise, and select non-enterprise, actions and reusable workflows" → allow **actions created by GitHub** plus `google-github-actions/auth@7c6bc770dae815cd3e89ee6cdf493a5fab2cc093`. That covers every action in section 1, including GitHub's own Pages actions.
- **"Require actions to be pinned to a full-length commit SHA": do NOT enable yet.**
  - The GitHub-managed `pages-build-deployment` workflow (which publishes LIVE) uses GitHub's own actions by tag. Whether it is exempt from that policy isn't verified, and testing it would need a push to `main`.
  - Our own workflows are already all pinned, and PR #36's self-tests enforce that for `qa-tests.yml`.
  - Revisit with a docs-only LIVE change when one is approved anyway.
- **Inventory before saving** (read-only):
  - every `.github/workflows/*` on every branch (section 1);
  - the managed `pages-build-deployment` run log of the last LIVE build, for the exact actions it uses (they're GitHub-owned, e.g. `actions/upload-pages-artifact`, `actions/deploy-pages`), so that "allow actions created by GitHub" provably covers it;
  - confirm the last Pages build succeeded.
- **After:** the next merge to `security-hardening-v1` deploys; the next Pages build (whenever LIVE changes) succeeds.
- **Rollback:** select "Allow all actions" again.

**Step 5: log retention.** Keep **90 days** during qualification, so the evidence stays reviewable. Revisit after Q6. Evidence is kept sanitised and minimal (no tokens, no raw JWTs, no personal data).

## 4. What this does not change
- LIVE `main` protection is preserved.
- No workflow is activated or dispatched.
- C1 and PR #36 runner gates are unchanged.
- P1–P6, the 48-hour adoption window and rollback procedures are unchanged.
- PR #35 stays on hold until the runner's acceptance stage Q5.

## 5. Owner decisions needed (in this order)
| # | Decision |
|---|---|
| 0 | Done (7663223938, 7663233775): roles and `main` ruleset baseline recorded; the export is kept privately (restoring it is untested) |
| 1 | Approve step 1 (F4a) |
| 2a | Approve stage 2a: a disposable-ref ruleset with owner-only updates, plus its tests (Claude prepares the import file on approval) |
| 2b | After 2a passes: approve the deploying-branch targets |
| 3 | Read-only identity checks; then approve the F1 condition change; then, separately, the exchange-only negative workflow and its removal |
| 4 | Approve step 4 (F4b); SHA pinning stays off for now |
| 5 | None now (retention stays at 90 days) |
