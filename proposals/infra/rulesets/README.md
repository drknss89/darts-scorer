# Production branch protection (issue #10)

## Files
| File | Purpose | Status |
|---|---|---|
| `trial-ruleset-test-main.json` | Temporary ruleset, targets **only** `ruleset-test/main` | to be imported by Ryan now |
| `live-main.json` | Production ruleset: identical rules, target = default branch only | prepared; activation needs separate approval after the trial |
| `CODEOWNERS` | `* @drknss89` (becomes `.github/CODEOWNERS`) | already on `ruleset-test/main` (commit 633eb5f); added to `main` only through an approved PR |
| `nonprod-branches.json` | No deletion or force push on `security-hardening-v1`, `staging/**`, `backup/**`, `qa-evidence` | prepared, **not** to be activated yet |

## Rules (trial and production are identical)
- **Pull request required**, with:
  - at least **1 approval**;
  - **code-owner review required** (only `@drknss89`);
  - **stale approvals dismissed** on new commits;
  - **approval of the most recent reviewable push required**, from someone other than whoever pushed it.
- **No deletion, no force push.** A pull request is required, so direct pushes are refused.
- **Bypass:** only *Repository admin* (Ryan is the only admin), mode **"For pull requests only"**. No automation account or GitHub App is on the list.
- **CODEOWNERS and `.github/workflows/**`** are files on the protected branch. Changing them needs the same PR and code-owner approval. GitHub takes CODEOWNERS from the **base** branch, so a PR that edits it is still judged by the current one.

## Owner bypass: what it does and doesn't do
- Ryan can merge his **own** PR without a second approval. His own approval can't count, because GitHub doesn't allow approving your own PR.
- In "pull requests only" mode, direct push, force push and deletion stay blocked, even for Ryan.
- **Emergency:** if Ryan ever needs a direct push or deletion, he disables the ruleset for that moment.
- Nobody else, including both automation accounts, can bypass.

## Activate the trial (Ryan)
1. On branch `proposal/infra-automation`, open `proposals/infra/rulesets/trial-ruleset-test-main.json` → **Raw** → save the file.
2. Repository **Settings → Rules → Rulesets → New ruleset ▾ → Import a ruleset** → choose the file.
3. Check the form:
   - Enforcement **Active**.
   - Target **only** `ruleset-test/main`.
   - Bypass: Repository admin, *For pull requests only*.
   - Rules: Restrict deletions; Block force pushes; Require a pull request (1 approval, dismiss stale approvals, require review from Code Owners, require approval of the most recent reviewable push).
4. **Create.**

## Rollback
- Settings → Rules → Rulesets → the ruleset → **Enforcement status: Disabled** (reversible) or **Delete**.
- The pre-change state was "no rulesets".
- Ryan is the owner, so there's no lockout path.
- Disposable branches `ruleset-test/*` are Ryan's to delete afterwards.
