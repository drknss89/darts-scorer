# Cross-environment synchronization — preparation audit
2026-12-11. Owner authorized phone-accessible read-only source audit and documentation/planning only. INT-01 / QA-01 primary Testing, Bugs & Releases; General Updates coordination; Security, Gameplay, Graphics/UI, Stats and App Management support.

## Fresh comparison
GitHub main base 70215c31cad8c9920581a050e355950ddf19810c; common ancestor 0d1af8fba742a8570eb70720f9afa1561f9f68aa for all three comparisons.
| Branch | Ahead | Behind | index.html changed lines from common ancestor |
|---|---:|---:|---:|
| staging/scoreboard-alignment | 22 | 10 | 344 |
| security-hardening-v1 | 21 | 10 | 1784 |
| feature/small-screen-gameplay-v1 | 26 | 10 | 1090 |
Counts are ancestry, not missing features. Compare output is not a direct endpoint diff. Exact current head SHAs beyond main not refreshed in this pass.

## Source asset evidence
Blob prefixes, not commit IDs or served hashes.
| Asset | LIVE | STAGING | SECURITY | Graphical |
|---|---|---|---|---|
| index.html | 9f8e73b | f4ae0d6 | ed57700 | b7faf7a |
| animation-engine.js | a2c71af | a2c71af | a2c71af | a2c71af |
| halveit-anim.js | 21541b6 | 21541b6 | 21541b6 | 21541b6 |
| camera.html | 5d980da | 52c611c | fcb905c | 52c611c |
| manifest.webmanifest | 937e955 | 484ad06 | 937e955 | 484ad06 |
| sw.js | 60ab7bd | a473140 | 60ab7bd | a473140 |
Two shared animation assets byte-identical by blob identity; no synchronization indicated for these published assets. Local R5 excluded. Main file differs everywhere. Camera and installed identity/cache assets require environment-aware review. killer-deaths.js lookup unavailable on main/staging; no inference of missing feature.

## Feature inventory and prioritization
Historical register reviewed; marker scans in all four index.html files find Tap-to-Set, keypad preferences, rematch restoration, Danger Heart and beta labels. Presence is not version equivalence or behavior proof. Marker scans for scrollIntoView and selected spectator names returned no matches; alternative implementations possible. 
| Feature | LIVE | STAGING | SECURITY | Graphical | Action |
|---|---|---|---|---|---|
| Lineup/rematch | V4 merge recorded | V2 merge recorded | V4 merge recorded | Marker present | First targeted semantic review; medium/high |
| Tap-to-Set | V4 merge recorded | Marker present | Marker present | Marker present | Review full input/undo and score behavior; medium/high |
| Keypad V4 | Historical merge | Marker present | Marker present | Marker present | Review preference/layout versions; medium |
| Danger Heart V2 | Historical merge | Marker present | Marker present | Marker present | Review life transitions; lower relative risk |
| Beta/settings V3 | Historical merge | Marker present | Marker present | Marker present | Separate labels from security join behavior; medium/high |
| Professional gameplay V2/home/interface | Historical interface merge; exact V2 unknown | Review | Review | Review | Preserve approved design; high |
| Checkout routes, Lives, scrolling | Reconcile | Reconcile | Reconcile | Reconcile | Review rules and existing partial work |
| Spectator variants, leg starter, placements, Cricket centering/closure, handicap, instructions | Approved concepts/planning or pending; implementation not established | Review | Review | Review | Not automatic sync candidates |
| R5 small-screen/animation lifecycle | Not released | Not released | Integration pending | Newer local candidate unverified | Hold pending final gates |
| Security V1 | Blocked | Reconcile | Under review | Legacy test compatibility concern | Hold pending security acceptance |
| Stats/reports, About/support, premium, future integrations | Existing approved backlog or proposed | Reconcile | Reconcile | Reconcile | Preserve backlog; no new implementation authorization |
All served builds unverified. Full semantic feature inventory incomplete; no runtime tests. Historical FEATURE-REGISTER.md contains superseded R5 wording; use current checkpoint and newer evidence.

