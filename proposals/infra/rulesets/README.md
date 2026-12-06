# Production branch protection: implementation step (proposal; needs Ryan's approval to apply)

## Pre-change snapshot (taken by Claude, read-only, 2026-12-06)
- `GET /repos/drknss89/darts-scorer/rulesets` → `[]`
- `GET /repos/drknss89/darts-scorer/rules/branches/main` → `[]`
- `main` = `7cd1445`. Collaborators: `drknss89` (admin), `drknss89-claude` (write).

## Apply (Ryan, about 6 taps per file; nothing else changes)
1. On this branch, open `proposals/infra/rulesets/live-main.json` → **Raw**, and save the file.
2. Repository → **Settings → Rules → Rulesets → New ruleset ▾ → Import a ruleset** → choose `live-main.json`.
3. The form opens pre-filled. Check that it shows:
   - Enforcement **Active**.
   - Targets: **Default** and `ruleset-test/main`.
   - Bypass: **Repository admin**, "For pull requests only".
   - Rules: **Restrict deletions**, **Block force pushes**, **Require a pull request** (1 approval, dismiss stale, require approval of the most recent push).
4. Tap **Create**.
5. Repeat steps 1–4 with `nonprod-branches.json`. Bypass: Repository admin, "Always".

## Verification (Claude; read-only, plus tests on a throwaway branch only)
1. `GET rulesets` lists both rulesets. Their details equal these JSON files field for field.
2. `GET rules/branches/main` and `GET rules/branches/ruleset-test/main` each return `deletion`, `non_fast_forward` and `pull_request` (1, stale dismissed, last-push approval).
3. `GET rules/branches/security-hardening-v1` returns `deletion` and `non_fast_forward`.
4. Behaviour on `ruleset-test/main`, created from `main` **before** the import. Production `main` is never pushed to.

   | Test | Expected |
   |---|---|
   | a. Claude pushes directly | rejected |
   | b. Claude force-pushes | rejected |
   | c. Claude opens a PR and tries to merge | blocked: review required |
   | d. Claude tries to approve its own PR | refused by GitHub |
   | e. Ryan approves, then Claude merges | allowed |
   | f. Claude pushes after Ryan's approval, then tries to merge | approval dismissed, merge blocked |

5. Production unchanged: `main` still `7cd1445`, Pages deployment unchanged, no workflow run triggered on `main`.

## Rollback (Ryan; immediate, cannot lock him out: he is the owner)
- **Settings → Rules → Rulesets → (ruleset) → Enforcement status: Disabled → Save.** Reversible.
- Or delete the ruleset. The JSON files here recreate it.
- The pre-change state is "no rulesets" (snapshot above).

## Day-to-day effect
- Production changes = a PR from Claude, then **Ryan taps Approve** in the GitHub app, then merge (Claude or Ryan).
- Ryan's own emergency change = his own PR, merged with his admin bypass (pull requests only).
- Non-production branches can no longer be force-pushed or deleted, except by Ryan. Staging overlays are regenerated on new branch names instead.
