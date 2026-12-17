# Release History

## Current reconciliation — 2026-12-17 (DOC-01)

Owner approved documentation-only publication (A&P). ChatGPT, 02 — Master Roadmap. Recovery baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. All 49 IDs and numbered ownership preserved. Latest verified source heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; APP-02 951e37a7b03403d58887bc6e6d93a54bbdab41ae; probe 8b752d224457eb69710197c48334963c16db062e. Source identity only, not current served verification.

- QA-01/REL-03 (09/08): PRs 36/40/41 merged; runner implementation is not qualification. Rev6e Claude-reported 121/121 offline; prior ChatGPT targeted 32/32 executions (one duplicate vector), not full suite. Earlier rev6c/6d unsupported execution claims excluded. See [review](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7758170218). Exact raw fingerprints, full-suite evidence and fresh exact-SHA owner authorization required before hosted diagnostic. Q5a FAIL 617/618; Q5b and PR35 HOLD. PR34 merged; PR35 unmerged at 80e2741fd6a4052146b7a704810d7a5ccbae1902.
- UI-01/02/04, UI-05/ANIM-01 (04/05/09): 3E.2A offline readiness withheld. Prior host regression 10/10, independently reviewed archive 37/37 entries, enumerated historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending. Claude review requested; no candidate execution. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Preserve local recovery evidence, G5-FB06/G5-LD05 deferred unresolved, legacy diagnostic hold and hardened G4-01/02 verification.
- APP-02 (03): 687 isolated checks recorded, not full gameplay acceptance; recovery c2e0fd7; all-game matrix, browser, persistence, statistics, multiplayer and Claude independent review pending. UI-03 dependency review only before isolated work.
- DOC-01.3 label creation complete per newer records (50 labels); classification DOC-01.4 separately controlled. Preserve SPECTATOR-DESIGN-SPECIFICATION.md (planning, SPEC-06 proposed) and STATISTICS-EVIDENCE-INVENTORY.md (55 proposed traceability requirements; STAT-01/REPORT-01 deferred, STAT-02 approved planning, FUT-03 proposed). No new feature approvals.
- Inventory at reconciliation: 70 branches returned, 10 open issues, five open PRs (#18/19/20/26/35). Preserve all; housekeeping proposals require approval. Issue27 migration notification 7795654030 latest returned at prior read; coordinate via 01 before overlapping work.

Option S, P1–P6, minimum 48h transition subject to adoption, rollback rules, reciprocal independent testing and G.1–G.10 remain mandatory. No new tests, application changes, merge, activation or deployment in this documentation task. Full historical conversation/PR/source reconciliation and served verification incomplete. Prior dated entries retained as history; this summary supersedes stale status statements only, not approvals. See ROADMAP.md, CURRENT-STATUS.md and assistant task registers for continuation.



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