## Permanent synchronization procedure
For each completed feature record approved scope, source SHA, exact patch/dependencies, target branch, current implementation, tests and evidence, reviewer, recovery point, environment configuration exclusions, owner authorization, deployment and served verification. Evaluate all eligible branches; record reasons for intentional divergence. Never wholesale merge environment-configured branches or overwrite active security/local work. Separate common application code from environment config as future architecture proposal only. Test target-specific regression before promotion. Preserve security, data integrity, accessibility and all approved features. No gate waived. Weekly audit checks divergence.

## Recommended execution sequence
1. Refresh exact branch heads and PR/issue evidence, reconcile feature-level source regions and current served identity. 
2. Review Danger Heart and isolated cosmetic fixes first for low-risk candidates; retention V4 vs V2 next as known historical divergence, then Tap-to-Set/keypad/settings; actual patch order depends on dependencies.
3. Coordinate with Claude; preserve local R5 and exact recovery evidence before overlapping edits. Review hardened protocol compatibility; do not transplant legacy auth/join paths.
4. Obtain separate approval for controlled integration branch and scoped patches; test in isolation, independent review, applicable physical acceptance, staging then explicit production approval and served/rollback verification. Security target acceptance separately required.
5. Continue existing R5 G.8–10 and security gates; no release shortcut.
Phone preparation partial: fresh branch comparison, six asset hashes, targeted marker scan and initial expanded matrix complete; full semantic review, PR/issue refresh, served verification and local evidence remain outstanding. No code changes, merges, deployment, settings or runtime tests.

## Phase 2 — targeted exact source comparison, 2026-12-11
Re-fetched all four index.html blobs; unchanged from Phase 1. Exact text equality across all four: restoreRematchLineup region (27 lines), dangerHeart region (4), renderKillerBoard region (24), seven Danger Heart CSS matching lines, six retention-related matching lines. Regions extracted from named function start to next top-level function marker; matching-line scans are not exhaustive semantic analysis. Danger Heart source alignment established for inspected rendering, CSS and activation; no patch indicated. Rematch restoration aligned in inspected region; full lineup persistence, callers and V2/V4 historical provenance remain unresolved. Tap-to-Set preview line identical; broader marker lines differ in all four (4/5/1/5 lines LIVE/STG/SEC/DEV); do not copy blindly. Keypad marker lines group LIVE+SEC (6) and STG+DEV (12); default preference line identical; layout differences require review. Beta marker lines group LIVE+STG+DEV (5) vs SEC (5); security-specific join instructions intentional and must be preserved. No runtime tests or served verification. No application changes. Next: inspect complete input/undo, lineup persistence and keypad render paths; refresh PR provenance and served identities; coordinate Claude before any patch. Existing gates remain.

## Phase 3 — targeted gameplay/settings comparison, 2026-12-11
All four published index.html files inspected. Exact selected function-region equality: localProfileKey, restoreRematchLineup, submitScore, halveScore, camSettingsHtml, tapFeedback, settingsNavPush, openSettingsSection, closeSettingsSection, leaveSettings, renderSettings. 33 matching lines referencing settings.players/links/teamOf, localProfileKey or restoreRematchLineup identical across four; historical retention V2/V4 provenance still unresolved, no patch justified by these regions. Undo and reverseScoreMarkup differ in SECURITY; preserve hardened history/interaction paths. Input marker lines group LIVE/STG/DEV vs SEC. fitScoreTags differs LIVE vs STG/DEV; SECURITY region not returned by bounded extractor, not proof of absence. Broader keypad marker lines differ across all four (40 LIVE,127 STG,44 SEC,140 DEV); STG/DEV include professional gameplay styling, SEC includes contrast/accessibility adjustments. Do not overwrite either. No runtime or served verification. Next refresh PR provenance, full persistence and event paths, compatibility and deployment evidence. No code changes or deployments. Phase 2 audit entry present on reread after exact readback mismatch; full equality not established.

