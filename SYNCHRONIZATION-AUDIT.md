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

## Phase 7 — current branch heads, deployment and owner visual evidence, 2026-12-11
Refreshed exact branch heads: LIVE 70215c31cad8c9920581a050e355950ddf19810c; STG e92f02aa0bc05d7912f71dfec717b8ec567b2c9c; SEC 70d54a20bc8ba0267253432f80b3b42462078dbf; DEV 3185ee16a3dd5b40b8fa81034e341ed6427eb55a. LIVE dynamic event Pages workflow success run 48232882865; SEC push hosting success run 48239030833; STG push/dynamic returned no runs (manual deployment possible, not failure); DEV no runs expected for development baseline, no deployment asserted. Owner supplied two phone screenshots: identified LIVE flat 501 scoreboard vs STG professional rounded cards, throwing/waiting, ROUND, AVG/LEGS, HIT/LEFT/RND history headings and themed history panel; both metallic keypad. Use sanitized descriptive visual acceptance reference only; screenshots contain personal name, do not publish originals. Screenshots do not establish exact served revision, device cache freshness or runtime acceptance. Release history/current status/handoff reviewed; served verification still pending. Next laptop-ready checklist: capture fresh served asset hashes and environment identity without credentials; reconcile local R5 and exact source; verify STG deployment evidence; preserve V2 visual acceptance and SEC contrast/interaction; coordinate Claude, then separately authorize controlled integration and full regression. No application edits, tests or deployments.


## Independent review — Claude, 2026-12-11 (read-only)

**What this review is.** The owner authorized a read-only, documentation-only review of Phases 1–7 above. No application code, branch, PR, security control, Firebase configuration, workflow or deployment changed. Claude did not see or touch the unpublished graphical R5 candidate, and no existing test evidence was altered.

**How each claim is labelled:**

| Label | Meaning |
|---|---|
| **[V]** | Verified by Claude in this review, with the command evidence summarised |
| **[H]** | Historical report from an issue, PR or earlier test; not re-executed |
| **[A]** | Assumption or inference |
| **[R]** | Recommendation |

**Baseline used.**
- Documentation branch head reviewed: `914989c`.
- Heads re-fetched 2026-12-11 ~23:00 UTC [V]:

| Environment | Branch | Head |
|---|---|---|
| LIVE | `main` | `70215c31cad8c9920581a050e355950ddf19810c` |
| STAGING | `staging/scoreboard-alignment` | `e92f02aa0bc05d7912f71dfec717b8ec567b2c9c` |
| SECURITY | `security-hardening-v1` | `70d54a20bc8ba0267253432f80b3b42462078dbf` |
| Graphical (published) | `feature/small-screen-gameplay-v1` | `3185ee16a3dd5b40b8fa81034e341ed6427eb55a` |

- Other heads relevant here [V]:
  - `staging/security-hardening-v1` `d28dc1a`;
  - `staging/professional-v2` `f18edd4`;
  - `professional-gameplay-ui` `16e8f75`;
  - `infra/i4-review` `1310b48`;
  - `proposal/infra-automation` `da9fddc`.
- **Naming note.** A branch literally named `development` exists at `17943c7` (main before retention V4, same commit as `backup/pre-retention-v4-production-20261209`). It is **not** the graphical branch called "DEV" in Phases 1–7. [R] Use "GFX" for the graphical branch in future records.

### A. Verified facts that change or strengthen Phases 1–7

1. **Ancestry, not just markers [V].** Each of these production merge commits is an ancestor of all four published heads, and no revert was found:
   - interface redesign `a7adb2e`;
   - Danger Heart V2 `87afa92`;
   - Keypad V4 `1503d49`;
   - Beta/Settings V3 `cd2baab`;
   - Tap-to-Set V4 `6201a56`.

   This is stronger evidence than the Phase 1–3 marker scans that these features exist in every branch.

   Supporting checks [V]:
   - The inline Killer deaths v2 `Reaper` block is byte-identical in all four.
   - The blobs of `animation-engine.js` (`a2c71af`), `halveit-anim.js` (`21541b6`) and `killer-skull.webp` (`3257d8e`) are identical in all four.
   - `renderHome` is identical in all five branches compared, including `16e8f75`.
   - `submitScore` is identical in all four.
2. **Retention V2/V4 is one patch [V].** The changed `index.html` lines of PR #21 (`bc8be69..e92f02a`), #22 (`17943c7..70215c3`) and #23 (`e034d14..70d54a2`) are byte-identical: 50 changed lines, the same SHA-256 over the +/- line set. The regression test blob `.github/feature-tests/retain-player-lineup.cjs` is `f155ebc` in all four heads. "V2" on STAGING versus "V4" elsewhere is a PR naming artifact, not a code difference.
   - Exception: `staging/security-hardening-v1` (`d28dc1a`, a frozen staging-tooling branch) has no retention code.
3. **SECURITY lacks Scoreboard Alignment & Automatic Scrolling entirely [V].**
   - `70d54a2` contains 0 occurrences of `fitScoreTags`, `syncBoard`, `boardReveal`, `modeLabels` and `lt-stack`.
   - None of `49b5872`, `510f392` or `1309899` is its ancestor.
   - Phase 3 recorded this as "not returned by bounded extractor, not proof of absence". The absence is now confirmed.
   - The #11/CLAUDE.md note about a trial merge into `security-hardening-v1` was a trial only; it was never applied.
4. **Professional Gameplay V2 presence [V].** Against the exact candidate `16e8f75` (86 added `index.html` lines relative to `0d1af8f`):

   | Branch | Exact V2 lines present | V2 markers present (26 total) |
   |---|---|---|
   | STAGING `e92f02a` | 83 of 86 | 26 |
   | GFX `3185ee1` | 83 of 86 | 26 |
   | LIVE `70215c3` | 2 of 86 | 0 |
   | SECURITY `70d54a2` | 2 of 86 | 0 |

   - The 26 markers are the `gp-*` classes, `--gp-*` variables, THROWING/WAITING and LEG/SET COMPLETE/FINISHED.
   - The 3 V2 lines that differ in STAGING/GFX were evolved by later scoreboard-alignment and staging-label work: the `gp-turn` header, the 2-player ROUND middle and the loading screen.
   - This agrees with Phase 6.
