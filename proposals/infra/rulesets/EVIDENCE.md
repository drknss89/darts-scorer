# Production branch protection: evidence index (issue #10, 2026-12-06)

## Final state
- `main` = `9ce2bc5d71baef48bd255a8602c17cb8d9090172`. CODEOWNERS is valid (`* @drknss89`).
- Ruleset **28885379** "LIVE production: main" is active, target `~DEFAULT_BRANCH`, `updated_at` 2026-12-06T14:58:58-05:00.
  - Rules: deletion, non_fast_forward, and pull_request with:
    - 1 approval, stale dismissal;
    - code-owner review;
    - last-push approval;
    - extra approval for unattributed changes;
    - merge/squash only.
- **Owner-verified by Ryan:** the LIVE app loads and works normally; `/.github/CODEOWNERS` on the Pages site returns 404.

## Reports (issue #10 comments)
| Topic | Comment |
|---|---|
| Machine account verified / post-revocation | 7461813903, 7461906919 |
| Final identity separation | 7463029420 |
| Permission validation, workflow compatibility | 7463313277 |
| Trial prepared | 7463387538 |
| Trial part 1 / part 2 / part 3 | 7463543014 / 7463672720 / 7463746703 |
| Production P2 + P3 | 7463902943 |
| Production P4 + P5 | 7464010349 |

## Pull requests (kept by GitHub after branch deletion; head refs `refs/pull/N/head`)
| PR | Purpose | Outcome | Head |
|---|---|---|---|
| #14 | trial: owner approval, stale dismissal, merge | merged into `ruleset-test/main` | `d7774372d0dde305191fd357220ba91b6bd85e4b` |
| #15 | trial: CODEOWNERS replacement attempt | blocked, closed unmerged | `a79dd84` |
| #16 | CODEOWNERS to `main` | merged | `637471babd09bb8f8d8b6169916cd5b7cef6f6d3` |

## Commits
| Commit | What | Reachable after cleanup from |
|---|---|---|
| `633eb5f` | trial CODEOWNERS on `ruleset-test/main` | `refs/pull/14/head`, `refs/pull/15/head` (ancestor) |
| `0af4b20`, `d777437` | PR #14 commits | `refs/pull/14/head` |
| `a79dd84` | PR #15 commit | `refs/pull/15/head` |
| `66c79a20700cf0496e040108da381203fa467fee` | trial merge commit | **permanent preservation branch `evidence/issue-10-ruleset-trial`** (created 2026-12-06; tag creation is refused by Claude's connector) |
| `637471b` → `9ce2bc5` | production CODEOWNERS PR and merge | `main` |

## Runs and deployments
- **Pages run 47695515185:** success, `main` @ `9ce2bc5`.
- **Deployment 8331828850:** `github-pages` @ `9ce2bc5`, success.
- **No other run or deployment during the trial.**
- **Rulesets:** 28884547 is the TRIAL (to be removed); 28885379 is production.

## Preservation branch
`evidence/issue-10-ruleset-trial` → `66c79a20700cf0496e040108da381203fa467fee`. It is permanent: never delete it and never commit to it. It is included as `refs/heads/evidence/**` in the proposed non-production ruleset (deletion and force-push protection) for when that ruleset is approved.