## Phase 4 — PR provenance and deployment evidence, 2026-12-11
Direct PR retrieval confirms #5 Tap-to-Set V4 merged Dec 2; historical simulation 120/120 checkout stability, 10/10 scoring equivalence, 49/49 validation, physical/live Firebase pending in PR body. #21 staging V2, #22 production V4, #23 security V4 all merged Dec 9. #22 body explicitly says exact four reviewed index.html hunks from #21 applied uniquely; #23 describes four reviewed V4 hunks. #22 records historical staging 24 regression,19 independent browser,10 owner device tests; not newly executed. Earlier source equality plus provenance supports removing retention from immediate patch queue, not certifying complete runtime equivalence. #24 SECURITY banner and #26 graphical V1.11 remain open drafts. #26 explicitly do not merge; local newer candidate not reconciled. Historical commit lookup: main 70215c3 (#22), staging e92f02a (#21), security 70d54a2 (#23), graphical 3185ee1 (V1.11). Push workflow query returned successful SEC hosting deploy for 70d54a2; no runs returned for other three SHAs, not proof of deployment failure. Current branch tips beyond main and served identity not established by these historical queries. Search is:pr returned eight issue-like records, is:pr is:merged returned empty despite direct merged PR evidence; use direct retrieval, no exhaustive inventory claim. No runtime tests, code changes or deployments. Preserve release gates; next targeted provenance for remaining historical features and current served verification.

## Phase 5 — historical interface provenance, 2026-12-11
Direct records #1–4 and #12 confirm production merges of interface redesign, Danger Heart V2, keypad V4, beta/settings V3 and scoreboard alignment/automatic scrolling. #3 historical 10/10, 21 games,25/25 preferences,38/38 simulated multiplayer,16=16 DB operations; real devices/Firebase pending in body. #4 historical 7/7,60/60 preview configurations,5080 gameplay buttons unchanged. #2 internal zero-life trigger and reduced motion confirmed in PR description. #7–9 remain open issues for professional V2 independent review and isolated staging; exact candidate 16e8f754, not production authorization. #11 records owner staging deployment Dec 5 and #12 production port of 1309899, validated staging bc8be69, owner Tab S4 test; explicitly excludes professional V2, uses Classic layout across styles. Thus graphical differences intentional in historical scope; do not blindly copy. #13 instructions open; #14 disposable ruleset trial merged, #15 negative trial closed unmerged, #16 CODEOWNERS merged, #17 disabled C1 patch merged; preserve security boundaries. #18 capability PR and #19/#20 superseded retention candidates open; no closure authorized. Direct retrieval of 17 records this phase; no new runtime tests or served verification. Next: compare exact approved V2 candidate against published branches and local candidate when accessible; review deployment evidence, coordinate independent security review. No application edits or deployments.

## Phase 6 — original Professional Gameplay V2 candidate comparison, 2026-12-11
Fetched index.html at exact candidate 16e8f754b9bee5ad15f3c7602e5f8bd3d2122906 (blob d6e7b85) and four published branches. Candidate matching-line counts (LIVE/STG/SEC/DEV): professional CSS markers 0/10/0/10 of 10; history markers 23/24/23/24 of 24; contrast markers 3/5/3/5 of 5; responsive markers 5/9/7/9 of 11; data-keypad markers 23/72/23/72 of 72. Counts are exact candidate line membership, not unique feature coverage or behavioral proof; overlapping patterns and changed lines possible. STG/DEV retain all inspected professional and keypad candidate lines; LIVE/SEC lack professional marker block. renderHome selected region identical across all five; renderGame differs in all four vs candidate; reverseScoreMarkup differs only SEC. fitScoreTags unavailable in original candidate extractor. Preserve newer responsive and security contrast changes; no wholesale older V2 port. Recommend integrate final graphical candidate after existing gates, with explicit V2 acceptance checklist and security review. No runtime or served verification; unpublished R5 unavailable. No application edits or deployments.
