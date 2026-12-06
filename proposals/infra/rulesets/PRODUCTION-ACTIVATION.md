# Production activation: procedure for review (NOT executed)

## Order: ruleset first, then CODEOWNERS. There is no unprotected interval.
| Step | Who | Action | Protection of `main` during and after |
|---|---|---|---|
| P0 | Claude | Read-back before: `rules/branches/main` = `[]`, `main` = `7cd1445` | (as today: none) |
| P1 | Ryan | Import `live-main.json` (Settings → Rules → Rulesets → New ruleset → Import), check, Create | **From this moment:** PR + 1 approval not from the last pusher + stale dismissal, no force push or deletion. Only Ryan can give a counting approval (the only other write user, Claude, can't approve its own PR; ChatGPT is not a collaborator) |
| P2 | Claude | Read-back: the ruleset equals `live-main.json` (rules byte-equal to the tested trial); `rules/branches/main` shows the 3 rules; `current_user_can_bypass: never` | unchanged |
| P3 | Claude | Opens PR "Add CODEOWNERS" to `main`. The only change is `.github/CODEOWNERS` = `* @drknss89`. Claude checks `mergeable_state: blocked` (read-only; **no merge attempt on main before approval**) | unchanged |
| P4 | Ryan | Approves the PR (Claude merges with the approved head SHA) or merges it himself | the CODEOWNERS PR itself went through the protected path |
| P5 | Claude | Read-back: `codeowners/errors?ref=main` = `[]`, `main` = merge commit, the ruleset is unchanged, Pages run result | **From here:** code-owner review (`@drknss89`) is enforced as in the trial |

**Why this order:**
- The reverse order (CODEOWNERS first) would put a production change through an unprotected `main`.
- Before CODEOWNERS exists, `require_code_owner_review` has no owners to require. The rule still needs 1 approval, and only Ryan can supply one. That is the same practical guarantee.
- **Untested edge:** if GitHub treats "code-owner review required, but no CODEOWNERS file" as unsatisfiable, Ryan merges the P3 PR with his admin bypass (pull requests only). It is still a reviewed PR, and still not a direct push.

## Expected GitHub Pages deployment
- Pages builds `main` with the legacy branch build ("pages build and deployment", Jekyll; `main` has no `.nojekyll`) on **every** change to `main`. Every past Pages run was on `main`.
- **Merging P3 will therefore start one Pages build and deployment of the new `main` commit.**
- **Expected site output: identical.** Jekyll leaves out paths that start with `.`, so `.github/CODEOWNERS` is not published. No application file changes.
- **The GitHub Actions run count rises by 1, plus a `github-pages` deployment at the new SHA. This is a production deployment with unchanged content,** and it is the reason P3/P4 need explicit approval.
- **Verification:**
  - Claude checks the run conclusion and the deployment SHA.
  - The published-file comparison needs someone outside this session (the session cannot fetch `drknss89.github.io`). Ryan, or ChatGPT, opens https://drknss89.github.io/darts-scorer/ and https://drknss89.github.io/darts-scorer/.github/CODEOWNERS. Expected: the app loads as before, and the second URL returns 404.

## Rollback
| Situation | Action | Who |
|---|---|---|
| Ruleset misbehaves | Settings → Rules → Rulesets → "LIVE production: main" → Enforcement **Disabled** (instant, reversible) or Delete. The pre-state is "no rulesets on main" | Ryan (owner, so no lockout) |
| CODEOWNERS wrong | Revert PR (needs Ryan's approval), or Ryan's own PR with admin bypass | Claude opens, Ryan approves |
| Pages build fails after P4 | Content is unchanged, so re-run from Actions, or a revert PR; the previous deployment (`7cd1445`) stays live until a new one succeeds | Ryan / Claude |
| Emergency direct push needed | Disable the ruleset, push, re-enable (PR-only bypass does not allow direct pushes) | Ryan |

## Verification requirements after activation
- **Read-back:** ruleset JSON equality; `rules/branches/main`; the code-owner request appears on the next PR; `mergeable_state` blocked until Ryan approves.
- **No behavioural push tests against production `main`:** a failure would change production. The behavioural evidence is the trial on `ruleset-test/main` with byte-identical rules.

## Limitations
- The bypass list is not readable by non-admins. The admin PR-only bypass is not behaviourally tested.
- Deletion protection is shown only by read-back (connector blocks deletion attempts).
- ChatGPT's inability to approve rests on permissions.
- App installation permissions are screenshot evidence (vendor trust).
- Full-SHA enforcement stays off (Pages compatibility).
- `nonprod-branches.json` is not activated.
- The TRIAL ruleset and the `ruleset-test/*` branches remain until Ryan removes them; they are harmless.
