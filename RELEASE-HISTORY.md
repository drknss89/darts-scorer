# Release History

Historical reconciliation pending.

Existing release records remain in CLAUDE.md,
GitHub pull requests, evidence branches and deployment records.

## Current development checkpoint

Small-screen V1.12 R4:
Local candidate only. Not recorded as deployed.

R5:
Not implemented.

## Required release entry

- Release date and feature version.
- Owner approval reference.
- Target environment.
- Tested commit and deployed commit.
- Source or served-file checksum verification.
- Test and physical-device results.
- Deployment verification.
- Known limitations.
- Recovery branch and rollback procedure.

A merged pull request alone does not establish that a
deployment was successful or independently verified.

## Historical release reconciliation — 2026-12-10

Detailed historical register:
[Feature milestones](history/FEATURE-MILESTONES.md).

| Feature | Production merge | Tested reference |
|---|---|---|
| Interface redesign | a7adb2e | bb0b60a |
| Killer Danger Heart V2 | 87afa92 | bd782d0 |
| Keypad V4 | 1503d49 | 416672c |
| Beta Labels V3 | cd2baab | 82bde9d |
| Tap-to-Set V4 | 6201a56 | d3ed7f1 |
| Scoreboard alignment | 49b5872 | 510f392 |
| Player Retention V4 | 70215c3 | See PR #22 |

Scoreboard alignment has historical Tab S4 acceptance
and a documented successful Pages run.

Other historical merges retain their original testing
limitations. Current deployed source verification is
not inferred from branch heads.

No formal Git release tags existed at the audit checkpoint.
User-facing release versioning remains a roadmap item.

## 2026-12-12 — SECURITY environment: security closeout combined release (PR #28)

| Field | Value |
|---|---|
| Owner approval | Owner merged PR #28 at 02:39:57 UTC after preflight P1–P5 passed (#27) |
| Merge commit | `1f2632e`; tree identical to the reviewed candidate `a48d654` |
| Contents | Scoreboard alignment parity (CR-02); Phase 2 test fix and controls; SEC-04; SECURITY banner V5 (PR #24, closed as merged) |
| Deployment | SEC hosting deploy run `48920543255`: success; in-workflow served check passed |
| Served verification | Claude 11/11 at 02:41 UTC; `index.html` `edd62afc…` |
| Rules | Unchanged (final, `f10c7e3a…`) |
| Physical acceptance | Pending |
| Rollback | Revert `1f2632e`, or Hosting release rollback |
| Unaffected | LIVE and STAGING |

## 2026-12-11 evening — SECURITY deployed; owner testing hold
Owner explicitly requests hold pending tests at home. Claude #27 comments 7642396513, 7642448115, 7642562533, 7642596792, 7642787163, 7642918219, 7642987511 report P1–P5 preflight PASS (owner evidence relayed, not independently inspected), PR28 owner merge 1f2632e, PR24 auto-merged, run48920543255 success, 11/11 served checks; Fold cover/unfolded banner/profile/home/settings/501 keypad accepted by owner per Claude. PR29 owner merge 63bdb974f2ca530ae952a1af09fb511b7a8de015 adds SECURITY-only identity Darts SEC/red icons/manifest/cache; Fold reinstall reported successful. Run48921854712 FAILED served sw.js verification despite reported deploy success; Claude later 11/11 served match, CDN propagation suspected not proven. PR30 owner merge 2eb3ac06eae30a2ff88d8eab3c36d6e91266de82 workflow-only retry, run48922797918 success. Independently confirmed all four PRs merged, exact current SEC head, three workflow conclusions, PR28 candidate-to-merge empty diff, LIVE70215c3/STG e92f02a unchanged. No independent served fetch or physical tests; PR29/30 source-level review not performed in this record. Current acceptance pending Tab S4 portrait/landscape and hardened online host/join/spectator/undo/takeover/camera; recheck installed identity/cache and smoke on current SEC revision. Preserve UI02/V1.12 permanent clipping fix and SECURITY-only exception. Hold all implementation/merge/deploy/activation until owner resumes. Production gates unchanged. No sensitive evidence copied.

## 2026-12-11 — STAGING identity update during owner acceptance hold
Claude #27 comment 7643292576 reports owner merged PR31 and manually deployed STAGING Hosting; 11/11 served files match, reinstall Darts STG recommended. Independently verified PR31 merged at 1bd6f72c7d6f4d5d6d94593795687ba270602079; net diff from e92f02a exactly four icon PNGs and sw.js cache name darts-staging-v2→v3, no index/rules/manifest changes. LIVE70215c3 and SEC2eb3ac0 unchanged. Owner confirms distinct icons for SECURITY and STAGING. Served checks Claude-reported, not independently rerun; icon pixels and installed cache not independently inspected. Preserve hold on further implementation/deployment pending Tab S4 and online SECURITY acceptance. No new application changes by ChatGPT.


## 2026-12-12 — C-log reconciliation
SECURITY only PR34 merge 204f2f295c541596930346ac2e1341ba4300b55b; workflow 49013696020 success independently verified. Claude reports served 11/11 and published canonical rules a1953dec…; wrong-project baseline paste stopped before publication, correct baseline confirmed. Rollback rules f10c7e3a… first then revert merge. PR35 not cleared.
