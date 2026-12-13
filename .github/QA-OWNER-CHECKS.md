# Owner read-only checks: F1, F2, F4 (QA runner assessment)

> **Status 2026-12-12 (owner-attested, recorded in #27):** the checks below were done, and the remediation was applied with separate owner approvals.
> - **F1:** the provider condition now also requires `workflow_ref == …/sec-hosting-deploy.yml@refs/heads/security-hardening-v1`. Applied 21:28 ET; `describe` was verified (#27 7664412238). The negative test is still a separate approval. The "expected finding" under F1 below describes the state **before** that change.
> - **F2:** ruleset 29390711 makes `security-hardening-v1` and `staging/**` owner-only (#27 2b). `main` (28885379) requires a PR but does not restrict updates. Collaborator ref deletion is untested and kept as a known gap.
> - **F4:** fork approval is required for all external contributors (F4a). Actions are limited to GitHub-created ones plus `google-github-actions/auth@7c6bc770…` (F4b, 21:32 ET). The default token is read-only, and Actions can't create or approve PRs.
> - **Still open (QA preflight, see `QA-PREFLIGHT.md`):** the names-only check of **Variables** and **Secrets**.

**Look only. Don't change, save or toggle anything on these pages.** Each check says what to look for and what to send back. The values asked for are already public (the repository id and project number are in workflow files), or they're yes/no answers. **Don't send keys, tokens, secret values or email addresses.**

## F1: is the SECURITY deploy identity tied to the deploy workflow?
1. On the phone, open `console.cloud.google.com` in the browser, signed in with the account that owns **darts-scorer-security**.
   - The project picker is at the top; choose **darts-scorer-security**.
2. Menu ☰ → **IAM & Admin** → **Workload Identity Federation** → pool **github-actions-security** → provider **github-actions**.
3. Under **Attribute conditions**, read the text.

**Send back** the condition text, or answer three yes/no questions: does it mention `repository_id`? `ref` (security-hardening-v1)? `job_workflow_ref` or `workflow_ref`?

**Alternative** (Cloud Shell, read-only):
`gcloud iam workload-identity-pools providers describe github-actions --workload-identity-pool=github-actions-security --location=global --project=darts-scorer-security --format="value(attributeCondition)"`

**Expected finding:** no `job_workflow_ref`, so F1 is open. The fix is a separate, later approval.

## F2: who can push to the branches that deploy?
1. github.com → repository → **Settings** → **Rules** → **Rulesets**.
2. For each ruleset, note:
   - name, **Enforcement** (Active / Evaluate / Disabled) and **Target branches**;
   - whether it **restricts updates or deletions**, **blocks force pushes** and **requires a pull request** (with code-owner review);
   - the **Bypass list**: is `drknss89-chatgpt` or `drknss89-claude` (or any app) on it?
3. **Settings → Branches** (classic protection): any rules listed?
4. **Settings → Collaborators**: the role of `drknss89-chatgpt` and of `drknss89-claude` (Read / Triage / Write / Maintain / Admin).

**Send back** a short list per ruleset (a screenshot is fine), plus the two collaborator roles.

**The question:** can either assistant account push directly to `main`, `security-hardening-v1` or `staging/*`?

## F4: Actions settings
**Settings → Actions → General**, note:
- **Actions permissions:** allow all / allow selected / disable. If there's a "require actions to be pinned to a full-length commit SHA" option, is it on?
- **Fork pull request workflows from outside collaborators:** which approval option?
- **Workflow permissions:** "Read repository contents" or "Read and write"? And "Allow GitHub Actions to create and approve pull requests": on or off?

**Settings → Secrets and variables → Actions:**
- **Variables tab:** the names only. Expected: no `DARTS_EMULATOR_CI` and no `DARTS_QA_RUNNER` while nothing is active.
- **Secrets tab:** the names only (expected: none).

**Send back** the answers. **Expected values:** read-only default token; no PR creation by Actions; approval required for outside contributors.

---
Post the answers on issue #27, or tell Claude in the chat. Claude records them as owner-attested, and ChatGPT reviews them. Changing any of these settings is a separate decision.