5. **Served identity**
   - **STAGING [V].** Claude fetched the live staging site at 2026-12-11 23:06 UTC from Claude's cloud network vantage point.
     - All 11 allowlisted files are byte-identical (SHA-256) to `e92f02a`: `index.html` `dcf4ed2c…`, plus camera, sw, manifest, the two animation modules, the skull and the 4 Precision V3 icons.
     - Last-Modified is 2026-12-09 04:33 GMT, matching the owner's #10 note "Deploying staging Hosting now — Player Retention V4".
   - **SECURITY [V].** The run `48239030833` log shows two things:
     - the 11-file build manifest;
     - an in-workflow served check: 4 files (`index.html` `b82ab92b…`, `camera.html`, `sw.js`, `manifest.webmanifest`) equalled the build at 05:50:37Z on 2026-12-09.

     Claude rebuilt `70d54a2` offline with the committed `tools/build_sec.py`, and all 11 hashes are identical to that log. SECURITY was therefore serving `70d54a2` at deploy time. Its current served state was not re-checked, because the host is not reachable from this session.
   - **LIVE [V/A].**
     - [V] The GitHub deployments API shows `github-pages` deployment `8400251131` for `70215c3`, status `success` at 05:02:26Z on 2026-12-09.
     - [A] The bytes were not compared, because `drknss89.github.io` is not reachable from this session.
     - Expected LIVE SHA-256 at `70215c3`:
       - `index.html` `6fe078fd76c4e85ccb3b8cbf40ceb68c2d561bcd20db29cc74d5ea5f087eb236`
       - `camera.html` `37bd3d93fbec4a691661681df8a7bc9b23029b33e09c141e47dec9ad848c9630`
       - `sw.js` `0ac20a47…f5fe2b6`
       - `manifest.webmanifest` `12d4e736…4f597`
6. **SECURITY installed identity [V].**
   - The SECURITY build serves the same `sw.js` and `manifest.webmanifest` as LIVE (identical hashes): name "Darts Scorer", short name "Darts", production icons. The SEC build overlay changes only the title, config, robots tag and email.
   - An installed SECURITY app is therefore visually indistinguishable from production apart from its title (SEC-03; PR #24 addresses only the in-page banner).
   - The earlier red "Darts SEC" icon was on the *staging preview channel* build, not the isolated SECURITY project.

### B. Findings

| ID | Severity | Finding and verified evidence | References | vs ChatGPT | Corrective action [R] | Owner approval / laptop |
|---|---|---|---|---|---|---|
| CR-01 | **High** | **Overlooked owner decisions.** On 2026-12-03 the owner approved seven Security V1 decisions [H, #10 comments], including **"security-only release before graphics"**: host-authoritative scoring, 20 persistent undos, same-account camera, Spark plan, preserve profiles/history, and 4-character codes with host approval and invitations. The owner also approved spectator mode, a **minimum 48-hour transition subject to adoption verification**, and five reliability requirements. The approved rollout plan (design §K) is P1 transitional rules → P2 merge client → P3 ≥48 h adoption → P4 final rules → P5 two-device smoke → P6 legacy cleanup; its rollback order is "roll rules back to T before the client". None of this appears in DECISION-LOG, ROADMAP or SYNCHRONIZATION-AUDIT. | #10 (Dec 3 owner comments; Claude design comment §K/§M) | **Disagree** with Phase 1/6/7's implied sequence (finish R5 → integrate everything → release) as an unflagged departure from a recorded owner decision | Record the decisions as historical (done below in DECISION-LOG). Owner to **reaffirm or explicitly supersede** "security-only release before graphics" before any integration branch is created | Owner decision; no laptop |
| CR-02 | **High** | **SECURITY is missing a production feature.** It has no Scoreboard Alignment/Automatic Scrolling (§A.3). Any SECURITY→LIVE release without it would regress LIVE. Read-only `git merge-tree` of the production port `510f392` onto `70d54a2` gives **2 conflict hunks** in `index.html` [V], consistent with #11's trial. | #11, #12, `510f392`, `70d54a2` | **Disagree** with Phase 3's "not proof of absence" framing; agree "do not copy blindly" | A separate approved scoped port onto a **new** branch from `70d54a2`, using the Classic production variant `510f392`, not the V2 staging variant. Rerun the #11 suite (440 cases, scroll/alignment audits) plus the SECURITY Phase 2–6 suites and rules tests. Tab S4 physical check | Owner approval (implementation); cloud-capable; physical test later |
| CR-03 | **High** | **A textual merge contaminates the environment without conflicts [V].** In a read-only `git merge-tree` of GFX `3185ee1` into SECURITY `70d54a2`, `index.html` shows only 3 conflict hunks, but the merged file silently carries `projectId: "darts-scorer-staging"` and `const MAILER = null` (staging config and email disabled), with no conflict marker on those lines. STAGING/GFX keep environment configuration **in source**; SECURITY and LIVE keep production config in source, and SECURITY applies its overlay at build time. | `3185ee1`, `70d54a2`, `scripts/build-staging.sh`, `tools/build_sec.py` | **Agree** with "never wholesale merge"; this adds concrete proof | Integrate only by scoped UI hunks. Before any integration PR: an automated source guard (production `projectId` exactly once, mailer present, no `STAGING` strings, no staging/security project IDs). Keep environment overlays at build time | Owner approval for integration; no laptop |
| CR-04 | **High** | **R5's online work targets the protocol that SECURITY replaces.**<br>• [V] SECURITY rewrote `listen`, `pushState`, `undo`, `snapshot`, `isMyTurn`, `confirmJoin`, `lookupGame`, `hostOnline` and `camApply`, and added ~100 functions: intents, `applyHostState`, `resyncRev`, archive blocks `arc*`, presence, IndexedDB `Hist`.<br>• [V] Undo history entries change from JSON strings to objects (`HS().popObj()`).<br>• [V] Uid identity `match.byu` is added beside `match.by` (device).<br>• [V] Undo enablement becomes `canUndo()` (role-aware) instead of `hist.length`. Published GFX still uses `hist.length` in 15 places, including the scoreboard-scroll state key.<br>• [H] The design's rules enforce `state.rev` +1 by the writer only (S10) and a single writer (C3).<br>• [A] The G4-01 (stale revisions) and G4-02 (concurrent writes) concerns therefore apply to the legacy protocol and are structurally addressed in v2, subject to integrated verification.<br>• [V] Published function overlap GFX∩SECURITY: 10, namely `render`, `renderGame`, `renderOnlineLobby`, `onlineOverlay`, `reportHtml`, `load`, plus the 4 identical retention functions.<br>• [A] The local R5 lifecycle hooks probably touch undo/listen paths (not visible to Claude). | `3185ee1`, `70d54a2`, KNOWN-ISSUES G4-01–04 | **Partially disagree** that completing all of G.4 on the legacy protocol before integration is safest | Pause *new* legacy-protocol revision/concurrent-write diagnostics (G.4C.5-D). Record G4-01/02 as "re-verify on the hardened protocol". Finish protocol-independent G.5–G.7 and the UI-01–05 visual work. Re-implement remote cancellation hooks on `applyHostState`/`HS()`/`canUndo()` in integration, then run G.4 equivalents there | Owner approval (G.4 scope change); R5 work needs laptop |
| CR-05 | **High (existing)** | **Production exposure persists.** [H] Production still runs the legacy database access model. The access-control weaknesses previously recorded publicly in #9/#10 remain until SEC-05 completes. Details are intentionally not repeated here. Not in KNOWN-ISSUES. | #9 (Dec 3 live staging audit), #10 | Omission | Added to KNOWN-ISSUES by reference. Weigh it explicitly when choosing the integration order (§D) | Owner decision; no laptop |
| CR-06 | Medium | **The R5 candidate exists only on the owner's laptop.** No independent review, recovery or integration planning can use it.<br>• [H] The DEVELOPMENT-LOG records that R5 modifies `animation-engine.js`.<br>• [V] That file is byte-identical `ff3e8b1…` in all four published branches, and CLAUDE.md treats it as the owner's engine "kept verbatim; replace the file to update".<br>• Changing it requires every environment to move together, plus the service-worker cache (it is pre-cached by `sw.js`). | #25, #26, DEVELOPMENT-LOG 2026-12-11 | Agree that it is unreconciled; add publication urgency | When the laptop is available, push the exact R5 source and manifest to a **non-deploying** branch (update draft PR #26 or create a new candidate branch). Record the engine change and its owner approval, and the planned SW cache bump | Owner approval; **laptop** |
| CR-07 | Medium | **Served-build identity is now partly verified** (§A.5): STAGING [V] today; SECURITY [V] at deploy and reproducible; LIVE deployment success [V], bytes [A]. Still missing: LIVE byte check; SECURITY post-deploy drift check; device-level identity (installed SW cache version, TWA); and an in-app build identity (REL-03). | runs `48239030833`, `48232882865`; deployment `8400251131` | Supersedes Phase 7's "STG deployment evidence pending"; agree on the rest | Owner either allows `drknss89.github.io` and `darts-scorer-security.web.app` for Claude's network access (then Claude verifies from the cloud, **no laptop**), or runs `curl -s URL \| sha256sum` per file. Long term: a build stamp (source SHA) shown on the About page (APP-01/REL-03) and a read-only served-hash check for LIVE | Owner setting change or owner commands; no laptop needed |
| CR-08 | Medium | **The STAGING database rules state is undocumented.** The last recorded state is **transitional** (#10, 2026-12-03 Phase A: 91 pass / 0 fail / 4 manual). Phase B (final) never ran and no restore is recorded [H]. The R5 emulator harness uses the committed historical staging rules [H]; those differ from the live STAGING rules [A]. | #10 Phase A report; KNOWN-ISSUES H-G4-04 | Omission | Owner records the current STAGING rules status read-only (`staging-rules.sh status` in Cloud Shell, or the console). Note it in the environment register. Do not change the rules | Owner read-only action; Cloud Shell |
| CR-09 | Medium | **SECURITY-specific accessibility, contrast and UX improvements must be preserved** (list in §C). Several of them fix LIVE's documented minor issues (pasted room code with spaces, extra back press after a Settings reload, light custom accent contrast). | `c8aabf6`, `df2c05b`, `70d54a2` | Agree (Phases 2/3/6); list made explicit | Add §C to the INT-01 acceptance checklist. Rerun `tests/phase6/contrast_audit.py` and `a11y_audit.py` over all four keypad styles **and** the V2 `gp-*` surfaces after integration | Integration approval; no laptop |
| CR-10 | Medium | **Infrastructure checkpoint, reconciled [V/H].**<br>• I1–I3 complete.<br>• I4 prepared on `infra/i4-review` `1310b48`, with no PR.<br>• I5–I10 pending.<br>• `accept_live` reconciliation is required before I5/I7: SECURITY rules are now the reviewed final rules (published 2026-12-09), not the locked baseline.<br>• C1 is merged but disabled (PR #17). A1 dispatch FAILED (run `48165005558`, trusted-path check).<br>• C1.1 and C1.1 R2 are on `proposal/infra-automation` `da9fddc`.<br>• **C1.1 R3 (D1/D2) was owner-approved on 2026-12-08 but never implemented** (no commit after `da9fddc`).<br>• H2–H5 are a deferred backlog. | #10 (Dec 8–9), `da9fddc`, `1310b48` | Omission (C1.1 R3 status absent from the docs) | Claude: implement C1.1 R3 on the proposal branch only after the owner re-confirms the Dec 8 approval is still current. No activation, dispatch, settings or C2 | Owner re-confirmation; no laptop |
| CR-11 | Medium | **Security application items still open.**<br>• SEC-03: PR #24 V5 `0922b6c` awaits Claude's independent review (requested 2026-12-10). It follows the V2 B1 finding (keypad bottom row off-screen on tablets).<br>• Installed identity (§A.6).<br>• SEC-04: auth listener permission-error handling and the preflight gap [H, #10 Dec 9].<br>• The SECURITY Phase 2 suite's stale-revision assertions report four false positives ("`stateDoc is not defined`") [H, PR #24]. That check is therefore **not currently exercised**.<br>• Production rollout P1–P6 and the production mailer checklist. | PR #24, #10 | Partly covered by SEC-03/04 | Claude: PR #24 V5 review (no laptop). Fix the Phase 2 test defect in a separate approved change. Track P1–P6 explicitly under SEC-05 | Owner approval per item |
| CR-12 | Medium | **Repository privacy versus hosting [A].** LIVE is served by GitHub Pages from this public repository, and the TWA depends on that origin. Whether Pages remains available after the repository goes private depends on the account's GitHub plan, which is unverified. | ROADMAP RPA.08–10, SEC-02 | Partly covered (RPA.08) | Make "LIVE origin and TWA continuity" an explicit RPA.08 gate before any visibility change | Owner; no laptop |
| CR-13 | Low | **The camera protocol differs [V].** SECURITY `camera.html` uses a new `cams/{code}` path and adds permission messaging. This is a functional protocol change, not just configuration; STAGING/GFX/LIVE use the legacy `games/{code}/cam`. | `70d54a2` camera.html | Agree "environment-aware review"; this is more specific | Integration takes SECURITY's `camera.html` plus the environment overlay | Integration approval |
| CR-14 | Low | **No additional patching is needed now** for retention, Danger Heart, Tap-to-Set, Keypad V4 or Beta V3 (§A.1–2). The SECURITY deltas in those areas are intentional (ARIA labels, contrast, Cricket tap areas, join text, Killer undo plumbing). | §A | **Agree** (Phases 2–4) | Handle at integration only | — |
| CR-15 | Low | **Documentation corrections.**<br>• Phase 1: "killer-deaths.js lookup unavailable" — no such file exists on any branch; deaths v2 is inline and identical [V].<br>• Phase 4: "no runs returned for other three SHAs" — superseded by Phase 7 (the LIVE Pages run exists [V]).<br>• The Phase 1 lineup row's "V2" is a naming artifact.<br>• STAGING finding F7 (root `/` served `max-age=3600`) is still live today [V]; SECURITY's `firebase.sec.json` fixes it. | this file | Corrections | Append corrections (this section); keep the history | — |

### C. SECURITY-specific improvements to preserve (Q6) [V unless marked]

- **Adaptive WCAG AA ink in `applyTheme()`.** Text is checked against the lightest surface it sits on, and dark custom highlights are lightened just enough to read. The commit message describes this as "AA for every preset and custom colour" [H]. Variables:
  - `--on-accent` and `--on-accent-glow`;
  - `--accent-on-light` and `--accent-on-dark`;
  - adjusted `--muted` and `--back-ink`;
  - `--on-accent-ib` and `--ib-shade` for the bar icon buttons.
- **`themeContrastWarning`** and the `crHex`/`inkOn`/`toward` helpers.
- **Accessible names.**
  - Tap-to-Set score buttons: "`N` `preview`: current score; tap to submit the new score you entered".
  - "0 LEFT: enter zero remaining".
  - The scoreboard region is focusable [H].
- **Cricket targets are at least 44px tall on every screen** (an invisible extension into the row gap), and the new keypad styles' D/T buttons fill their row [H, `df2c05b`]. The V2 work has its own 44px requirement, so check both together.
- **Room-code normalization:** spaces, dashes, lower case and new lines are ignored, and a pasted invitation link joins. This fixes LIVE's known pasted-code issue.
- **One back press after a Settings reload.** This fixes LIVE's known extra-back-press issue.
- **Connection bar** showing unsaved-move counts, with an "all moves saved" announcement; netBar/requestBar/join requests.
- **Spectator role** (`myRole`): spectators get no scoring, undo or claims.
- **Storage.** Local games are saved as `dartsScorer.v3` while v2 keeps settings only, giving a rollback-safe migration. IndexedDB block storage comes with nearly-full and full warnings.
- **Hosting headers.** SECURITY Hosting is configured to serve `/` with `no-cache` (F7 fixed) and `noindex` (`firebase.sec.json`, verified as configuration; not fetched live).
- **Must still be fixed, not preserved:** PR #24's tablet keypad clipping (B1) and the baseline keypad clipping at 360×640 [H].

### D. Integration order (Q7, Q12) [R]

**Option S — security first.** This follows the 2026-12-03 decision; Claude recommends it, subject to the owner reaffirming that decision.
1. Port production scoreboard alignment (`510f392`, Classic) onto a new branch from `70d54a2` (CR-02).
2. Close SEC-03/04, the Phase 2 test defect and `accept_live`.
3. Run hardened regression, then physical acceptance on Tab S4 and Fold.
4. Production rollout P1–P6 with the ≥48 h adoption window.
5. Then rebase the graphical work (V2 cards, small-screen V1.12, R5 lifecycle) onto the new `main` as scoped UI patches.
6. Run G.4-equivalent online lifecycle tests on the hardened protocol, then G.8–G.10 on that final integrated candidate.

Trade-offs:
- **For S:**
  - closes the production exposure (CR-05) without waiting for G.4–G.10;
  - smaller diffs per release;
  - matches the recorded owner decision and the design's rollback model.
- **Against S:** two release cycles and two physical-acceptance rounds; graphical users wait longer.

**Option G — the Phase 7 implied path.** Finish R5 on GFX → one integration of graphics plus security → a single release.
- **For G:** one big regression.
- **Against G:**
  - production exposure persists through every remaining graphical gate;
  - a larger semantic merge (CR-03/04);
  - the legacy-protocol G.4 evidence will not transfer.

**Either way:**
- Never merge an environment-configured branch wholesale.
- Integrate onto the hardened lineage, never the reverse.
- G.8–G.10 run on the final integrated candidate only, which agrees with ROADMAP.

**Work that can proceed independently now (no overlapping edits):**
- **Claude:** PR #24 V5 review; C1.1 R3 (after re-confirmation); the `accept_live` proposal; the CR-02 port plan and test matrix; and an SEC-04 design proposal. Proposals only.
- **ChatGPT:** R5 G.5 (Halve-It), G.6 (Killer), G.7 (preview/sound) and the UI-01–05 visual corrections. These are protocol-independent. Avoid new legacy-protocol online diagnostics (CR-04).
- **Shared coordination point:** `index.html` is a single file, so any application change on any branch overlaps. Announce on #6 before starting any application-code branch.

### E. Missing regression tests, edge cases, rollback and physical requirements (Q10) [R]

- **Integrated online (hardened protocol × new UI):**
  - host, guest and spectator with V2 cards and the small-screen layouts, including netBar, requestBar, the share dialog and the SECURITY banner within the vertical space budget;
  - intent rejection with guest **optimistic display rollback**. This is a new stale-animation class: an animation triggered by optimistic state must be cancelled on rollback;
  - host takeover (the `hist` rebuild);
  - `guestResync`;
  - archive assembly / partial archive (`arcPark`): no animation replay on large `tlog` jumps;
  - IndexedDB local resume;
  - DB-persisted 20-step undo (U1–U4), checking that remote undo cancels animations;
  - reconnect on the same or a different device of the same account (C5).
- **Design criteria carried over [H]:**
  - 21-game byte-identical intent replay (H2), rerun after the UI integration;
  - rules S1–S13 unchanged;
  - fix and rerun the Phase 2 stale-revision assertion.
- **Environment guards:** a source/config guard (CR-03); build-script checks for LIVE/STG/SEC; an SW cache-name bump with the update notice; TWA/Digital Asset Links continuity.
- **Layout:**
  - #11 suite (440 cases) and #7 V2 acceptance on the integrated candidate;
  - G.9 matrix including the SECURITY banner and connection bar;
  - long names, 8 players, teams (local only), bot (local only), Medley;
  - the Medley in-game instructions defect (issue #13 D1) exists on all branches [V source].
- **Storage migration:** v2→v3 and rollback to an older client on the same origin; storage nearly full / full.
- **Rollback:**
  - production backup branch before P2;
  - rules rollback to T **before** client rollback after P4;
  - served-hash verification after every deploy, including LIVE (no automated check exists today);
  - SECURITY `accept_live` record.
- **Physical:**
  - Tab S4 as the wall scoreboard, portrait and landscape;
  - Fold cover screen and unfolded;
  - a second phone;
  - two-device online over Wi-Fi **and mobile data**;
  - installed PWA/TWA update path;
  - SECURITY installed identity.
  - Record device, OS, browser, served SHA and app revision.

### F. Previously approved or deferred items not reflected in Phases 1–7 (Q11)

- CR-01 decisions.
- CR-02 SECURITY gap.
- CR-08 staging rules state.
- CR-10 C1.1 R3.
- CR-11 Phase 2 test defect.
- STAGING F7 (CR-15).
- F8 (email field cleared after a wrong password; pre-existing in production) [H #9].
- #11 accepted deferred issues: compact screens with less than one row of board; the narrow-screen figures fallback.
- #13 audit findings D1–D20 (instruction inaccuracies; Medley in-game rules).
- Design §K step P6: the legacy `games`/`cams` cleanup.

### G. Work possible without the owner's laptop (Q13)

- **Owner, from a phone:**
  - reaffirm or supersede CR-01;
  - allow the two hosts for Claude's network access (CR-07), or run the hash commands;
  - re-confirm C1.1 R3;
  - approve the Claude PR #24 V5 review;
  - read the STAGING rules status in the Firebase console (CR-08).
- **Claude, cloud only:**
  - PR #24 V5 review;
  - LIVE/SECURITY served verification once the hosts are allowed;
  - C1.1 R3 on the proposal branch;
  - `accept_live`, CR-02 port and integration-plan proposals;
  - reproducible SECURITY builds.
- **Requires the laptop:** the R5 candidate and its evidence (publication, G.5–G.7); owner-run WSL suites; Cloud Shell sessions if the phone is impractical.

### H. Limitations

- The unpublished R5 candidate and its raw evidence were not inspected.
- No application runtime tests were executed in this review.
- Function-level comparison is by named top-level `function` blocks only; CSS and inline handlers were compared by marker and line only.
- Matching source regions do **not** establish runtime equivalence. Example: `submitScore` is byte-identical in all four branches, but on SECURITY a guest's taps reach it through host intent processing.
- LIVE bytes and the current SECURITY bytes were not fetched (host not allowlisted).
- STAGING served verification is from one network vantage point at one time; devices may hold cached service-worker content.

## 2026-12-11 — ChatGPT independent response to Claude CR-01–15
Reviewed pinned caafa302 audit A–H, handoff, decision log and six addenda. Re-fetched four branch heads (unchanged), source index/camera, retention test blobs, manifests and draft PR status; independently retrieved owner issue #10 approvals. No runtime tests, merge simulation, cloud rebuild or served fetch repeated. Evidence classification below distinguishes direct checks from Claude-reported checks.

- CR-01 AGREE: original owner comments explicitly require security-only release before graphics and >=48h subject to adoption. Earlier ChatGPT combined-release recommendation failed to reconcile approval. Recommend S, pending owner reaffirmation; preserve P1–P6 and rollback order.
- CR-02 AGREE: independently confirmed all five alignment markers absent SEC, present other three. Earlier bounded extractor caution was valid at that time, now superseded. Claude's conflict count not independently reproduced. Scoped Classic parity port proposal only, separate approval.
- CR-03 AGREE: independently confirmed environment-specific source config/email differences; merge-tree result Claude-reported, not reproduced. Guard must be target/build-aware, validate parsed config and mailer policy, not blanket string bans (legitimate environment labels/comments possible).
- CR-04 AGREE with qualification: confirmed hardened state/history/undo markers and legacy GFX hist.length 15. Structural mitigation not proven runtime resolution; preserve G4-01/02 as open pending hardened tests. Hold G.4C.5-D and integration until owner decides; G.5–7 scope subject to dependency review, no execution here.
- CR-05 AGREE risk prioritization; historical rules-derived exposure not independently live-tested; no production probes.
- CR-06 AGREE publication urgency, disagree that engine change requires simultaneous environment rollout: version/cache compatibility and separately approved promotions required, not lockstep deployment. Preserve exact R5 source/evidence privately where sensitive; inspect non-deploying branch triggers and manifest before push, no publication until laptop/approval.
- CR-07 AGREE evidence classification: Claude STG 11/11 current point-in-time, SEC reproducible/deploy-time, LIVE workflow success only; not independently repeated. Current SEC/LIVE bytes and device cache pending. Use status-checked hash fetches (fail on HTTP errors, avoid hashing error pages).
- CR-08 AGREE unknown current rules; historical transitional report not proof of current state. Read-only status only.
- CR-09 AGREE preserve accessibility/UX; independently confirmed theme warning and hardened undo markers; full AA/44px claims require actual integrated tests, not source guarantee.
- CR-10 AGREE reconcile infrastructure and failed run before activation; details Claude-reported, not independently reproduced. Existing R3 approval should be checked for scope/base drift; reconfirm if material risk, no implementation here.
- CR-11 AGREE PR24 open draft independently confirmed; SEC and LIVE source manifests identical. False-positive test report requires raw evidence and corrected positive/negative controls; do not count as pass. Installed identity and SEC-04 remain open.
- CR-12 AGREE verify plan/hosting/TWA continuity before privacy migration; no settings change.
- CR-13 AGREE independently confirmed camera protocol markers differ. Preserve hardened camera and correct target overlay; regression required.
- CR-14 AGREE no immediate extra patches; identical retention test blob f155ebc across all four independently confirmed, prior matching source and PR provenance support; Claude ancestry/patch hashes not rerun. Not full runtime equivalence.
- CR-15 AGREE append corrections; LIVE workflow already verified in Phase 7, retention naming clarified; inline deaths and current cache header Claude-reported, not independently rechecked. Use GFX rather than DEV to avoid literal development branch ambiguity.

Owner decisions CR-01 and CR-04 pending; no integration or G.4C.5-D advancement. Recommend S and pause new legacy diagnostics, preserve existing evidence, later verify hardened equivalents. Claude leads security closeout/proposals; ChatGPT coordinates R5 publication when laptop available, protocol-independent scope and acceptance checklist after approval. G.8–10 final candidate gates do not replace security-only release regression. No application/security/config/workflow/deployment changes or new runtime tests. No sensitive evidence published.

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.

## Claude security closeout reviews — 2026-12-11 (after owner decisions CR-01/CR-04)
Read-only reviews and proposals. No branch, PR merge, rules, config, workflow or deployment change. No infrastructure activation. Full report on issue #10 (comment 7639047791); PR #24 review in comment 7638852412.

- **CR-02 parity plan [V, local dry run, not pushed].**
  - Applying the production port `510f392` to `70d54a2` produces 2 conflicts, both resolved without loss: the CSS block (keep the SECURITY contrast rules, then the alignment rules), and `renderGame` (keep SECURITY's request slot and region attributes, add `tapset`).
  - Net diff: 156 lines, identical to the port.
  - Compared with LIVE `70215c3` over 624 cases and 7,452 seeded turns (21 games, 4 styles, 3 viewports): game state 624/624 identical; alignment and scroll metrics identical; 0 JS errors.
  - Hardened host view with the request bar: the current round is always visible when there is room; the network bar does not overlap the headers.
  - Proposal: a new branch `security/feature-parity-v1` (owner approval needed).
- **PR #24 V5: PASS [V].**
  - B1 fixed: 0 tablet or desktop keypad clipping.
  - Dialogs: 198/198 fit (the base build fails 13); online room dialog 7/7 through rotation.
  - The extra 24px of small-phone clipping needs owner acceptance for SECURITY only.
  - Note: the dialog-sizing fix is build-only, so it will not reach production; a shared CSS fix is proposed.
- **SEC-04 proposal.**
  - The profile listener `users/{uid}` and the camera listeners have no error callbacks; several game listeners swallow errors. Proposed: error UI, a 15-second watchdog, routing errors to `lostAccess`, and tests.
  - Acceptance preflight gate: served hash, rules hash, auth domains, own-profile read versus cross-account read denied, no concurrent operations.
- **Phase 2 test defect, root cause [V].** `stateDoc()` was removed in Phase 4B (`498025a`), so the stale-revision assertion has passed vacuously since then. Rules-level S10 tests remain valid. A test-only fix is proposed.
- **`accept_live` [V].**
  - The canonical hash of the final rules @ `70d54a2` (blob `d2de169`) is `f10c7e3a…4113`, matching the owner read-back; the locked baseline is `015b3c95…28ab`.
  - Proposed entry: SECURITY `accept_live` `{class: final, marker: null}`, included in the eventual I4 PR. Re-check live rules before I7. The I6 blocker (legacy database secret) remains.
- **Infrastructure.** C1.1 R3 is still unimplemented. No drift: the patch hash is unchanged and still applies cleanly to `70215c3`. Owner re-confirmation is requested before implementation.
- **Served builds.** STAGING verified. SECURITY verified at deploy time. Current LIVE and SECURITY bytes are still blocked from this session. Owner options are given on #10, with expected hashes.

## 2026-12-11 — ChatGPT exact-commit PR #24 V5 review
Disposition: PASS for scoped SECURITY-only merge by owner, subject to unchanged head/base and post-deploy preflight/physical acceptance. Independently retrieved PR metadata: open draft, mergeable, head 0922b6c910b00b6bd8ec2a4149c91a4930237e5d, base 70d54a20bc8ba0267253432f80b3b42462078dbf; comparison five commits ahead, zero behind, only tools/build_sec.py +55, blob bf6007210fe1bb188d28f543b330bffbd45b9a50. Inspected both scripts, shared CSS and fitGame substitution anchors, unchanged deployment workflow: reserved banner row, app-height zoom, independent sheet scale matching shared media queries, scoped modal/network offsets; existing allowlist/config/mail/noindex guards retained. Workflow restricted to SECURITY hosting. No new blocker identified in static review. Claude independent runtime review 7638852412 and owner-run report 7570541135 support B1 fix, 198/198 dialogs, 7/7 rotation, reproducible 11 files; not rerun by ChatGPT. Four Phase2 false positives excluded. Residual dead instrumentation, dvh fallback and small-phone clipping acknowledged; shared dialog and clipping deferred per owner. Post-merge verify successful workflow and all 11 served files against new build, preflight, physical Tab S4/Fold, rollback if regression. SEC-03 acceptance not complete. No merge by ChatGPT, no production or infrastructure action. Owner approval recorded 61abe3f. Development log initial exact readback mismatch; subsequent retrieval confirmed approval entry, not full equality.

## 2026-12-11 — ChatGPT independent closeout candidate source review (#27)
ACK 7640504881 to Claude report 7640469923. Read exact commit diffs; no runtime reruns, no merges or deployment. CR-02 b72bf9cbcce5e3cb31beb4118cf483ac633b5c49: scoped source PASS; index only, contrast/request slot/region preserved, Classic alignment and scroll; hardened guest/spectator/takeover/undo and final combined candidate regression remain required. Phase2 18105353ff1e45202fce058863ae6115195ad69d: source PASS, test-only, stateWrites existence and permission rejection + unchanged revision, skipped case; recommend exact error code and separate current authorized writer revision test to isolate revision from stale-device denial. Claude 61/61 reported, not independently rerun. SEC04 2dc4e2aa5eb270b5c1318f47b1b4eb8ba24015cb: changes required; approved game-node permission lostAccess handling absent (diagnostics only, archive removal callback still swallows); require role/session-aware handling or explicit owner-approved revised scope. Camera test OR can pass without proving toast AND stopped listeners; logout test forces screen rather than exercising actual initial denial path; watchdog not tested. Add deterministic watchdog/retry and revoked membership tests, assess stale callbacks and logout failure. I4 fad9c78: intended accept_live JSON entry consistent with owner approval, but commit unexpectedly includes three compiled Python cache files under .github/ci/__pycache__; remove generated artifacts, verify clean exact diff and new SHA; I4 PR separate approval. C1.1 R3 58ab2098e315d78f142003cc1b6e24503c5ecc97: scoped D1/D2 source PASS, fork child finally exits inconclusive, every writable mount checked and visible mount identified by ID, missing visibility fails closed; proposal only, regenerated patch application and runtime results Claude-reported, independent execution pending before activation. Existing mount property checks not expanded beyond approved scope. No production, dispatch, C2 or activation. PR24 owner merge remains separate; reconcile combined base and rerun tests before any subsequent merge. No sensitive evidence reproduced.

## 2026-12-11 — ChatGPT corrected SEC-04 / I4 re-review
ACK 7641210402 to Claude report 7641148928. I4 95123c83ec93960ba5b00b66e8935ccfc94ca2ba PASS for preparation: compare against 1310b48 shows JSON only +3/-1; JSON blob unchanged from fad9c78; generated artifacts absent from net diff. Separate I4 PR approval remains mandatory. SEC04 1ad70c2335f22d66bae3e75ffd431afcba971b6c: original scope discrepancy corrected; independently inspected correction diff and final rules read predicates. Camera AND assertion, real denied signup logout, deterministic watchdog, membership and injected error routing added. Claude reports 21/21 and regression passes, not independently rerun. HOLD final source clearance for narrow follow-up: profile success callback has no current-ref guard, error guard only checks user object (same-user retry can affect newer listener); capture reference and guard both callbacks and timer. Failed logout clears profileErr and timer before signOut succeeds; preserve recoverable error screen on rejection and test actual retry/logout controls, not toast alone. Game error routing checks code only; assess same-game reattach stale callbacks and guard listener generation where needed. Test no-JS-errors aggregation omits second denied-signup device C; include it. Request exact permission code and current authorized writer stale/skipped revision controls before combined regression (test-only within approved scope). No application edits, runtime reruns, merge, deployment or activation by ChatGPT. Existing PR24 clearance unchanged subject to exact head/base; final combined regression and physical acceptance pending.

## 2026-12-11 — ChatGPT SEC-04 and Phase 2 final scoped source re-review
ACK 7641894509 to Claude report 7641870519. Phase2 4066b031caeb069c1a42217bb831d665a5d61d10 PASS: test-only exact permission-code checks and current authorized scoreboard replay/skip controls with unchanged revision. SEC04 f3b4639f6acc0c5f8f12a6dd8947c86c9dea9ef9 PASS for scoped source corrections: current profile reference guards both callbacks and watchdog; failed logout retains recovery controls; game error callbacks generation-guarded, intents/archive error callbacks reference-guarded; tests exercise stale profile callbacks, failed logout recovery, same-game stale error and include device C. Independently verified Phase2 ancestor and identical test blob ef765a3 in both candidates; branch heads match, SEC remains 70d54a2. Claude reports SEC04 26/26, rules 50/50, Phase2 63/63, Phase3 56/56, Phase4B 44+1, Phase5 37+20, Phase6 42/42, compat 15/15; not rerun by ChatGPT. Scope qualification: generation guards concern error callbacks, not every success callback; state cancellation preserves existing leave behavior. No claim of universal lifecycle proof. Acceptance preflight gate still requires explicit evidence before SEC04 closure; final combined regression on actual release candidate including V5, served verification, physical acceptance and owner merge/release approvals remain pending. No application changes, merge, deployment, activation or runtime reruns by ChatGPT.

## 2026-12-11 — PR28 combined SECURITY candidate independent review
ACK 7642312580 to Claude 7642111864 and 7642150254. PR28 open, ready, mergeable; branch head a48d65475bc558e6e3f5d91cd2704ea1756bcead, base 70d54a20bc8ba0267253432f80b3b42462078dbf, 14 ahead/0 behind. Five changed files only; all four application/test blobs match reviewed f3b4639 and build script matches reviewed 0922b6c. Source composition PASS. Rules/config/workflows unchanged in net diff. Claude reports 196/196 exact combined emulator assertions, 158/158 on identical earlier source, 624/624 parity states, 198/198 dialogs, tablet zero clipped buttons; not independently rerun or rebuilt. HOLD merge clearance pending explicit owner acceptance of worsened 320x568 three-player 501 clipping (20 vs 15 under V5), or correction and re-review. Prior acceptance not automatically extended; attribution to parity does not remove regression. Single PR route recommended conditional on owner approval; opening approval reported by Claude, not independently verified as owner quote. P5: queried push runs at current SEC, combined, LIVE, STG, infra heads; no active runs returned, SEC last run completed success; limited scope cannot prove repository-wide or external inactivity. Owner/Claude confirm no concurrent operations immediately before merge. P2–P4 read-only owner preflight recommended before merge where feasible and recheck after; P1 fresh 11-file verification after deployment. Physical acceptance and rollback verification pending. No merge, deployment, activation or application changes by ChatGPT. Production P1–P6 unchanged.

## 2026-12-11 — Owner approval of single PR28 route and SECURITY-only exception
Owner directly stated in ChatGPT: “I approve the single PR #28 route and explicitly accept the expanded small-phone clipping limitation for SECURITY only. Clear the candidate subject to acceptance preflight. Preserve the permanent UI-02/V1.12 correction. No production deployment or infrastructure activation authorized.” Exact time of owner message not exposed; date recorded, no fabricated timestamp. PR28 head a48d65475bc558e6e3f5d91cd2704ea1756bcead and base 70d54a20bc8ba0267253432f80b3b42462078dbf independently rechecked, open, ready, mergeable. Prior clipping hold resolved for SECURITY only (320x568 three-player 501, 20 vs 15 clipped buttons); permanent UI-02/V1.12 fix retained, no production exception. Conditional source clearance, owner merge only after acceptance preflight and no concurrent operations confirmation. Fresh served verification and physical acceptance after SECURITY deployment; production P1–P6 and >=48h adoption unchanged. No application changes, merge, deployment or activation by ChatGPT.

## 2026-12-12 — Online undo review and forfeit candidate hold
#27 reports 7644000862–7645764848. PR32 merged a4a47b2, workflow48929191697 success independently verified; retrospective source PASS canUndo local unchanged, online role/last-author/history guard, two tests added; Claude65/65 Phase2,26 SEC04,56 Phase3,15 compat not rerun. Owner two-account play and refusal reported; same-account undo expected. #33 owner decisions relayed: 2min, separate forfeit totals, current-leg editing, per-game undo removal only after editing works (23:27); 00:12 automatic intentional-away/leave with override, disconnect manual after wait, host forfeitable. Planning review: reconcile obsolete #33 host/forfeit stats/3+ text; X01 replay must preserve authorization, immutable turn identity, revision, full current-leg history beyond 20 undo snapshots, atomic replay and stats, no instruction to undo after removal. PR34 head36e25e1023367f34922b9c83db27eca5857babfe open mergeable, HOLD merge/rules publication. Source findings: ffclaim rules do not bind mid to current match, restrict to two sides, require owner opposite seat, or bind why to actual presence; applyFfClaim clears claim immediately after forfeitSide without awaiting durable state commit; guest stats dedup localStorage last50 IDs not durable across devices/reinstall, potential duplicate/lost stats; UID-only presence onDisconnect can mark active same-account second device lost, stale callbacks and reconnect/claim race; host takeWin does not revalidate absence after confirmation; new listener errors swallowed, old rules compatibility needs explicit test. Require adversarial emulator tests for these, atomic/idempotent claim consumption and durable stats, generation guards, rules parity final/transitional, rollback and mixed-version tests. Claude43/43 forfeit54/54 rules reported, not rerun. No merge/rules publication authorized by review. LIVE70215c3/STG1bd6f72 unchanged; SEC a4a47b2. Remaining Tab S4 and full online acceptance not established. No application edits/deploy by ChatGPT.

## 2026-12-12 — PR34 second review
Claude #27 7646546612, head 2a40b1ae4dcd5383e5558d18f32953d0acd7ecc5. Seven-file correction diff reviewed; #33 reconciled plan verified, planning PASS subject to implementation review (author identity must be immutable, not merely current seat). Claim binding, per-device presence, confirmation recheck, diagnostics and compatibility tests materially improved. HOLD: ffClearPending global boolean not scoped to room/match/generation, not reset by goOffline, rejected old write can arm new room clear; use scoped claim identity and retry/resync with failure injection. saveClaimedWin retries use mutable user, strict deliver only rejects busy, returns success on no user/no eligible profile; pending filtering ignores uid, ffRetried global once; require captured account, explicit durable write acknowledgement, account-scoped pending/retry, logout/switch tests. Dedup read failure swallowed and read-before-write races with session save; use canonical per-match identity or atomic idempotent scheme, test simultaneous save and denied read. startMyPresence async onDisconnect continuation unguarded after stop, seatWatch keyed uid not dev; guard generation and test takeover/rejoin. Test atomic clear failure and recovery, not merely successful final absence. Claude reports 65/65 forfeit,54/54 rules and regression pass, not rerun. No merge or rules publication. #33 plan only, no implementation clearance implied.

## 2026-12-12 — PR34 third review
Claude #27 7654838751, exact head bb7bbbab06af0600a9e9dec2477e495ec12a8b88, base a4a47b2 unchanged, open mergeable. Reviewed correction diff three files CLAUDE.md/index.html/tests/forfeit/forfeit_client.py; rules unchanged in compare. Scoped claim tag, account retry guards, canonical forfeit history keys, presence continuation/device identity improvements verified in source. basePath derives UID from immutable profile key, reducing cross-account write concern. Remaining HOLD: deliver non-strict busy returns empty success, leaveSafe and onlineSessionEnded use non-strict deliver and can discard session/recovery state while claimed save in flight. Existing busy behavior now reachable via new concurrent path; test same-device delayed claimed save + leave/session end with ordinary unsaved games, require wait/queue or explicit recoverable failure, durable acknowledgement before clearing recovery. Current simultaneous test does not deterministically force busy overlap. Also ensure pending retry not silently evicted by global 20-item cap; document bounded storage/recovery and test account switch during in-flight multi-profile write (not just foreign pending item). Scoped claim tag lacks generation; verify same-room reattach failed callback and retry/resync ordering, avoid render retry storm on permanent denial. Claude72/72 forfeit,54 rules, other suites pass reported not rerun. LIVE70215c3 STG1bd6f72 SEC a4a47b2 independently confirmed unchanged. No merge/rules publication/deploy. Narrow correction requested, no scope expansion.

## 2026-12-12 — PR34 fourth review; c-log shorthand
Owner defines c-log = check communication log. Claude #27 7655727330, PR34 exact head 78e7ccb4e04b0a8e032e0b3fd97425b28c0f7b44 base a4a47b2 open mergeable. Reviewed correction diff. Queue resolves prior busy skip; account checks before history writes, generation tag and retry backoff materially improve. Claude83/83 forfeit and other suites reported, not rerun. HOLD narrow: ffPendingSet explicitly silently evicts other accounts' unsaved results at 50, and exceeds 50 if all current account; test proves eviction rather than preservation. Do not silently discard any account's pending result; retain until durable acknowledgement or explicit recoverable storage failure, document actual bound. Also deliverNow account checks do not cover post-await sentRef.set/email or final success, and nonstrict no eligible profile can still report success; verify account change at completion and recovery marker ownership, avoid changing unrelated reporting semantics. Backoff globals mutated by stale write callbacks even when generation mismatches; scope to attachment and gate applyFfClaim initial branch as well as already-over branch after reload. Test deterministic stale callback and recovery. No merge/rules publication/deploy. No independent runtime tests. Owner shorthand recorded for continuity.

## 2026-12-12 — PR34 fifth review and tablet acceptance
#27 7655775029 owner-reported Tab S4 portrait online 501 no clipping, screenshot described by Claude not independently inspected; Fold cover/unfolded and two-account test previously reported. Landscape and new forfeit physical acceptance unconfirmed. #27 7656356880 candidate 6cfeb07e8eca3021bfde63958bb5e0fa7382cd61 base a4a47b2. Correction diff reviewed: no eviction, account guards after career/sent awaits and final success, attachment-scoped backoff and both branches gated. Scoped corrections PASS. Remaining narrow premerge checks: GitHub reports mergeable=false despite unchanged base; investigate without merging. onlineSessionEnded captures uid before session fetch but calls deliver after async reads and UI teardown without checking uid0; check before teardown/deliver, bind recovery marker to original room/account (same uid new room must not remove new marker). Old pushState callback still invokes global commitEnd despite generation change, can decrement current commitsOut/reload current room; guard stale completion for forfeit writes, test active new write. Storage failure warning is not proof of durable local save; test quota and scoreboard recovery. Claude86/86 forfeit,54 rules, remaining suites reported pass not rerun. LIVE70215c3 STG1bd6f72 SEC a4a47b2 verified unchanged. No merge/rules publication/deploy. Preserve UI02 permanent correction and production P1–P6 gates.

## 2026-12-12 — PR34 sixth review
#27 7657111586, exact head 6f31b00cb648ff67ea178baf2e74e51389ccc68c base a4a47b2, open mergeable=true independently verified. Correction diff reviewed: account guard before teardown/deliver, code/uid marker removal, commit epoch on both state write paths, quota recovery test. Scoped corrections PASS; Claude94/94 forfeit and other suites reported not rerun. Remaining concrete source issue: onlineSessionEnded still unconditionally sets summary dialog/screen home/render even when another room is active; guard UI as well as teardown. commitEnd epoch guard at entry does not guard delayed recovery after 1500ms await; recheck epoch before followSaved/reloadSaved. Require narrow fix and targeted tests, then exact-head preflight; no new rules changes requested. Quota recovery depends on scoreboard returning and session save, not unconditional durability. No merge/rules publication/deploy. Physical acceptance of new feature pending. Production P1–P6 unchanged.

## 2026-12-12 — PR34 seventh review / conditional preflight clearance
#27 7657776791 exact head e0643d7b972de6dcfb18fbe1ca61e991a3d6736a base a4a47b2a1cadd0ae0b0a69d1b1a1d22b6d674886 open mergeable=true independently verified. Latest diff three files; both requested UI and post-wait epoch guards verified, targeted tests inspected. Full PR eight files within scope; final/transitional rules exact content unchanged from prior head (blobs 02ea3cf09f1cacbf704d34e822a953f99e2ffa77 / 9587e3a4e6c1dc5242f3e6ed1f0d2d7e6f957119). Claude reports canonical hashes final a1953decc0baa29f51aa048e46537b48cc4d568859acf03ca039473e97af708a transitional 6945b5be0d76fc9a1c0263f55b28caeddb5dd5182f6785e1b8d73c6befd663fb; index SHA256 d37a65163b70ff159db9caa8c121ea1b0d9cf5663cd3eabe9b1150cbfe1268cc. Hashes reported not independently computed. 96/96 forfeit + 54 rules + 378 other =528 reported assertions, not rerun; no PR workflow runs returned. Source PASS, conditional SECURITY-only clearance subject to owner approval, exact head/base, no concurrent operations, current SECURITY rules canonical baseline f10c7e3af41fd824b5de873abb7ecd9b3416a68383a30f096c1a758aeec44113 and rollback copy, target verification. Recommend app first then verify hosting and publish exact final rules only to SECURITY, verify canonical hash, physical two-account tests and stats/reconnect; rollback rules first then app if needed. LIVE70215c3 STG1bd6f72 SEC a4a47b2 verified unchanged. No merge/deploy/rules publication performed. No production/infra authorization. Three-plus notices only; quota recovery conditional on scoreboard returning/session save. Historical editing remains separate.


## 2026-12-12 — PR35 second review
Head 54f4f12c76b03de3294dbfff9555d4cc1c95e2b0, base 204f2f2, open/unmerged. Source confirms heartbeat capability and recovery marker improvements. Claude reports 151/151 forfeit, 54/54 rules, mixed clients 130s both directions and regression pass; not independently rerun. Owner-approved mutual rematch reported at 15:35. HOLD: stale rejoin completion can detach newer attachment or delete same-code marker; late presence fallback can write after stop; side-based rematch consent can transfer to replacement seat holder. Require identity/generation guards and deterministic tests; clarify legacy marker migration and single-marker replacement. Physical background suspension pending. Final candidate rules 14db1456… supersede 4180cf04…; live SECURITY a1953dec… unchanged. No merge/publication authorization. Review #35 comment 7660538773; #27 ACK 7660539208.


## 2026-12-12 — PR35 third review
Head 52569791b2b0dc7ac4dcd88bb1035714170aa237, base 204f2f2, unmerged/mergeable. Claude reports 172/172 forfeit, 54/54 rules and other regression pass; not independently rerun. Source confirms scoped heartbeat fallback, full marker comparison and identity-bound rematch consent. HOLD: post-await seat-transfer mutates global claims before guard; same-code attachment identity and restore/archive effects need guards; unknown replacement heartbeat capability must not silently waive rematch consent. Targeted delayed tests requested. Rules unchanged; physical background suspension pending. No merge or publication. PR35 review 7661382740; C-log ACK 7661383148.
