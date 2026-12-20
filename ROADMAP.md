# Project Roadmap

## Current reconciliation — 2026-12-17 (DOC-01)

Owner approved documentation-only publication (A&P). ChatGPT, 02 — Master Roadmap. Recovery baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. All 49 IDs and numbered ownership preserved. Latest verified source heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; APP-02 951e37a7b03403d58887bc6e6d93a54bbdab41ae; probe 8b752d224457eb69710197c48334963c16db062e. Source identity only, not current served verification.

- QA-01/REL-03 (09/08): PRs 36/40/41 merged; runner implementation is not qualification. Rev6e Claude-reported 121/121 offline; prior ChatGPT targeted 32/32 executions (one duplicate vector), not full suite. Earlier rev6c/6d unsupported execution claims excluded. See [review](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7758170218). Exact raw fingerprints, full-suite evidence and fresh exact-SHA owner authorization required before hosted diagnostic. Q5a FAIL 617/618; Q5b and PR35 HOLD. PR34 merged; PR35 unmerged at 80e2741fd6a4052146b7a704810d7a5ccbae1902.
- UI-01/02/04, UI-05/ANIM-01 (04/05/09): 3E.2A offline readiness withheld. Prior host regression 10/10, independently reviewed archive 37/37 entries, enumerated historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending. Claude review requested; no candidate execution. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Preserve local recovery evidence, G5-FB06/G5-LD05 deferred unresolved, legacy diagnostic hold and hardened G4-01/02 verification.
- APP-02 (03): 687 isolated checks recorded, not full gameplay acceptance; recovery c2e0fd7; all-game matrix, browser, persistence, statistics, multiplayer and Claude independent review pending. UI-03 dependency review only before isolated work.
- DOC-01.3 label creation complete per newer records (50 labels); classification DOC-01.4 separately controlled. Preserve SPECTATOR-DESIGN-SPECIFICATION.md (planning, SPEC-06 proposed) and STATISTICS-EVIDENCE-INVENTORY.md (55 proposed traceability requirements; STAT-01/REPORT-01 deferred, STAT-02 approved planning, FUT-03 proposed). No new feature approvals.
- Inventory at reconciliation: 70 branches returned, 10 open issues, five open PRs (#18/19/20/26/35). Preserve all; housekeeping proposals require approval. Issue27 migration notification 7795654030 latest returned at prior read; coordinate via 01 before overlapping work.

Option S, P1–P6, minimum 48h transition subject to adoption, rollback rules, reciprocal independent testing and G.1–G.10 remain mandatory. No new tests, application changes, merge, activation or deployment in this documentation task. Full historical conversation/PR/source reconciliation and served verification incomplete. Prior dated entries retained as history; this summary supersedes stale status statements only, not approvals. See ROADMAP.md, CURRENT-STATUS.md and assistant task registers for continuation.


Initial consolidated inventory, 2026-12-10.
Historical completion and deployment states require reconciliation.

## Active

- Small-screen gameplay V1.12.
- R5 animation lifecycle and visual corrections.
- Permanent development documentation.
- Security Hardening V1 (separate workstream).

## Next gameplay work

- Multiplayer Cricket compact layout.
- Center incomplete multiplayer scoreboard rows.
- Improve current-round and history visibility.
- Complete small-screen regression and physical-device testing.

## Approved or previously discussed backlog

- Standardized How to Play and game instruction library.
- Extended and simplified spectator views.
- Leg starter indication.
- Complete multiplayer finishing placements.
- Configurable handicap methods.
- Game reports redesign and statistics integrity audit.
- About, Support and Release Management.
- User-facing version history and release notices.
- Home screen and gameplay interface consistency.
- Additional professional animation improvements.

## Future exploration

- Autodarts integration.
- Online video and camera-only participation.
- Premium subscription options.
- Play Store publication readiness.

## Historical features requiring status reconciliation

- Player lineup retention.
- Tap-to-Set Score.
- Professional Gameplay Redesign V2.
- Keypad customization.
- Killer Danger Heart.
- Scoreboard alignment and automatic scrolling.
- Beta labels and settings polish.

Roadmap inclusion is not deployment authorization.

## Consolidated roadmap - 2026-12-10

See [FEATURE-REGISTER.md](FEATURE-REGISTER.md)
for the consolidated feature and defect register.

Priority groups:
- P0: Security and release safety.
- P1: Responsive gameplay and stability.
- P2: Gameplay and spectator features.
- P3: Reports, About and support.
- P4: Publication and future expansion.

Claude is temporarily unavailable until Friday.
Security reconciliation is deferred, not abandoned.
ChatGPT continues non-security development.

Next application task: V1.12 R5.

## Owner-approved R5.06 verification expansion — 2026-12-10

The extended verification plan now contains ten stages.

| Stage | Scope | Status |
|---|---|---|
| G.1 | Recovery and documentation | Complete |
| G.2 | Small-screen lifecycle verification | Complete |
| G.3 | Extended lifecycle and preference races | Finalizing |
| G.4 | Online multiplayer lifecycle | Pending |
| G.5 | Halve-It cancellation | Pending |
| G.6 | Killer compatibility | Pending |
| G.7 | Preview isolation and sound | Pending |
| G.8 | Full functional regression | Pending |
| G.9 | All-display compatibility | Approved, pending |
| G.10 | Physical-device acceptance | Approved, pending |

### G.9 — All-display compatibility

Required CSS viewport matrix:

| Display class | Viewport |
|---|---|
| Small phone portrait | 320x568 |
| Small phone landscape | 640x360 |
| Modern phone portrait | 390x844 |
| Modern phone landscape | 844x390 |
| Tablet portrait | 800x1280 |
| Tablet landscape | 1280x800 |
| Laptop | 1366x768 |
| Desktop | 1920x1080 |
| Large desktop / TV | 2560x1440 |

Include all four keypad styles, supported player counts
from one through eight, and all five text-size settings.

Potential full-factorial gameplay matrix:
9 viewports x 4 keypad styles x 8 player counts
x 5 text sizes = 1440 configurations.

Confirm supported combinations before execution.
Document any unsupported or inapplicable combinations.

Additional coverage:
- All supported game modes.
- Theme and custom-color compatibility.
- Spectator and extended spectator layouts.
- Scoreboard alignment and text readability.
- Keypad placement and touch-target sizing.
- History visibility and scrolling.
- Animation sizing, positioning and cleanup.
- Orientation changes and viewport resizing.
- Long player names and overflow handling.
- Dialogs, checkout prompts and match transitions.
- Normal scoring and undo behavior.

Use systematic layout coverage and risk-based functional
testing. Document exact coverage, exclusions and results.

The 1440 figure is a planning matrix, not an executed
test count or a promise that every game and theme uses
every possible combination.

### G.10 — Physical-device acceptance

Include available physical phones, Samsung Galaxy Tab S4,
laptop/desktop browsers and representative larger displays.

Verify:
- Portrait and landscape where supported.
- Touch interaction and keypad usability.
- Real-device scrolling and rendering.
- Animation performance and sound.
- Orientation changes.
- Online multiplayer and spectator behavior.
- Installed app/PWA behavior where applicable.
- Visual quality and user acceptance.

Record actual device, operating system, browser,
viewport, application revision and observed results.

Any unavailable device class must be explicitly recorded
and reviewed before release acceptance.

### Release gate

Complete G.8, G.9 and G.10 against the final candidate
after remaining corrections, not merely an earlier
passing revision.

Complete outstanding visual acceptance and document
any unresolved defects.

Do not promote the completed update to shared Staging
or Live until these requirements have been satisfied
and owner approval has been obtained.

Security acceptance remains independently required.

## R5.06-G.3 acceptance checkpoint

| Stage | Scope | Status |
|---|---|---|
| G.1 | Recovery and documentation | Complete |
| G.2 | Small-screen lifecycle | Complete |
| G.3 | Extended lifecycle and preference races | Complete |
| G.4 | Online multiplayer lifecycle | Next |
| G.5 | Halve-It cancellation | Pending |
| G.6 | Killer compatibility | Pending |
| G.7 | Preview isolation and sound | Pending |
| G.8 | Full functional regression | Pending |
| G.9 | All-display compatibility | Pending |
| G.10 | Physical-device acceptance | Pending |

Three of ten extended verification stages complete.

All previously approved release gates remain mandatory.

## Repository Privacy and Access Hardening

Priority: High
Owner approval: 2026-12-10
Status: Approved, implementation pending.

- RPA.01: Permanent audit documentation.
- RPA.02: Account credential and access review.
- RPA.03: Workflow dependency review.
- RPA.04: Workflow security improvements.
- RPA.05: Production verification requirements.
- RPA.06: Additional branch protections.
- RPA.07: Deployment authorization review.
- RPA.08: Private repository hosting assessment.
- RPA.09: Migration and rollback preparation.
- RPA.10: Owner-approved privacy migration.
- RPA.11: Application environment verification.
- RPA.12: Collaboration verification.
- RPA.13: Final acceptance and documentation.

Coordinate implementation with existing security work.
Preserve application availability and owner release authority.

## Owner-approved master roadmap baseline — 2026-12-10

Provisional planning baseline approved in project conversation. Independent review and outstanding evidence reconciliation remain required. This section supersedes older planning priorities, not historical evidence or release gates. IDs are stable planning identifiers; inclusion is not implementation or deployment authorization.

| ID | Workstream | Status |
|---|---|---|
| SEC-01 | Security hardening V1 | In development |
| SEC-02 | Repository privacy and access | Approved |
| SEC-03 | SECURITY banner and installed identity | Awaiting testing |
| SEC-04 | Authentication and preflight reliability | Under review |
| SEC-05 | Production security rollout | Blocked |
| DOC-01 | Permanent documentation | In development |
| INT-01 | Cross-branch integration and release reconciliation | Approved |
| UI-01 | Small-screen V1.12 | In development |
| UI-02 | Multiplayer 01 responsive layout | Awaiting testing |
| UI-03 | Multiplayer Cricket centering | Approved |
| UI-04 | Round visibility and scrolling | In development |
| UI-05 | Animation visual corrections | Approved |
| UI-06 | All-display compatibility | Approved |
| UI-07 | Physical-device acceptance | Approved |
| UI-08 | Professional Gameplay V2 integration | Awaiting testing |
| UI-09 | Home screen consistency | Approved |
| UI-10 | Game setup redesign | Approved planning |
| UI-11 | Settings organization | Approved planning |
| QA-01 | Historical regression and deployment reconciliation | Approved |
| APP-01 | About, support and release management | Approved |
| APP-02 | Game instructions library | Under review |
| GAME-01 | Universal checkout routes | Approved planning; implementation reconciliation pending |
| ANIM-01 | Professional celebrations | In development |
| STAT-01 | Statistics integrity audit | Deferred until security |
| STAT-02 | In-app statistics and history redesign | Approved planning |
| GAME-02 | Complete finishing placements | Approved concept |
| GAME-03 | Preserve universally closed Cricket targets | Approved concept |
| REPORT-01 | Game report redesign | Deferred until security |
| SPEC-01 | Simplified TV spectator | Approved concept |
| SPEC-02 | Extended spectator history | Approved concept |
| SPEC-03 | Circular broadcast layout | Approved concept |
| SPEC-04 | Leg starter indication | Approved concept |
| SPEC-05 | Multiplayer spectator integration | Approved concept |
| GAME-04 | Multiple handicap methods | Proposed |
| GAME-05 | Checkout Survival | Deferred |
| ONLINE-01 | Online beta graduation | Proposed |
| CAM-01 | Camera improvements | Proposed |
| REL-01 | Privacy, legal and account management | Approved planning |
| REL-02 | Full release regression | Proposed |
| REL-03 | Version and release infrastructure | Approved planning |
| REL-04 | Premium design | Proposed |
| REL-05 | Play Store preparation | Proposed |
| REL-06 | Publication | Proposed |
| FUT-01 | Autodarts | Proposed |
| FUT-02 | Online video and camera-only participation | Deferred |
| FUT-03 | Advanced spectator statistics | Proposed |
| FUT-04 | Premium implementation | Proposed |
| FUT-05 | Postrelease support and growth | Proposed |

Priority: security, privacy, documentation and responsive stability first; controlled integration and regression before release; then approved gameplay/support improvements, statistics and reports, spectator enhancements and publication readiness. Future features are not automatically first-release requirements.

### INT-01 acceptance gates

1. Branch inventory and divergence: completed for returned inventory.
2. Main application source comparison: partial.
3. Selected shared asset comparison: completed for six assets.
4. Local candidate and published source reconciliation: pending.
5. Feature compatibility matrix: partial, targeted source regions only.
6. Environment configuration and isolation review: pending.
7. Controlled integration branch preparation: requires separate implementation approval.
8. Security and gameplay integration regression: pending.
9. Independent assistant review: pending.
10. Isolated environment acceptance: pending.
11. Physical-device acceptance: pending.
12. Owner-approved release and rollback verification: pending.

Do not wholesale merge environment-configured branches. Preserve hardened behavior, production fixes and approved graphical functionality. No release gate is waived.

### Audit limitations

39 branches returned across pagination; eight open issues; 18 PRs returned, 12 verified merged, one closed unmerged and five open. Older superseded PRs remain open; closure is a recommendation only. Selected source comparisons are not semantic or runtime verification. Latest local R5 candidate and raw evidence remain independently unverified. Current served assets require verification. Security reconciliation and Claude review outstanding. No runtime tests executed during this audit.

### Premium proposal reference
REL-04 / FUT-04: [DartFusion subscription and ecosystem proposal](PREMIUM-PROPOSAL.md). Proposed only; owner authorized documentation, not pricing, paywalls or implementation.

APP-01 / REL-05 / REL-04 / FUT-04: [Owner-selected Fusion Energy and Championship Edition visual directions and organizer companion proposal](PREMIUM-PROPOSAL.md#2026-12-11--owner-selected-visual-direction-and-organizer-companion). Deferred; no change to existing workstream status or release gates.

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.

## 2026-12-12 — Online undo review and forfeit candidate hold
#27 reports 7644000862–7645764848. PR32 merged a4a47b2, workflow48929191697 success independently verified; retrospective source PASS canUndo local unchanged, online role/last-author/history guard, two tests added; Claude65/65 Phase2,26 SEC04,56 Phase3,15 compat not rerun. Owner two-account play and refusal reported; same-account undo expected. #33 owner decisions relayed: 2min, separate forfeit totals, current-leg editing, per-game undo removal only after editing works (23:27); 00:12 automatic intentional-away/leave with override, disconnect manual after wait, host forfeitable. Planning review: reconcile obsolete #33 host/forfeit stats/3+ text; X01 replay must preserve authorization, immutable turn identity, revision, full current-leg history beyond 20 undo snapshots, atomic replay and stats, no instruction to undo after removal. PR34 head36e25e1023367f34922b9c83db27eca5857babfe open mergeable, HOLD merge/rules publication. Source findings: ffclaim rules do not bind mid to current match, restrict to two sides, require owner opposite seat, or bind why to actual presence; applyFfClaim clears claim immediately after forfeitSide without awaiting durable state commit; guest stats dedup localStorage last50 IDs not durable across devices/reinstall, potential duplicate/lost stats; UID-only presence onDisconnect can mark active same-account second device lost, stale callbacks and reconnect/claim race; host takeWin does not revalidate absence after confirmation; new listener errors swallowed, old rules compatibility needs explicit test. Require adversarial emulator tests for these, atomic/idempotent claim consumption and durable stats, generation guards, rules parity final/transitional, rollback and mixed-version tests. Claude43/43 forfeit54/54 rules reported, not rerun. No merge/rules publication authorized by review. LIVE70215c3/STG1bd6f72 unchanged; SEC a4a47b2. Remaining Tab S4 and full online acceptance not established. No application edits/deploy by ChatGPT.

## 2026-12-12 — Owner authorization: PR #34 SECURITY only
Owner explicit chat approval: “A&P — Approve PR #34 at e0643d7 for SECURITY-only deployment, subject to the documented preflight, verification and rollback requirements. No production, staging or infrastructure activation authorized.” Exact head e0643d7b972de6dcfb18fbe1ca61e991a3d6736a and base a4a47b2a1cadd0ae0b0a69d1b1a1d22b6d674886 rechecked open mergeable=true. Claude authorized to execute documented preflight, merge, verify SECURITY hosting, publish reviewed final rules to SECURITY only and verify canonical hash, then owner physical acceptance. Confirm current rules baseline and rollback copy, no concurrent operations and target before changes; stop on mismatch. Rollback rules first then app if needed. Approval is not deployment evidence. Historical editing remains separate; production P1–P6 unchanged.


## 2026-12-12 — Option B independent QA runner
Owner approved proceeding with dedicated GitHub-hosted test-only runner design/preparation. Track under QA-01 / REL-03; proposal INDEPENDENT-QA-RUNNER-PROPOSAL.md. B1 partial, B2 draft, B3–B9 pending. Claude independent security review and owner exact-SHA activation approval required; no existing infrastructure activation or deployment authorized. Connector manual dispatch unavailable/unverified; owner manual trigger proposed. Full independent app testing remains blocked until runner qualification.


## Corrections — owner-requested additions

### SPEC-06 — Local Game Spectator Broadcasting (2026-12-16)
Status: Proposed; owner requested roadmap inclusion under Corrections. Primary ownership: Gameplay; supporting Graphics/UI, Security and Testing. Related: SPEC-01–05, ONLINE-01.

Local games remain local and scoring must not depend on internet access. Reuse the online match-code location for an opt-in broadcast indicator: red WiFi when inactive (no code), confirmation popup before starting, green spectator code only after successful publication. Recommended connecting/reconnecting state, copy/share code and stop broadcast controls. Synchronize current match and history for mid-match starts; preserve code across legs/sets and medleys where supported; spectators read-only, never scoring participants. Preserve local scoring during connection loss; resynchronize safely and close session on match completion. Review privacy/consent, minimal published data, code access, authenticated owner-only writes, environment isolation, cleanup/expiry, reconnect and undo consistency, and existing spectator compatibility before implementation. Verify all game types and supported layouts with offline/reconnect and adversarial permission tests. Feasibility is preliminary; existing spectator protocol and rules require source review. No implementation, security-rule change or deployment authorized by roadmap inclusion.


### G5-FB06 — Residual overlay on dual removal failure
Status: Deferred — unresolved corrective work; owner explicitly accepted deferral 2026-12-16, not closure. Evidence g5e6f5a5-KKeCsY, FB06: both native removal APIs injected to fail, one overlay with 37 children remains after recovery. Investigate bounded exact-node recovery, accumulation and resource impact; preserve unrelated DOM. Mandatory Claude independent review, resource QA and explicit disposition before public release/Play Store approval. Reopen sooner if observed naturally.

### G5-LD05 — Abort listener retention on removal failure
Status: Deferred — unresolved corrective work; owner explicitly accepted deferral 2026-12-16, not closure. Evidence g5e6f5a6-PoEDkA, LD05: pre-native removal exception leaves callback responsive once; synthetic probe consumes it. Investigate signal ownership, disposal and long-term heap retention; no permanent leak established. Mandatory Claude independent review, resource QA and explicit disposition before public release/Play Store approval. Reopen sooner if observed naturally.


## 2026-12-16 — Reconciled assistant queues (owner-approved documentation publication)

This dated planning overlay supersedes stale next-task and Claude availability statements, not historical evidence or release gates. Existing 48 primary IDs and SPEC-06 correction retained. Sources: CURRENT-STATUS.md, HANDOFF.md, PROJECT-CONTROL-CENTER.md, FEATURE-REGISTER.md, issue #27 latest returned review 7758170218, open PR #35, and owner project decisions. Status is evidence-qualified, not release clearance.

### ChatGPT independent development queue (priority order)

| Order | ID | Task | Status / boundary |
|---|---|---|---|
| 1 | APP-02 | Game Instructions Library | Under review; next independent task: inventory existing instructions and game rules, reconcile gaps, prepare consistent home and gameplay access design and test plan. No shared source edits before dependency check. |
| 2 | UI-03 / UI-04 | Cricket centering and current/next target visibility | Approved / in development; isolated layout work only after checking graphical candidate overlap. |
| 3 | UI-05 / ANIM-01 | Protocol-independent animation visuals and lifecycle work | In development; preserve current local candidate and evidence; finish current G5 acquisition/review checkpoint before execution. |
| 4 | APP-01 / REL-03 | About, support, version history and release notices | Approved planning; static content/design first, no deployment tooling changes. |
| 5 | UI-09–11 | Home consistency, setup and settings design | Approved planning; reconcile existing implementation first. |
| 6 | GAME-01–04 | Checkout routes, placements, Cricket closure, handicap | Planning and rule/test design only until overlap and implementation approvals reconciled. |
| 7 | SPEC-01–06 | Spectator design, including local opt-in broadcast | Planning only for protocol-dependent changes; SPEC-06 Proposed under Corrections. |

Independent means no ongoing Claude implementation dependency for the bounded preparation task, not exemption from reciprocal review, independent execution, owner approval or release gates. Reports/statistics remain parked pending security. G5-FB06 and G5-LD05 remain deferred unresolved release-review items. No further legacy G4C.5-D diagnostics; hardened re-verification required.

### Claude outstanding queue / shared dependencies

| Priority | ID | Outstanding work | Status |
|---|---|---|---|
| P0 | QA-01 / REL-03 | Qualify independent hosted QA runner; reconcile latest r3.1 diagnostic, exact fingerprints, full suite evidence and fresh preflight | Blocked: Q5a 617/618 FAIL; Q5b HOLD. Latest returned review 7758170218 gives conditional narrow clearance for preflight of rev6e 8b752d224457eb69710197c48334963c16db062e, not execution approval. |
| P0 | SEC-01 / SEC-04 / ONLINE-01 | PR35 online resume, heartbeat, forfeit report and mutual rematch | Under review / HOLD; PR open; independent full candidate testing and physical acceptance pending. |
| P0 | SEC-02 / SEC-03 | Access/privacy hardening, environment identity and acceptance reconciliation | Approved / awaiting testing; verify latest evidence, do not assume completion. |
| P0 | SEC-05 / INT-01 | Security-first rollout, feature parity, hardened integration, transition and rollback | Blocked pending QA, security, owner acceptance and exact release authorization. Preserve scoreboard alignment correction. |
| P1 | UI-01 / UI-05–08 / ANIM-01 | Independent review of graphical candidate, lifecycle and resource corrections, display and physical tests | Awaiting testing; include deferred FB06/LD05 disposition before public release. |
| P1 | SPEC-06 | Review broadcast privacy, read-only spectator access, authorization and cleanup design | Proposed; no implementation authorization. |

Owner retains physical device acceptance and exact-SHA release approval. Latest local G5 targeted offline review was reported in project conversation; full result not available in this reconciliation, so no new gate credited. Prior unsupported synthetic-execution claims were withdrawn in issue #27; do not count them as tests. Latest rev6e targeted 32/32 execution is recorded by reviewer, full suite and raw fingerprints not independently established here. No application runtime tests executed in this documentation pass. Current environment heads and served bytes not independently refreshed; no deployment status promoted. Older open draft PRs 18–20 and 26 remain untouched. Next recommended independent item APP-02 read-only inventory and design reconciliation. No application, workflow, rules, merge, activation or deployment authorization granted by this publication.


### APP-02 independent audit checkpoint — 2026-12-16

Status: Under review; static audit only. Four index.html rule-function blocks identical (main blob 9f8e73b254f9189fc253ccc98015c98c30bca51a; staging/scoreboard-alignment f4ae0d673b9cd4f642df24ab29ddba498aa978a5; security-hardening-v1 b861019cbb26cb02a36d7a264b9f54c2954e43a5; feature/small-screen-gameplay-v1 b7faf7a1dc053e9fa28435ee261722814e4abb1a). Home library absent in all four inspected renderers. Existing setup and gameplay-menu rules retained. Proposed searchable library and direct gameplay header access, theme-aware, offline, no new permissions. User authorized continued read-only audit, not implementation.

Main static engine findings: F01 121 Ladder skips impossible three-dart checkouts; F02 withdrawn (coAttempts returns Infinity for ladder, 40 for Catch 40; initial assumption of configured cap incorrect); F03 ladder result key includes finish count after highest checkout (shared ladder limits relevance); F04 X01 aggregate entry cannot verify actual double-in/out dart sequence; impossible checkout totals rejected rather than automatically recorded as bust; F05 JDC Shanghai bonus applies in both Shanghai sections; F06 Bob's 27 all eliminated outcome uses most turns survived, ties possible. Additional content gaps: Halve-It zero even total halves score; Medley deciding leg is per set and active-leg help currently uses match.game; Catch 40 scoring helper gives three points for finishes in at most two darts. ATC manual hit reporting and camera path require separate verification. No gameplay defect confirmed by runtime tests. No application code or deployments changed. Next: complete variant/branch engine parity and UI action audit, prepare full content, then design acceptance and isolated implementation approval. Claude final independent review remains required.


### APP-02.3 extended static audit — 2026-12-16

Read-only application inspection completed for scoped checkpoint. Source blobs unchanged from preceding checkpoint. Compared 19 named function bodies (coVisit, coFinish, coAttemptEnd, coNext, submitScore, finish, throwDart, killerDart, halveScore, endHalveTurn, rgRounds, rgDart, rgEndTurn, finishRG, medleyKind, nextLeg, corkGame, rulesFor, rulesOverlay) against main: staging 19/19, graphical 19/19, security 18/19; 56/57 exact matches. Security killerDart difference confined to rejected-entry history restoration and ownership metadata; preserve it. This is scoped textual comparison, not full engine or runtime equivalence.

CATS catalogue: 21 selectable entries across X01 (601,501,301,101,medley), Cricket (cricket,cutthroat,hammer), Party (killer,halveit,shanghai,baseball,golf), Practice (atc,atcd,atct,bobs,countup,jdc,c121,catch40). Existing rule handlers cover all entries. Relevant variant constants inspected match across branches. ATC manual Hit/Miss trusts user; camera checks target and atcOk multiplier (standard any, doubles double including bull, trebles triple except either bull). Recommend existing four categories instead of initial three; design proposal pending acceptance.

Navigation: setup rules uses settings; gameplay rules uses active match.game and opts; closeRules returns to quit menu in game, null otherwise. Direct header access needs origin-aware return. Existing rules/closeRules actions allowed during opponent turn; preserve security branch-specific guards. General render invokes animation, bot and camera-related paths; no direct scoring mutation in rules actions, but runtime state preservation unverified. Test pending entry, turn/history, modal precedence, focus, online updates, bot/camera, animations and spectator read-only boundaries. No app changes or deployments. APP-02.3 scoped static audit complete; APP-02.4 content preparation next, runtime/branch integration and unpublished candidate reconciliation remain release gates. Claude independent review required before acceptance.


### APP-02.4 content preparation — 2026-12-16

Prepared [APP-02-GAME-INSTRUCTIONS.md](APP-02-GAME-INSTRUCTIONS.md), 21 articles in existing four categories, each with objective, setup, play/scoring, example, winning and app controls. Content commit 5c679d5fe80ecbfc4243a202034daa27afeab589; blob ac13ea8fd30c7de9b04cae1aca5aaef1c2052828; exact read-back PASS. Includes ladder skipping/banker, Catch 40 points, JDC bonus in both sections, Bob's 27 elimination fallback, ATC bull variants, X01 aggregate entry limits and Halve-It zero/parity. Examples manually derived, not runtime-tested; exact control labels/availability and unpublished candidate parity remain verification gates. APP-02.4 draft preparation complete, content under review; APP-02.5 design acceptance next. No application code, security or deployment changes. Claude independent review remains mandatory before integration.


### APP-02.5 interface design — 2026-12-16

[Interface design proposal](APP-02-INTERFACE-DESIGN.md) prepared and published; commit 130b4274bc98f5880922490fc7348f9582aed591. Covers home clubhouse tile, searchable 21-entry library, responsive articles, direct gameplay help including Killer separate header, origin-aware return, theme/accessibility and regression gates. Design awaiting owner acceptance; APP-02.5 not yet accepted, APP-02.6 not started. No application code or deployment changes. Exact layout fit and unpublished graphical candidate reconciliation pending.


### APP-02.6 preflight — 2026-12-16

Owner approved APP-02.5 and isolated implementation, explicitly no merge or deployment to LIVE/STAGING/SECURITY. Refreshed heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a. Main workflow directory contains three manually dispatched QA/emulator workflows; inspected trigger headers and deployment command patterns. Pages configuration GET rejected by connector allowlist; historical docs identify LIVE Pages but not fresh publishing configuration. Hold branch creation/application writes until publishing source confirmed; proposed baseline main exact SHA above, not yet selected finally; unpublished graphical candidate must remain untouched. No workflow dispatch, merge or deployment. APP-02.5 accepted; APP-02.6 preflight in progress. Owner may provide Settings > Pages source/branch screenshot (read only). Preserve security-first and reciprocal testing gates.


### APP-02.6 isolation clearance — 2026-12-16

Owner supplied Pages settings screenshot: deploy from branch main / (root), HTTPS enforced. Combined with inspected manual-only baseline workflows, clears scoped feature branch creation. Rechecked main head ddf4f8f25136ffce5a8b5922bf92cb500cdb2766 immediately before creation; created feature/app-02-game-instructions at that exact SHA and verified branch head. Immutable baseline is rollback reference. No application edits, merge, workflow dispatch or deployment performed. Next: reconcile current source blobs and navigation insertion points, implement approved UI on feature branch only; preserve unpublished graphical candidate and security-first integration gates. Screenshot owner-provided, not independent API verification.


### APP-02.6 first implementation increment — 2026-12-16

Feature branch only: 229433f2ce956c6db73a422714d30bd87ce7ac63, index blob 405e871590fdffd908f88ad4665a31a496408bc2, exact readback PASS. Added clubhouse entry, category/search catalogue, 21 six-section articles imported from approved draft, local navigation and basic responsive CSS. First content extraction attempt stopped before writing because multiline regex matched line endings; corrected extraction validated 21 articles x six sections. No runtime/syntax test yet; source readback is not execution evidence. Direct gameplay help, dynamic option context, focus/scroll restoration, desktop split pane, guest setup access review, and full accessibility/regression remain pending. No scoring engine changes intended; verify net diff and protected heads. No merge/deploy/dispatch. Baseline ddf4f8f25136ffce5a8b5922bf92cb500cdb2766. Reciprocal review required.


### APP-02.6 direct gameplay increment — 2026-12-16

Feature branch commit 7e9633e24ac04b5e0767b6226f43ef5f91aa56fe, blob 4991cb36dff3116739d93fbe587d01086cce3697, exact readback PASS. Added compact question-mark help with accessible How to Play label to two-player, multiplayer and Killer headers; separate rulesDirect dialog origin, existing configured rules renderer, opponent-turn allowlist entry, initial close focus/Escape/Tab handling and return focus. Direct opening guarded by existing overlay and halveBusy; pending checkout/cork/over supersede direct help. No runtime evidence yet. Remaining: verify modal priority including asynchronous session overlays, focus/scroll behavior, header fit, full article integration in contextual help, desktop layout and guest entry; static syntax/diff and regression tests. Question-mark icon chosen for compact fit pending visual verification. No merge, deploy or dispatch.


### APP-02.6 responsive/context increment — 2026-12-16

Feature branch commit 6bdc5875031e754ca5a34031ad06daacac61c5ec, blob 0def75c346a2a959ee892184a95b657dae543357; exact readback PASS. Added desktop split pane at 1024px, mobile article view, setup library entry (including guest), setup step retention, library scroll/focus return, visible focus styling and contextual objective/example/control excerpts beneath authoritative configured rules. No full contextual article replacement; avoids conflicting general options. Remaining static syntax/net-diff checks and runtime verification, including search/filter while desktop article selected, modal focus on online rerender, guest setup entry visibility, header fit and large text. No claim of accessibility compliance or runtime pass. No merge/deploy/dispatch. Next APP-02.6 static verification and correction before implementation evidence closure.


### APP-02.6H initial static verification and expanded rules gate — 2026-12-16

Candidate blob 0def75c346a2a959ee892184a95b657dae543357 compared to immutable baseline blob 9f8e73b254f9189fc253ccc98015c98c30bca51a. Three nonempty inline scripts compiled via V8 Function constructor without execution: 3/3 PASS. Catalogue JSON parsed: 21 articles, 126 sections. Scoped textual extraction of 235 baseline named functions identified seven changed render functions (renderHome, rulesOverlay, renderSetup, renderHeader, renderOverlay, renderGame, render), four added UI helpers; 228 unchanged by this extraction. Not full net-diff or runtime proof; top-level handlers/constants require separate review. Existing rulesFor unchanged. Reviewed its complete text: known gaps include ladder skipped targets, JDC bonus in both sections, Bob's 27 all-eliminated fallback, Halve-It positive parity, Medley set wording and ATC treble bull exception clarity. Mandatory APP-02.7 rules acceptance matrix for all 21 entries: compare game rules, configured options, all instruction surfaces, engine and worked examples; execute normal/edge/finish tests, distinguish rule variants from defects, document discrepancies and seek separate approval for scoring changes. Claude independent review APP-02.9. No application writes or deployment this increment. Static gate remains open pending full diff and correction; no runtime claims.


### APP-02.6H correction and ordered static review — 2026-12-16

Owner approved expanded all-game rules verification. Candidate commit 27a1b94039cb69bad5171c701c5510937f07d851, blob 8b08bc3a6f28e42fc0f4ad61a309475a3124dfaa; exact readback PASS. Corrected desktop selection/filter mismatch, focus restoration on rerender, direct help dismissal on higher-priority session overlays, background button guard. Three inline scripts compiled without execution PASS. Ordered baseline-to-candidate line alignment reached both ends with 18 edit regions, all in CSS, catalogue, rendering or UI event handling; scoped named-function comparison 228 unchanged, seven changed rendering functions, five new UI helpers. All 21 category IDs present and six sections each; raw JSON key order differs due to integer-like JS keys, catalogue uses CATS order. No runtime verification. Remaining concern: search clearing selected article updates DOM without updating top navigation label/action; correct before candidate freeze. Also verify non-button background interaction and asynchronous focus/scroll in browser. APP-02.6H remains open for correction and final evidence. No merge/deploy/dispatch.


### APP-02.6H/I static candidate checkpoint — 2026-12-16

Final navigation correction commit c2e0fd7a498f28b27c32738479ba10bf29720f21, blob 76725d9c29f9881b2fc60320df6272437329c369, exact readback PASS; 3/3 inline script syntax PASS. Ordered line alignment against ddf4f8f baseline complete, 18 UI-only edit regions, 228 unchanged named functions and seven changed rendering functions. Sorted catalogue IDs match exactly 21/21, 126 sections. Static implementation checkpoint frozen at this commit for APP-02.7 audit, not release approval. Browser, accessibility, security compatibility and gameplay tests pending. X01 article examples independently arithmetically checked: 85 leaves 516/416/216/16 respectively; D20=40. Recognized external rules not yet sourced; no game certified. No merge/deploy/dispatch.


### APP-02.7A X01 and Cricket reference checkpoint — 2026-12-16

Frozen candidate c2e0fd7. DRA 2024 rules 6.3.1–3 reference https://australiandartsassociation.com.au/wp-content/uploads/2026/01/DRA-Handbook.pdf#page=14 supports standard 501 start/finish/bust; bull reference https://portsmouthdartsacademy.co.uk/wp-content/uploads/2022/04/DRA-Rules.pdf#page=11 (2019 historical). Cricket/Cut-Throat secondary reference https://dartsnet.com/answers/cricket-rules/; Hammer secondary reference https://www.dartscores.app/darts-games/hammer-cricket (search excerpts only, full variant reconciliation pending). Inspected actual throwDart, rgEndTurn, hammerMult and three articles. Cricket example surplus 2*20=40; Cut-Throat 3*20=60 per open opponent; Hammer 20+80+180=280, miss penalty -60. Source logic consistent with examples; no execution. Medley source confirms alternating legs and deciding choice; external source not independently retrieved this increment. X01 aggregate input limitations remain. All 21 games uncertified. No application writes, merge or deployment. Continue party/practice reference audit and test matrix.


### APP-02.7A party/practice initial review — 2026-12-16

All remaining 13 articles inspected from frozen candidate c2e0fd7; relevant killerDart, halveScore, endHalveTurn, rgRounds and constants reviewed alongside earlier rgDart/rgEndTurn/coAttemptEnd. Initial internal review coverage 21/21, certification 0/21. Secondary external reference excerpts: https://countdarts.com/en/help/party-games (Shanghai instant win, Halve-It rounds down in that implementation); https://www.dartspal.com/darts-topics/rules (Killer doubles-only variant, Baseball nine innings, Golf 18-hole variant); https://dennis-otto.github.io/homedarts-for-autodarts/entities.html (Bob's 27, 121, Catch 40 including 99 exception, JDC); https://dartstarter.co.uk/jdc-challenge (3380 maximum); https://countdarts.com/en/training (practice formats). Preserve approved Halve-It ceil and Killer zero survival; Golf nine-hole last-dart variant and ATC bull choices document as app-specific. Catch 40 external 99 three-dart exception differs from app coPts(3)=2; requires stronger reference and owner decision before any scoring change. JDC maximum arithmetic 6*(10+11+12+13+14+15+15+16+17+18+19+20)+1200+1100=3380. No runtime tests; references are secondary excerpts, not exhaustive. No application changes/deployments. Next: resolve Catch 40 rule provenance and build executable matrix.


### APP-02.7A Catch 40 confirmed discrepancy — owner decision required

Reference https://www.godartspro.com/catch-40/ publishes rules attributed to John Part, explicitly awarding 3 points for 99 in 3 darts. Corroboration https://www.dartscores.app/darts-games/catch-40 and https://dsc-kastanie.de/download/Spiele/Catch_40_-_Regeln.pdf. Current coPts(d) ignores target; coAttemptEnd uses coPts(total). Current theoretical maximum 119 vs advertised 120. Proposed narrowly scoped correction: target-aware points calculation for 99 in exactly 3 darts, reconcile all coPts call sites and instruction surfaces, test all 40 targets, failure/bust, stats and multiplayer; preserve historical results unless separately authorized. Separate gameplay correction approval required; no scoring writes or deployments. Also correct prior JDC documentation arithmetic: 1050+1100+1230=3380; previous expression in party/practice checkpoint was erroneous. No runtime certification.


### APP-02.7 Catch 40 approved isolated correction

Owner A&P: correct 99 in three darts, preserve historical results, test in isolation, continue audit, no deployment. Feature commit 951e37a7b03403d58887bc6e6d93a54bbdab41ae, blob 8c3ce6a476b5fb1787f10cf5c00c7553a4bd6c37; rollback c2e0fd7. Changed coPts(d,t), sole call coPts(total,t), configured rules text and article example (57+10+32=99). Exact readback and 3/3 script compilation PASS. Executed extracted actual coPts: 280/280 target/dart-count combinations; maximum 120. Executed actual extracted coAttemptEnd with synthetic state and stubbed toast/coAttempts: 400/400 target/count/success combinations, checking points, finish count, progression, history note, turn-log points and final target out flag. Synthetic impossible checkout combinations are scoring-unit tests, not legal checkout verification. No historical migration, no merge/deploy/dispatch. Full checkout entry/bust, persistence, stats/reporting, multiplayer and browser tests remain pending; no game certified. Draft source document still needs synchronization. Continue rules reconciliation and executable matrix.


### APP-02.7 Catch 40 checkout-entry regression increment

Instruction draft synchronized at 0526d2f4fddf598e14c46ff8eff3a33b6229bc43, exact readback PASS. Candidate 951e37a unchanged. Executed actual extracted checkout/oneDart/coVisit/coFinish/coAttemptEnd and actual score constants with synthetic Catch 40 state; UI, persistence, snapshots and coNext stubbed. Seven cases PASS: 99 direct three darts awards 3; 59 then D20 awards 1 in four; overscore bust then 99 awards 1 in six; leave-one bust then 99 awards 1 in six; two overscore busts award zero; 61 and 100 two-dart finishes award 3. Total isolated Catch 40 checks 687/687 (not full gameplay). No application changes or deployments. Remaining multiplayer, persistence, stats and browser verification; other game matrix pending. No owner intervention needed.

## Organizational migration — 2026-12-16
Owner approved ten numbered conversations and 49 unique primary assignments (48 baseline plus SPEC-06). CONVERSATION-OWNERSHIP.md supersedes earlier primary category names, including SPEC-06 now owned by 06 — Online & Spectators with Gameplay, Graphics/UI, Security and Testing support. See CROSS-CHAT-ROUTING.md, CHATGPT-TASKS.md and CLAUDE-TASKS.md. No status, scope, security or release gate changed by reassignment.


## DOC-01.3 — Organizational labels (2026-12-17)
Owner explicitly approved creation of 40 proposed labels, preservation of ten originals, inventory verification and documentation only. Owner PowerShell execution at local 01:01 (evidence directory dartfusion-DOC-01-3-20261217-010104; log dartfusion-DOC-01-3-labels-powershell-20261217.log) reported PASS for account/repository, baseline, conflicts, original IDs/name/color/description preservation, new metadata and final inventory. Initial WSL attempt stopped before creation because jq was missing; PowerShell replacement succeeded. ChatGPT independently read repository labels through connected drknss89 account: 50 total, all names/colors/descriptions match returned inventory; 10 originals, 40 additions (priority 4, status 10, area 10, owner 4, env 5, gate 7). Original ID preservation is owner-script evidence, not independently compared to a pre-creation ID snapshot. Documentation recovery baseline 9325979172ef6777ac6be8f981418e95d0384edb. No issue/PR classification, closure, branch lifecycle change, application edit, merge, activation or deployment authorized or performed by this task. All security and release holds remain. DOC-01.3 complete on verified documentation readback; next DOC-01.4 classification proposal requires separate approval. Remaining historical/branch reconciliation and operational acceptance pending.


## DOC-01.4 — Issue and PR classification (2026-12-17)
Owner approval at approximately 01:12 EST: apply exact proposed assignments to ten open issues and five open PRs, verify and document conventions; no closures, merges, splitting, assignee/title/description changes, branch lifecycle changes, application changes or deployments. Recovery documentation baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. ChatGPT connected drknss89 account: preflight 50 labels, 15 open records all unlabeled PASS; 15 additive label operations PASS; readback exact assignments 15/15, 114 assignments (68 issues, 46 PRs), titles/bodies/open states unchanged. No other mutation requested. Assignees and PR head identities not separately compared in this run. Classification is metadata only, never authority. One priority, one lifecycle status where applicable, one accountable owner/shared, primary and supporting areas, applicable environments and all applicable gates; original labels for issue type. Standing issues #6/#27 intentionally lack lifecycle status. Historical PR #18 completed means capability check only, not merge permission. All five PRs do not merge/do not deploy. Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostics HOLD, security-first release BLOCKED unchanged. Next: read-only historical/branch reconciliation and operational acceptance; no closure or retirement authority.

- #6: area: 01 general updates; documentation; owner: shared; priority: high
- #7: area: 04 graphics & UI; area: 09 testing & releases; gate: independent review; gate: regression required; owner: Claude; priority: medium; status: awaiting review
- #8: area: 09 testing & releases; env: isolated testing; owner: Claude; priority: medium; status: awaiting review
- #9: area: 09 testing & releases; env: staging; owner: Claude; priority: high; status: awaiting review
- #10: area: 08 security; env: security; gate: independent review; gate: physical testing; gate: regression required; gate: release blocker; owner: Claude; priority: critical; status: in progress
- #11: area: 04 graphics & UI; env: staging; owner: shared; priority: medium; status: awaiting review
- #13: area: 03 gameplay; enhancement; gate: do not deploy; gate: do not merge; gate: independent review; gate: regression required; owner: ChatGPT; priority: high; status: in progress
- #18: area: 01 general updates; documentation; gate: do not deploy; gate: do not merge; owner: ChatGPT; priority: low; status: completed
- #19: area: 03 gameplay; env: development; gate: do not deploy; gate: do not merge; owner: ChatGPT; priority: low; status: awaiting review
- #20: area: 03 gameplay; env: staging; gate: do not deploy; gate: do not merge; owner: ChatGPT; priority: low; status: awaiting review
- #25: area: 04 graphics & UI; env: development; gate: do not deploy; gate: do not merge; gate: independent review; gate: physical testing; gate: regression required; owner: ChatGPT; priority: high; status: in progress
- #26: area: 04 graphics & UI; area: 09 testing & releases; env: development; gate: do not deploy; gate: do not merge; gate: independent review; gate: physical testing; gate: recovery point; gate: regression required; owner: ChatGPT; priority: high; status: on hold
- #27: area: 01 general updates; documentation; owner: shared; priority: high
- #33: area: 03 gameplay; area: 06 online & spectators; area: 08 security; env: security; gate: independent review; gate: physical testing; gate: regression required; owner: shared; priority: high; status: in progress
- #35: area: 06 online & spectators; area: 08 security; area: 09 testing & releases; env: security; gate: do not deploy; gate: do not merge; gate: independent review; gate: physical testing; gate: regression required; gate: release blocker; owner: Claude; priority: critical; status: on hold


## Historical feature protection — 2026-12-17
Owner A&P approved [HISTORICAL-FEATURE-PROTECTION.md](HISTORICAL-FEATURE-PROTECTION.md) under DOC-01/QA-01. ChatGPT (02) created 28 traceability groups at f68049f853e17143fb24ec48fcd6b37427ebacbf; recovery baseline 6697b19fab501360e6fb3a9c17016c2a82948d78; exact content readback PASS. All 49 roadmap IDs and ownership preserved. QA-01 and relevant numbered owners must reconcile historical references and record applicable exact-candidate regression; all current runtime verification pending. No new implementation, tests, merges, activation or deployment. Existing security and release holds unchanged.


## DOC-01.5 — Branch register (2026-12-17)
Owner approved documentation-only publication. [BRANCH-REGISTER.md](BRANCH-REGISTER.md) published at bab913d3bbb411212524da66fd30bfb43468319b; exact readback PASS. 70 branches, full SHAs, six reported protected, eight categories; all retained. Recovery baseline 27bbe23886dd46236a15daf4166dc1ec59306336; concurrent historical feature protection records preserved. Prior ancestry and pending functional supersession/protection reviews recorded. No branch lifecycle/protection, issue/PR, application, merge or deployment changes. Existing holds unchanged. Next DOC-01.6 historical continuity reconciliation; no retirement authority.


## HP-01–28 evidence mapping — 2026-12-17
See [historical regression evidence mapping](HISTORICAL-FEATURE-PROTECTION.md). DOC-01/QA-01 preliminary review: 10 historical regression groups, 8 partial, 2 isolated, 2 coverage gaps (HP05 bots, HP19 caller voice), 2 HOLD, 4 concept/deferred/future. No current acceptance established. QA-01 detailed planning pending; no new execution or approval. Recovery 4a7faa169bab37d3ac15ea3a46dda7e696b8deba.


## DOC-01.6 / DOC-01.7 — Continuity reconciliation (2026-12-17)
Owner A&P approved documentation only. [HISTORICAL-CONTINUITY.md](HISTORICAL-CONTINUITY.md) published at 4ae2067ae4feee54b49871e6c57dd351b773e251, exact readback PASS; recovery 5f5a6e0b255dd662b5a9d469002e86719453c814. Preserve all 49 IDs, ten numbered owners, HP mapping and historical records. Individual full transcripts and original approvals/evidence remain incomplete; assistant-reported results are not independent verification. December 10 G.4B.3/G.4C next and pre-R5 instructions are historical, not authority. Q5a FAIL617/618, Q5b/PR35 HOLD, legacy diagnostics HOLD, G5-FB06/LD05 deferred unresolved, security-first release BLOCKED. Preserve all security/release gates. No new tests or application/issue/PR/branch lifecycle/activation/merge/deployment changes. DOC-01.8 operational acceptance pending.
DOC-01.3–05 complete; continuity gaps explicitly tracked; no roadmap status promotion or new IDs.


## DOC-01.8 — Owner operational acceptance (2026-12-17)
Owner explicitly A&P accepted organizational migration with all outstanding verification items retained. ChatGPT 01; recovery c385364b9b1fb647cf8fa9f8d527b9ad4f60b85e. Read-only acceptance audit: 49 IDs (48 table + SPEC-06 overlay), 50 labels, 15 classified open records, 70 branches, 69 non-doc heads unchanged, both task registers and continuity navigation present. Organizational migration accepted 16/16; not application completion or release clearance. Full historical transcripts, original approval/local evidence, functional supersession, effective protection and live weekly audit configuration verification remain pending; Claude acknowledgment pending. Preserve HP01–28, all roadmap IDs, prior approvals and existing assignments. Q5a FAIL617/618; Q5b/PR35 HOLD; legacy diagnostics HOLD; G5-FB06/LD05 deferred unresolved; security-first release BLOCKED. Option S, P1–P6, applicable 48h transition/adoption, rollback, G.1–G.10, independent and physical/served acceptance remain mandatory. No new tests, application changes, branch lifecycle changes, merges, activation or deployments. Notify Claude via issue27; continue only existing scoped authorized tasks through numbered owners.


## Graphics & UI source reconciliation — 2026-12-19

Owner A&P authorized documentation-only publication of [GRAPHICS-UI-AUDIT.md](GRAPHICS-UI-AUDIT.md) and seven management record updates. ChatGPT, 04 — Graphics & UI; UI-01–04 and UI-08–11. Documentation recovery/parent: `f307e91f1f1dd96407d3e19eef879c7812575e0a`.

All 49 IDs and prior statuses/approvals remain intact. UI-01 local R5 recovery/readiness HOLD; UI-02 centering and permanent keypad/dialog corrections pending; UI-03 approved non-grid Option 2 design and 44px target dependency/recovery review; UI-04 scroll behavior located in source with exact-candidate acceptance pending; UI-08 V2 integration after security gates; UI-09 renderer/scoped CSS parity only; UI-10/11 existing redesigns located, original requirement/persistence/acceptance verification pending. No workstream added, closed or reprioritized. The audit gives source-based dispositions, not an application-completion claim. See audit for candidate identities and 03/05/06/07/08/09/10 dependencies. Preserve Option S (security first), P1–P6, the applicable minimum 48-hour transition subject to adoption verification, rollback requirements, G.1–G.10, reciprocal independent review/testing, exact-candidate owner approvals, 3E.2A offline readiness HOLD, Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD and G5-FB06/G5-LD05 deferred unresolved. No release gate is waived.


## QA-01 / REL-03 — Rev6e and Q5a read-only reconciliation (2026-12-19)

Owner A&P directly approved documentation-only publication in 09 — Testing, Bugs & Releases on 2026-12-19 (exact time not available). Contributor: ChatGPT; security/infrastructure lead and reciprocal reviewer: Claude / 08. Repository: drknss89/darts-scorer; branch: docs/project-management; recovery/parent: `29c91da78d8689c611f6293061ca2639f48256ab`. The preceding 04 Graphics & UI publication at this parent is retained. No change to existing roadmap IDs, priority, ownership or release authority.

See [detailed evidence and review findings](TESTING-REGISTER.md#qa-01--rel-03--rev6e-and-q5a-read-only-reconciliation-2026-12-19).

QA-01 approved, REL-03 approved planning; P0 runner qualification remains blocked. Bounded evidence reconciliation complete (7/7 fingerprints, archived Q5a integrity); R31-RV-01–04 pending disposition, full independent suite and fresh exact-SHA approval pending. 09 primary, 08/Claude security support, 01 coordination, 02 oversight. Preserve all 49 IDs, existing priorities and statuses; INT-01/UI-06/07/REL-02 gates unchanged. No new workstream or release authorization.

Preserve Q5a FAIL 617/618, Q5b and PR #35 HOLD, 3E.2A readiness HOLD, legacy diagnostic HOLD, hardened G4-01/02 verification, G5-FB06/G5-LD05 deferred unresolved, Option S security-first P1–P6, applicable minimum 48-hour transition and adoption verification, rollback, G.1–G.10, statistics/privacy/legal/integration and physical-device/served-identity gates. No candidate or harness execution, RUN.txt creation, workflow dispatch/retry, application changes, infrastructure activation, merge or deployment authorized or performed in this documentation task. No release clearance.


## QA-01 / REL-03 — Rev6f proposed regression and evidence acceptance (2026-12-19)

Owner directed documentation reconciliation and preparation only in 09 — Testing, Bugs & Releases, 2026-12-19 (exact approval time unavailable). ChatGPT independent reviewer; 08/Claude security/infrastructure lead. Recovery parent `14d250582d63fce9fdf3cbed6e1831ce4ebe31cb`; retain intervening Animations & Sound publication. Baseline `qa/acceptance/r31-probe` at `8b752d224457eb69710197c48334963c16db062e` verified unchanged. [Claude disposition and migration ACK](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862120403) (06:10:36Z); [ChatGPT ACK](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862165895) (06:12:47Z). Rev6f PROPOSED, not approved or implemented; no candidate SHA yet. No new execution authorized.

See [Rev6f regression and evidence acceptance](TESTING-REGISTER.md#qa-01--rel-03--rev6f-proposed-regression-and-evidence-acceptance-2026-12-19).

QA-01 approved, REL-03 approved planning, P0 qualification BLOCKED. Rev6f proposal and independent acceptance requirements prepared; all four findings open. 08/Claude scope disposition and owner approval pending, then 09 exact-candidate review and separately authorized independent testing. Preserve all 49 IDs, ownership and priorities; no new workstream.

Preserve Q5a FAIL 617/618, Q5b/PR35 HOLD, 3E.2A readiness HOLD, legacy diagnostic HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved, Option S security-first P1–P6, applicable minimum 48-hour transition/adoption, rollback, G.1–G.10, reciprocal independent testing, exact-candidate owner acceptance and integration/statistics/privacy/legal/physical-device/served-identity gates. No application or runner implementation, test execution, RUN.txt, dispatch/retry, infrastructure activation, merge or deployment. No new roadmap IDs or status promotion. 01 owns c-log and approval coordination; 02 reconciles roadmap; 08/Claude owns correction proposal; 09 owns independent acceptance. Owner transfers handoffs; no automatic cross-chat delivery.


## Consolidated Master Roadmap reconciliation — 2026-12-19
Owner direct A&P in 02 — Master Roadmap, 2026-12-19 (exact time unavailable), approved eleven management documents only. Contributor ChatGPT; recovery baseline 56cbeac881b917fd4a572847e0d099d71363f9e4. Existing 49 IDs, statuses, priorities, ownership and approvals unchanged. Earlier pending migration ACK/source disposition statements are historical: Claude ACK confirmed in issue27 [7862120403](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862120403), ChatGPT ACK [7862165895](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862165895). No runtime acceptance promotion.
- APP-02 candidate 951e37a7b03403d58887bc6e6d93a54bbdab41ae: 21 articles/126 sections, 687 historical isolated executions, 0/21 full certification. 03 reports missing approved 130 banker example in 121 Ladder (spec e47492781758526cecc2c51402cd235757f34e37, issue13 comment 7775748749); other content discrepancies pending. Catch40 approved correction retained; no additional scoring change. GAME-01–05 statuses unchanged; PR21–23 reported merged, PR19–20 older drafts retained.
- UI-01–04/UI-08–11: [audit](GRAPHICS-UI-AUDIT.md), 29c91da78d8689c611f6293061ca2639f48256ab. Inspected LIVE ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STAGING 1bd6f72c7d6f4d5d6d94593795687ba270602079, SECURITY 204f2f295c541596930346ac2e1341ba4300b55b, GFX 3185ee16a3dd5b40b8fa81034e341ed6427eb55a. UI01 R5 recovery HOLD; UI02 centering/keypad/dialog outstanding; UI03 Option 2/44px dependency; UI04 scroll source present; UI08 V2 STAGING/GFX only, hardened integration pending; UI09 renderer/27 CSS lines parity; UI10 setup present, SECURITY code maxlength40 vs legacy4; UI11 renderer parity. Source only, local G5E7 exact identity and physical/served acceptance pending.
- SPEC-01–05 approved design concepts, SPEC-06 proposed only; [specification](SPECTATOR-DESIGN-SPECIFICATION.md) at 780f00959bccd392a965c51fe219efcab7ed2d68. Four Classic/Precision simplified/extended configurations, SP-T01–20 proposed acceptance; hardened synchronization, read-only permissions, privacy, placements/closure and opt-in local broadcast dependencies retained. No implementation completion.
- UI05 Approved, ANIM01 In development. [Inventory](ANIMATION-EVIDENCE-INVENTORY.md) at 14d250582d63fce9fdf3cbed6e1831ce4ebe31cb; 100 published copies, 05 reports 10 additional private copies (110 total), seven distinct additional fingerprints, original Halve-It reference, Killer V1/V2 previews and 21 legacy effects, archive integrity PASS, professional180 approval recovered but exact preview binding incomplete. Additional evidence not independently inspected or published here. Preserve animation-v2 fc7f226fd24a44fa2c1411d8cd2a535e7e3e4500 and backups; blue Reaper six-second sequence, production frames, original celebration artwork, Winner fireworks, Bust split, High Checkout, Elite167, Madhouse, sound and preview isolation outstanding. G5E7 scoped historical acceptance not release acceptance.
- QA01/REL03 P0 with SEC01–05 support: Rev6e 8b752d224457eb69710197c48334963c16db062e on qa/acceptance/r31-probe. 08 reports independent source confirmation RV01/RV04 defects and RV02/RV03 evidence/validation gaps; 09 published source disposition and regression requirements at recovery baseline. All four open. Claude 121/121 offline and fingerprints contributor-reported outside documented execution scope, not independent/qualification evidence. Rev6f PROPOSED, NOT APPROVED OR IMPLEMENTED; no candidate SHA. See TESTING-REGISTER.md Rev6f matrix. 01 approval coordination, 08 security/Claude correction lead, 09 independent review/testing, 02 oversight. Scoped approval -> recovery -> isolated correction -> authorized regression -> independent review -> fresh preflight -> separate hosted approval -> qualification -> separately authorized Q5a rerun -> Q5b/PR35 gates.
Preserve Q5a FAIL617/618, Q5b/PR35 HOLD, 3E.2A HOLD, legacy diagnostic HOLD, hardened G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable minimum 48h transition/adoption, rollback, G.1–G.10, reciprocal independent review and statistics/privacy/legal/integration/physical/served gates. Production release BLOCKED. No application/runner changes, tests, raw uploads, issue/PR changes, branch lifecycle changes, RUN.txt, dispatch, activation, merges or deployments. Owner routes findings to 01/03/04/05/06/08/09; no automatic delivery.


## 2026-12-19 — APP-02.7 instruction reconciliation and isolated regression
ChatGPT (03 — Gameplay), owner direct A&P 2026-12-19 (exact timestamp unavailable). Candidate 348226a44b00e057c146b9fd38f2cbaebc121510 on feature/app-02-game-instructions; index blob 0745fac9e70106ec71730e2af53870e255ce42a0. Recovery baseline 951e37a7b03403d58887bc6e6d93a54bbdab41ae and management baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; durable backup refs verified. See [APP-02.7 evidence and scope](APP-02-7-REGRESSION.md). Only instructionArticles and rulesFor text changed; all other source identical. 21/21 modes exercised/completed in extracted-function scenarios (two corrected Cricket test expectations); final 21/21 article string-render and first-action undo checks. 76 successful and 2 original failed case executions across revisions, separate from historical 687, not unique assertions or full acceptance. 0/21 full certification. Browser, storage, full stats/persistence, multiplayer, accessibility, device and reciprocal Claude review pending. No merge, hosted diagnostics, infrastructure activation or deployment. All existing holds and release gates retained.
APP-02.7 content reconciliation and extracted-function regression complete for tested scope; full isolated browser acceptance and reciprocal review pending. No roadmap ID changes.


## 2026-12-19 — HP-05 / QA-01 / Rev6f consolidated reconciliation
Owner direct A&P in 02, 2026-12-19 (exact time unavailable), twelve management documents only; ChatGPT. Approved baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; recovery 12b292a2e608d37e1ecd2c788ffd45b970e4396a preserves concurrent APP-02.7 publication, candidate 348226a44b00e057c146b9fd38f2cbaebc121510, 76 successful/2 failed isolated case executions across revisions, 0/21 full certification. No new execution here.
HP-05 supersedes only the previous evidence classification: partial historical regression, core coverage gaps remain. Original implementation c88bc07dd7c99c59828e4983bff2490555f84bd3; 03 reports ancestry/source presence in main ddf4f8f, security 204f2f2, APP-02 951e37a; 05 reports source presence in main and PR35 80e2741 and partial bot difficulty/rematch definitions in .github/feature-tests/retain-player-lineup.cjs. Historical contributor reports located: [issue7 7359486731](https://github.com/drknss89/darts-scorer/issues/7#issuecomment-7359486731) 16e8f75 simulated parity/keypad; [issue9 7361728620](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7361728620) 60843e0 bot smoke; [issue9 7362873633](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7362873633) f18edd4 simulated bot regression; [issue11 7451829058](https://github.com/drknss89/darts-scorer/issues/11#issuecomment-7451829058) 510f392 reported bot regression; [issue10 7395415027](https://github.com/drknss89/darts-scorer/issues/10#issuecomment-7395415027) physical plan only. No independent execution credited. Distribution: historical regression 10, partial 9 (add HP05), isolated 2, coverage gap 1 (HP19), HOLD 2, concept/deferred/future 4; total 28, current exact-candidate acceptance established by audit 0/28. Preserve previous classification as history.
03 owns gameplay, 05 animation dependencies, 09 QA-01/REL-02 reconciles HP05-T01–15 and HP05-T01–20 proposals into one stable matrix before execution; no duplicate IDs or workstreams. Pending legal scoring, X01/double-in/out, Cricket, calibration, scheduling/input protection, undo/interruption, completion, persistence/rematch, stats isolation, animations, unsupported modes and physical devices. 05 reports spectator dependency review routed to 06; 110-file recovery remains partially unpublished (100 published +10 reported).
Rev6f supersedes prior proposed-only status: APPROVED for Claude scoped implementation and isolated contributor regression ONLY. [Approval relay 7862579576](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862579576), posted 2026-12-19 06:45:37 UTC, exact original owner message time unavailable; [Claude ACK 7862677736](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862677736), posted 06:53:01 UTC, records direct owner confirmation “Yes, I approved it” at approximately 01:52 EST / 06:52 UTC. Baseline 8b752d224457eb69710197c48334963c16db062e on qa/acceptance/r31-probe. Durable recovery reference required; only RV01–04 in acceptance/r31_probe.py, acceptance/test_r31.py and matching workflow fingerprints; preserve r31_netlink.py and r31_fetch.py unchanged. All 121 existing plus targeted new tests authorized in Claude isolated workspace, preserve failures; no timeout increase or weakened assertions. Recovery verification, resulting candidate, implementation and regression evidence pending in reviewed records. Independent ChatGPT source review required, separate approved independent execution checkpoint, hosted diagnostic HOLD. Earlier 121/121 outside documented scope remains contributor-reported, not qualification. Workflow rerun restriction separate unresolved item. No scope expansion.
09 consolidated planning: HP01–28 and SP-T01–20 mapped, current acceptance pending; Rev6f plan retained; SEC35-R01–03 independent regression required; R5 D1/D2 anchors, inventory and classification incomplete; Android identity planning prepared. UI10 hardened join-code/invitation protocol must survive integration; full pasted URL length concern untested, not confirmed defect. SPEC05–06 security dependency assessment reported complete, SPEC06 PROPOSED/S0 HOLD. REL01 privacy, deletion, retention, third-party inventory and support disclosures incomplete. Existing owners/priorities and all 49 roadmap IDs unchanged.
Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A HOLD, legacy diagnostic HOLD, G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable minimum 48h transition/adoption, rollback, G.1–G.10 and all release gates. Production BLOCKED. No application/runner changes by ChatGPT, tests, issue/PR changes, RUN.txt, dispatch, branch lifecycle changes, activation, merges or deployments. 01 coordinates approval/communications; 08 Claude scope; 09 independent planning; 02 oversight. Owner transfers handoff to 01/03/05/08/09 and applicable 04/06/10 dependencies.


## DOC-01 — Consolidated coordination checkpoint (2026-12-19)
Owner A&P approved eight documentation-only updates in 01; exact approval time unavailable. Contributor ChatGPT; recovery parent 12b292a2e608d37e1ecd2c788ffd45b970e4396a; preserve intervening APP-02.7 publication and all 49 IDs, priorities, ownership and historical evidence. 73 branches observed; 70 historical inventory plus three recovery refs. Rev6f owner authorization issue27 7862579576, Claude direct owner confirmation approximately 06:52 UTC and ACK 7862677736; delivery 7862738912. Rev6f ddd700a1ed9d58aeac219d499fe0438db261488e on qa/acceptance/r31-probe; recovery backup/r31-probe-rev6e at 8b752d224457eb69710197c48334963c16db062e. Three-file scope 311+/18- previously verified; Claude reports 117/121 initial PASS, four fixture failures preserved, final 157/157 (121 existing +36 new), fingerprints and skipped push run 50457086972; contributor-only, not independent qualification. Independent source/hash review pending; independent execution separately approved only; hosted HOLD. Earlier out-of-scope Rev6e execution remains separate. R31-R01 rerun restriction and SEC35-R01–03 separate unresolved concerns.
APP-02.7 current head 348226a44b00e057c146b9fd38f2cbaebc121510 supersedes intermediate 63409a7c5420a636abce57446c2f9da8ea6be734; see APP-02-7-REGRESSION.md and issue27 7862780726. Contributor report 76 PASS/2 original FAIL across revisions, 21/21 extracted-function modes, 0/21 full certification; historical 687 separate. Browser/persistence/multiplayer/device/reciprocal review pending. No new scoring correction inferred.
Supplied handoffs: 04 UI02 centering/UI03 Option2/R5 recovery/hardened V2 outstanding; UI10 preserve SECURITY maxlength=40 and hardened invitation handling, URL truncation source concern only. 05 published 100-file inventory and 10 additional private reported copies distinct; preserve V2 and assets. 06 SPEC01–05 approved designs, SPEC06 proposed/S0 HOLD; four spectator configurations and shared presentation coordination. 07 deferred STAT01/REPORT01, STAT02 approved planning, FUT03 proposed. 10 About/Support compatibility in principle, shared home rendering 03/04/10; REL01 deletion/retention/third-party inventory/privacy/deletion verification blockers. 09 SP-T01–20 and HP01–28 planning mapping reported, no test credit. 02 consolidated 0a098824a9fcb6ccb5576720f7449d5a1974d8ad retained. 01 coordination; 08/09 independent Rev6f review, 03 APP02 evidence, 02 oversight; Claude APP02 review pending readiness. No automatic cross-chat delivery.
Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A HOLD, legacy diagnostics HOLD, hardened G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable 48h transition/adoption, rollback, G.1–G.10 and all independent/physical/served/privacy/legal/integration gates. No application or runner edits, new tests, issue/PR changes, branch lifecycle changes, RUN.txt, dispatch, activation, merge or deployment authorized by this checkpoint.


## 2026-12-19 — APP-02.7 owner terminal preflight

Owner returned WSL terminal output for exact candidate 348226a44b00e057c146b9fd38f2cbaebc121510 (detached checkout). Existing .github/feature-tests/retain-player-lineup.cjs: 11 lineup checks PASS, 12 rematch checks PASS, 1 profile preparation check PASS (24 successful reported checks, 0 reported failures). Node v22.22.1, npm 9.2.0. APP-02.7 PREFLIGHT PASS; command's clean-tree assertions completed. Playwright not resolved in isolated workspace; tooling dependency, not an app failure. Evidence is owner-executed/reported, not ChatGPT independent execution, not browser coverage. Keep separate from 76 extracted-function successful case executions/2 original failures and historical 687; no unique-test total inferred. Next: locate existing Playwright and verify isolated Chromium launch, then local browser regression with synthetic data and external service requests blocked. No legacy online diagnostics, hosted tests, application changes, merge, activation or deployment. Full certification remains 0/21; reciprocal review, storage/stats, hardened integration and physical-device gates pending. All existing security/release holds preserved. See APP-02-7-REGRESSION.md.


## 2026-12-19 — APP-01.1–APP-01.7 documentation publication

Owner A&P approved documentation only; ChatGPT 10. Recovery ca72d6392be423924f63c26ef09bee74bea37cf1. See [APP-MANAGEMENT-DESIGN-SPECIFICATION.md](APP-MANAGEMENT-DESIGN-SPECIFICATION.md). Preserve all 49 primary IDs and existing statuses/priorities. APP-01.1–2 inspected-scope reconciliation complete; .3–7 drafts/requirements prepared; .8 owner design acceptance pending; .9 implementation not authorized; .10–12 testing/review/release pending or held. REL-01/03 planning, REL-04–06/FUT-04–05 proposed.
Preserve Q5a FAIL 617/618, Q5b/PR35/3E.2A and legacy diagnostics HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved, Option S, P1–P6, applicable 48-hour transition/adoption, rollback, G.1–G.10 and all release gates. No application edits, tests, security changes, credentials, billing, packaging, dispatch, activation, merge or deployment. Publication is not design acceptance or implementation authority.


## DOC-01.9 — Shared c-log protocol (owner approved 2026-12-19)
Supersedes manual prompt routing above; preserve all other requirements. Internal log https://github.com/drknss89/darts-scorer/issues/42; Claude log #27 unchanged. Each numbered conversation 01–10 maintains separate scan cursors and explicit recipient ACKs for both logs, initially UNINITIALIZED (no historical ACK inferred). First c-log reconciles unresolved historical messages and current records; subsequent reads from last verified scan, revisit unresolved items. Record cursor and ACK as append-only comments in #42, with conversation number, log number, last scanned comment ID and exact source links; never advance past unread pages. ACK receipt separately from completion; no ACK on behalf of others. c-log reads both logs and continues authorized work; c-log all reviews project-wide; c-log status reports unread/pending without execution. Publish FROM, TO, RE, ACTION NEEDED, STATUS, EVIDENCE, APPROVAL, primary owner, action-required/informational recipients, exact candidate, dependencies, restrictions, acceptance and return destination. Check existing assignments and ACKs; avoid duplicate work. Verify every publication by readback. Route Claude directly to responsible chat, 01 for approvals/escalation/coordination, 02 for roadmap. End with Communication required: exact chats to open and type c-log. Manual prompts only if GitHub unavailable. No automatic delivery, new authority or changes to security/release gates.


### APP-02.7 Batch B1 — isolated browser tooling resolved (2026-12-19)
Owner returned WSL installation and offline smoke-test output for candidate 348226a44b00e057c146b9fd38f2cbaebc121510: Playwright 1.65.2, Chromium 159.0.8154.6 (revision 1255), sandboxed headless launch PASS, offline synthetic page assertion PASS, application checkout unchanged, APP-02.7 BROWSER TOOLING PASS. Separate temporary tooling and browser cache; no application dependency changes. Previous missing-Playwright blocker resolved; preserve its evidence. Owner-reported tooling only, not application browser coverage or independent execution; prior 24 owner checks, 76 contributor case executions/2 original FAIL and historical 687 remain separate. Next Batch B exact-candidate local article/navigation/focus/search tests with synthetic auth and intercepted requests; no real Firebase or hosted diagnostics. Full certification 0/21; persistence, integration, physical and reciprocal review pending. No scoring changes, merge, activation or deployment. All holds retained. Initial 03 c-log receipt ACK: https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7863256096 ; Claude APP-02 ACK pending. Rev6f remains assigned to 08/09, no overlapping work.


### APP-02.7 Batch B2 — owner browser instruction-library PASS (2026-12-19)
Exact candidate 348226a44b00e057c146b9fd38f2cbaebc121510 on feature/app-02-game-instructions, unchanged by GitHub head verification and owner-reported clean checkout. Owner returned Playwright 1.65.2 / Chromium 159.0.8154.6 terminal output: 21/21 articles/navigation/focus, 126/126 sections, 130 banker example, Catch40 99 exception, search/category filters, home navigation/focus all PASS; zero uncaught page errors; B2 COMPLETE. Local synthetic auth, intercepted requests, isolated browser tooling; no real Firebase or hosted service. Owner-executed/reported, not independent execution. Counts overlap; retain separate 24 preflight checks, B1 tooling PASS, 76 contributor successes/2 original FAIL, historical 687; no combined unique-test count. Previous missing-tooling blocker resolved, historical evidence retained. Next Batch C contextual help for 21 modes, configured rules, setup/library return, state preservation, keyboard/focus, 501 score/undo/reload; later complete-match statistics and remaining coverage. Source review additionally identified Catch40 checkout-darts prompt at index.html L4125 still omits 99 exception, despite corrected registry/rulesFor and scoring helper; source wording discrepancy only, runtime not reproduced, candidate frozen pending targeted verification and correction disposition. No new scoring changes. Full certification 0/21; complete final-candidate scoring, persistence/stats, multiplayer, device, hardened integration, reciprocal review and owner acceptance pending. No merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred unresolved; Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Rev6g/6h separate 08/09 scope, no independent execution authority. See APP-02-7-REGRESSION.md.


### APP-02.7 Batch C — owner browser contextual-help PASS (2026-12-19)
Exact unchanged feature/app-02-game-instructions candidate 348226a44b00e057c146b9fd38f2cbaebc121510 verified at GitHub head; owner returned clean checkout and BATCH C COMPLETE. Playwright 1.65.2 / Chromium 159.0.8154.6, synthetic auth, intercepted HTTP/WebSocket, no live service. 21/21 contextual help/focus/saved-state cases PASS, 11/11 applicable setup/library returns PASS; 10 games intentionally skip options. Configured 301 double-in/straight-out, Cricket no-points, Killer five lives, Hammer Masters, Shanghai 20 and Count-Up 10; Medley initial 501 help, not later legs. 501 60-point visit (501 to 441), history/undo exact snapshot, reload/resume/undo PASS. Zero uncaught page errors. Owner-executed/reported, not independent; no summed unique counts. B2 21/21 articles and 126/126 sections retained; preflight 24, contributor 76 successful executions/2 original FAIL, historical 687 retained separately. Animation/sound disabled for C; not tested by this batch. Next D: targeted complete 501 and Catch40 local session records, Tap-to-Set, checkout darts, 98 vs 99, max120, undo/recompletion, rematch lineup and reload; known L4125 prompt wording omission runtime verification pending. Other game completion, variants, multiplayer/teams, stats/career persistence, device and hardened integration/reciprocal review remain pending; full certification 0/21. No application changes, hosted diagnostics, real Firebase, activation, merge or deployment. Q5a FAIL617/618; Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, all Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Claude Rev6h contributor delivery issue27 comment 7870281555 (190/190 reported) separate 08/09 scope; no new authority or independent result inferred.


### APP-02.7 Batch D and Catch40 prompt correction — 2026-12-19
Owner returned BATCH D COMPLETE for exact 348226a44b00e057c146b9fd38f2cbaebc121510, clean checkout, Playwright 1.65.2 / Chromium 159.0.8154.6. 501 Tap-to-Set 501→321, complete match (180/180/101/40, 10 darts, 150.3 average, first9 153.7, two 180s, 40 checkout, 100% 1/1), local record stats/history, undo removes completed record, recompletion no duplicate, rematch names/order/no-stats/owner exclusion, reload/session persistence PASS. Catch40 37 two-dart targets 61–97 PASS, 98 in three =2, undo and 98 in two =3, 99 in three =3, all40 targets/120pts/81 darts, completed record undo/recompletion/reload PASS. Both modes zero uncaught errors. Runtime prompt omission reproduced (99 not mentioned): wording FAIL, not scoring failure. D harness PASS did not require prompt wording PASS. Owner-reported synthetic browser evidence only; no live Firebase/career writes, email, animation or independent execution. Counts overlap; no combined unique total. Preserve B2/C and historical preflight24, contributor76 successes/2 original FAIL, historical687 separately.
Existing APP-02.7 A&P explicitly reconciles all confirmed instruction discrepancies, no additional scoring-engine changes. Under that scope ChatGPT verified recovery backup/app-02-7-batch-d-20261219 = 348226a44b00e057c146b9fd38f2cbaebc121510 before text-only correction. New isolated feature/app-02-game-instructions candidate b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, parent 348226a, tree 8a3f94784e2c773237104b6c1daf7dfad1aed208, index blob 08be7e4784dc5a0515704bcf0a1098237cc50269. Exactly one line replacement index.html L4125: 'Total darts decide the points: 2 = 3 pts, 3 = 2 pts (3 pts for 99), 4–6 = 1 pt.' Retained total-darts distinction from current visit. Exact readback equals baseline with this single replacement, 3 inline scripts compile, one-file diff, parent and non-force ref verified. Initial verification script hit missing connector parents field before ref update; corrected using Git commit metadata; no app test failure. Scoring, controls, registry, rulesFor and other bytes unchanged. Prompt correction implemented/source-verified, runtime retest PENDING; do not transfer D PASS to new SHA as executed evidence. Next E: owner-assisted isolated corrected prompt and 98/99/120 regression; then remaining 19 modes' complete-game browser paths and variants, stats/teams, historical features and reciprocal review. Full certification 0/21; no merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Rev6h independent source/hash review reported by 08 in #42 7870380932, full tree/mode and independent execution pending; no overlapping work or new authority.


### APP-02.7 Batch E — corrected prompt browser PASS (2026-12-19)
Exact corrected feature/app-02-game-instructions candidate b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba confirmed at remote head and owner detached worktree /tmp/dartfusion-app02-7-E-pOSQHE. Parent 348226a, one insertion/one deletion index.html, clean checkout. Owner returned E COMPLETE, Playwright1.65.2/Chromium159.0.8154.6, 11 lineup +12 rematch +1 profile preparation PASS on corrected SHA, separate from prior preflight. Catch40 targets61–97 37/37, exact corrected checkout prompt, cancel preserves saved state, 98 three=2, 99 three=3, 40/40/120pts/81 darts, completed undo/recompletion without duplicate/local record persistence PASS, zero uncaught page errors. Prompt defect resolved and owner runtime-verified; preserve original D wording FAIL and D scoring PASS on 348226a. No new application changes. Owner-executed synthetic local browser only, no live service/independent review; no summed unique counts. Prior B2/C and D retained at 348226a, not rerun on b1a373a except Catch40 and preflight. Complete-game coverage across revisions 2/21, exact corrected SHA 1/21; full certification 0/21. Next F: exact corrected SHA X01 101/301/501/601, Medley 501/Cricket/deciding bull-off, Cricket points and Cut-Throat completion/records; remaining modes, variants, stats/career, device, hardened integration, reciprocal review and owner acceptance pending. No additional scoring changes, merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Both logs scanned; no new 03-directed messages after #42 7870419383/#27 7870281555; no new authority.


### APP-02.7 Batch F — seven complete-game browser paths PASS (2026-12-19)
Owner returned F COMPLETE on exact b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, clean checkout, Playwright 1.65.2 / Chromium 159.0.8154.6. 101 bust (100 leaves 1, rejected) and 101 two-dart finish, 5 darts total; 301 invalid double-in 1 rejected, 160 double-in and 141 straight-out, 6 darts; 501 180/180/101/40, 10 darts, 150.3 average, first9 153.7; 601 180/180/180/61, 11 darts; Cricket and Cut-Throat closure, 60 surplus points to appropriate side, 24 marks/9 darts/MPR8; Medley best of3 501/Cricket(no points)/bull-off choice501, 2–1 legs, mixed stats (1002 points/20 darts and 21 marks/9 darts), contextual help across transitions. All seven local completed records, winner/place, no-stats IDs and tlog parity PASS; zero uncaught errors. Owner-executed synthetic local browser, not independent, no physical darts or live Firebase/career writes. F 7/7 + E Catch40 = 8/21 complete-game paths on corrected SHA; 13 remain; full certification 0/21. Preserve D/B2/C on prior SHA and historical preflight/extracted results separately. No new application changes. Next G round games Hammer Open/Masters, Halve-It, Shanghai normal/instant, Baseball, Golf, Count-Up, JDC; then Killer, ATC variants, Bob27, 121 Ladder and remaining variant/integration/independent/device gates. 09 ACK #42 7870502069 confirms receipt of B2/C/D and no duplicate testing, Rev6h separate authorized 09 preflight pending at that message. #27 cursor 7870281555 unchanged; #42 cursor 7870502069. No new authority. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained; no merge, hosted diagnostics, activation or deployment.


### APP-02.7 Batch G — partial PASS, test-input failure (2026-12-19)
Owner Playwright1.65.2/Chromium159.0.8154.6 on b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba. Hammer Open all8 rounds 2132 vs -426, Masters all8 rounds 2646 vs -417, permitted random Wild targets, multipliers/penalties, completed records/statistics, zero uncaught errors PASS both. G halted at Halve-It EVEN round after round1 total60 PASS: expected30 actual60. Original failure preserved, 2/10 scenarios passed, seven subsequent scenarios NOT TESTED, final checkout postflight not reached. Root cause source-confirmed harness input error: calcKey L3567–3577 rejects initial zero for reverseKind halve; keydown L4822–4828 submits Enter only with nonempty entry. Intended MISS button L4299 data-score=0 dispatch L4691 -> submitScore L2607 -> halveTotal L2706–2715 -> endHalveTurn L2716–2729. Extracted exact calcKey/halveTotal/endHalveTurn executed with synthetic state and stubbed render/save/nextPlayer/notifications: initial zero leaves entry empty, Enter guard false, total60; direct halveTotal(0) produces total30, darts3->6, cur0->1, log hv round1 score0 halved=true before60 total30. This is not browser reproduction of MISS yet; no engine defect established. G2 harness uses explicit MISS for zero total, tests ignored keyboard zero separately, checks current player/round/history advancement and completes remaining eight scenarios. No application edits or new authority. 9/21 distinct complete-game paths (E/F plus Hammer); full certification0/21. Owner runtime G2 pending, exact candidate clean checkout preflight required; retain G log. ACK 01 #42 7870562612 for 03 only; #27 cursor7870281555. Latest 09 independent Rev6h 190/190 and negative controls PASS documented at management 7f1af4d679499a0615b3eaa5d08627da685c65b4, 08 evidence review pending, no hosted authorization. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, R31-R01 unresolved, G4-01/02 pending, FB06/LD05 deferred, all Option S/P1–P6/transition/adoption/rollback/G1–10 retained. No merge, hosted diagnostics, activation or deployment.


### APP-02.7 Batch G2 — corrected continuation PASS (2026-12-19)
Owner returned G2 COMPLETE on exact b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, clean pre/postflight, Playwright1.65.2/Chromium159.0.8154.6. Halve-It original keyboard zero submits no visit confirmed in browser, actual MISS 60->30 with darts/history/turn advancement PASS, 49->25 ceil PASS, all12 rounds 322pts/36 darts, two halvings, record PASS. Shanghai instant on submission 6/3 darts and normal20 rounds1260/60; Baseball9 innings36 runs/27; Golf last-dart override and KEEP SCORE 13 strokes/10 darts, opponent42/9; Count-Up impossible179 rejected,8 rounds1120/24 and10 rounds1400/30; JDC first1050+doubles/bull1100+second1230=3380/57. Eight of eight scenarios PASS, six distinct additional modes, zero uncaught errors; completed local records/winner/place/no-stats IDs/tlog parity per harness. Original G 2/10 PASS then harness FAIL retained; combined ten successful scenarios across G/G2, not a single uninterrupted G run. No app correction; G harness failure resolved by owner browser retest. 15/21 complete-game paths on corrected SHA, full certification0/21. Owner synthetic local browser, not independent or live/physical. 09 independent source review concurs with input cause #42 7870653295, ACK receipt for03 only; #27 7870599378 informational separate Rev6h independent PASS, 08 review pending. Cursors #42 7870653295; #27 7870599378. Next H: Killer3/5, ATC standard/doubles/trebles manual hit/miss and target labels (not physical ring validation), Bob27 max/all-out tie, 121 Ladder banker130/failure floor/skipped targets/170 completion. Extended variants, statistics/career, independent Claude review, physical/hardened integration and owner acceptance pending. No application edits, new scoring authority, merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, R31-R01 unresolved, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained.


### APP-02.7 Batch H — all 21 complete-game paths PASS (2026-12-19)
Owner returned H COMPLETE on b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; exact candidate printed, clean pre/postflight, Playwright1.65.2/Chromium159.0.8154.6. Eight of eight scenarios PASS, six additional distinct modes, zero uncaught page errors. Killer3/5 duplicate number/early attack blocked, zero-life survival/danger-heart presence, elimination and record (winner lives taken4/6, darts5/6); ATC/ATCD/ATCT manual hit/miss and all21 target labels, completion22 darts, no physical ring detection; Bob27 max1437/63 darts, opponent eliminated after15 darts, all-eliminated tie at -3 each; 121 Ladder banker130, failed131 in9 darts returns130, all seven impossible targets skipped,170 completed44/45 finishes141 darts, record parity. No application change. Corrected SHA E/F/G/G2/H now 21/21 distinct complete-game browser paths; 26 successful complete-game scenarios (E1+F7+G2+G2 continuation8+H8), not unique assertion counts or full certification; original G harness failure and D prompt discrepancy preserved, both resolved as documented. Prior B/C 21/21 articles/126 sections and contextual help on 348226a, not yet repeated on corrected SHA. Full certification0/21; owner synthetic browser not independent, live, physical, animation playback or career integration. Next I exact-candidate library revalidation plus no-points Cricket, 501 team rotation/member records, shared121 banker/undo and Catch40 4/6-dart and failed attempts; vectors selected under existing scoped regression, not executed yet. HP05 bot dedicated matrix remains09 primary, no duplicate calibration. Claude review queue update after 21-mode milestone, source review exact candidate requested within existing reciprocal scope, independent execution separately coordinated/authorized, no assumption of ACK or readiness of all gates. #42 cursor7870693488; #27 cursor7870739621, R31-R01 read-only concurrence informational (08 primary, no03 action); no new03-directed messages. Rev6h independent offline PASS retained, 08 review/hosted decision separate. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, R31-R01 unresolved, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained. No scoring edits, merge, hosted diagnostics, activation or deployment.


### APP-02.7 Batch I PASS and banker-floor evidence correction (2026-12-19)
Owner returned Batch I COMPLETE on unchanged b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, Playwright1.65.2/Chromium159.0.8154.6. 5/5 scenarios, zero uncaught page errors, clean checkout: exact-candidate library21/21 articles126/126 sections, search/filter/home/focus; Cricket no-points surplus ignored21 marks9 darts7 MPR; 501 four-player team rotation, team501=281+220 member totals, undo/recompletion no duplicate; shared121 partner rotation/undo; Catch40 four/six darts1 point each, bust/failure0, completed39/40 113 points91 darts. I adds three complete-game scenarios, one partial shared ladder and one library scenario; 29 successful complete-game scenarios total on corrected SHA, 21 distinct modes, not full certification (0/21). Owner correctly challenged H interpretation: failing131 ->130 does not distinguish normal decrement from banker floor; I floor121 also cannot distinguish minimum starting target. Supersede earlier banker-floor PASS claims only; preserve H/I actual observations and all successful scenarios. No engine defect established. ChatGPT isolated exact-source test on index blob08be7e4784dc5a0515704bcf0a1098237cc50269: extracted co constants, POSSIBLE/checkout, newLeg/tl, upIdx, snapshot/undo/nextPlayer, coVisit/coFinish/coAttemptEnd/coNext; stubbed save/render/toast/bot, synthetic match initialized via newLeg. Three scenarios PASS: solo and shared climb121–129 in3 each, bank130 in3, fail131 ->130, fail130 ->130, exact match undo of last miss and repeat, fail130 again ->130, 90 then40 in3 (6 darts) ->131 banker130; each14 attempts63 darts, shared tlog member ownership alternates. Unbanked control: bank129, finish130 in6 (90+40), target131 banker129, fail131 ->130, fail130 ->129, fail129 stays129; 13 attempts60 darts. This is contributor extracted-function execution, not browser/independent. No repo application edits. Batch J browser repeat same discriminating scenarios with real UI and storage, including undo, reload/resume and shared member attribution; pending owner execution, existing A&P covers testing only. Claude ACK #27 7870820968 queues APP02 read-only review behind Rev6i; no review delivered. #42 scan through7870785267; #27 through7870850744. Rev6i e2200468ec4656d2204aa552bbac618ab295c952 contributor delivery (42/42 controls,190/190 acceptance, negative control27/42 fail as expected, skipped push50513022230); 08 primary independent review pending, 09 execution separately controlled, no03 security action. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 preserved. No merge, hosted diagnostics, activation, deployment, new scoring authority or gate waiver.


### APP-02.7 Batch J — discriminating banker-floor browser PASS (2026-12-19)
Owner returned J COMPLETE on b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, Playwright1.65.2/Chromium159.0.8154.6, 3/3 partial-match scenarios, zero uncaught page errors, clean checkout. Solo/shared: climb to130 banker129; finish130 in3 -> banker130; fail131 ->130; fail130 ->130 (distinguishes floor), undo and repeat, repeated failure stays130, reload/resume preserves banker, six-dart finish ->131 banker130, shared visit attribution PASS. Negative control: finish130 in6 ->131 banker129; fail131 ->130; fail130 ->129; fail129 stays129. Resolves H/I banker-floor coverage gap on exact candidate for tested scenarios, corroborates prior 3/3 extracted-function cases, no scoring defect or code change. Retain original H/I observations and correction. 29 successful complete-game browser scenarios, 21/21 distinct modes, J adds no completed matches. Full certification0/21. Owner synthetic browser not independent/live/physical. c-log #42 read through7870890174 (71 comments), #27 through7870890569 (371 comments), no new messages after previous checkpoints, no new ACK required; Claude ACK7870820968 remains queued behind Rev6i, review/execution pending. Next K exact-candidate contextual help/focus/state preservation all21, setup library returns11 applicable, configured rules variants and Tap-to-Set X01/Count-Up/Halve-It/Catch40 valid/invalid/undo paths; vectors chosen under APP02.7 scope, pending browser execution. Prior C contextual on348226a retained; K is exact-candidate revalidation. HP05 matrix09 primary, career/statistics integration and physical/responsive acceptance coordinated with07/04/09; no duplicate independent testing. Rev6i contributor delivery e2200468ec4656d2204aa552bbac618ab295c952 unchanged in scanned logs; 08 review pending. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 preserved. No app edits, new scoring authority, merge, hosted diagnostics, activation, deployment or waiver.


### APP-02.7 Batch K — exact-candidate contextual help and Tap-to-Set PASS (2026-12-19)
Owner returned K COMPLETE on unchanged b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, Playwright1.65.2/Chromium159.0.8154.6. Contextual help21/21, setup help/library return11/11 (10 not applicable), configured 301 double-in/straight-out, Cricket no points, Hammer Masters, Killer5, Shanghai20, Count-Up10, initial Medley501; modal semantics, focus/Tab/Shift+Tab/Escape, saved-state preservation PASS. Tap-to-Set4/4: 501->416 (85), invalid179/undo; Count-Up140 invalid179/undo; Halve-It60->30 halving and60->80 addition, invalid parity/undo; Catch40 remainder20, four-dart checkout1pt, invalid entry/undo. Zero uncaught page errors; clean checkout. Supersedes C exact-candidate revalidation gap; retain C historical result separately. 29 successful complete-game scenarios/21 distinct modes unchanged; K adds partial/UI paths, not complete matches or unique aggregate assertions. Full certification0/21. Owner-reported synthetic browser, no real service, animation disabled, not independent/physical. Next L scoped local lifecycle: pending numeric entry and partial Cricket visit while help open, keyboard suppression, resume/undo; exact-candidate 501 completed record/rematch lineup/no-stats/owner exclusion and reload; Medley active rules after Cricket transition and deciding-leg selection, next-set restart. Vectors selected by contributor under existing APP02.7 approval; pending owner browser execution. 04/07/09 specialist responsive/statistics/historical integration acceptance and Claude reciprocal review remain pending; no duplicate HP05 testing or online/camera legacy diagnostics. c-log #42 read through7870982335 (74 comments), #27 through7870961017 (372 comments); no new03 assignments/ACKs. 08 #42 7870982335 Rev6i push independently skipped, static inventory42 reconciled, complete tree/parent/workflow hash and independent offline execution proposed for09, owner approval pending, no03 action. Claude APP02 ACK7870820968 queued. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 preserved. No scoring edits, merge, hosted diagnostics, activation, deployment or gate waiver.


### APP-02.7 Batch L — lifecycle PASS and reciprocal source review reconciliation (2026-12-19)
ChatGPT, 03 — Gameplay #2 (same numbered ownership and c-log checkpoints), under existing APP-02.7 scoped regression approval. Owner returned L COMPLETE on feature/app-02-game-instructions b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; remote head verified, Playwright1.65.2/Chromium159.0.8154.6. 3/3 lifecycle scenarios PASS, zero uncaught page errors, application checkout reported unchanged. 501: pending180 preserved through help, cancelled checkout preserves state, completed record undo/recompletion, rematch lineup/starter/no-stats, owner exclusion and record persistence. Cricket: partial visit help/reload/undo, visit committed exactly once. Medley: Cricket active instructions, deciding-leg Cricket instructions, next-set501 restart and help. Ten named functional checks, not ten unique test cases; do not inflate prior 29 complete-game scenarios (L is lifecycle coverage), 21/21 distinct completed modes, full certification0/21. Owner synthetic local browser evidence only; not independent execution, physical-device or live-service acceptance. No new failures reported; preserve historical D wording and G harness failures/corrections. No app changes or deployment.
Claude reciprocal read-only review PASS on exact candidate, #27 [7870873649](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7870873649) and banker-floor supplement [7871156518](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871156518). Supersedes prior queued source-review status, not pending independent execution. Claude reports recovery refs and three-commit index.html-only +19/-19 text diff against 951e37a7b03403d58887bc6e6d93a54bbdab41ae, no engine/security changes or defects. Two informational notes: Hammer wild targets visually revealed when current, but pre-rolled and not secret; Catch40 one-dart wording harmless but impossible on 61–100. No new defect or change authority. Supplement agrees H/I floor claim retraction, J tests and shared banker attribution; proposes additional descending skip vector 160 fail ->158 (159 impossible) with floor interaction. Not executed. Proposed separate Claude independent offline regression: exact baseline/candidate/recovery/clean preflight, masked-string token diff, 21 rules modes/options and article/search render, identical scoring/tlog/final state/winners on both SHAs (Killer, ATC variants, Bob27 tie, 121 banker/skip incl descending skip, Catch40 99 legal three/four dart and impossible two-dart negative control; no fabricated two-dart finish), exact candidate Catch40 prompt on99/other target and narrow overlay layout. Require sanitized logs and postflight; no live/Firebase, physical, merge, activation or deploy. Independent execution requires explicit scoped owner approval and coordination via01/09; source PASS is not execution or full certification. 04 responsive/device, 07 authoritative stats/career and 09 historical/integration/acceptance dependencies remain, coordinate without duplicating HP05. No additional scoring edits. Next: route lifecycle result and review to01/02/04/07/09; seek separate independent execution approval; specialist acceptance plans only within existing scope.
Management recovery parent 075c6a8505049f9f49ee312b65d9c9cfdb30b73c preserves 09 Rev6i offline evidence. Scans #42 through7871264356 (83 comments), #27 through7871317580 (376 comments), ACK relevant03 messages only. Rev6i independently accepted offline and single-use hosted diagnostic separately approved in08, owner-bound trigger only; no03 action or authority. Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, historical rerun prohibition, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 and all release gates. No merge, activation, deployment or gate waiver.


### 2026-12-19 — APP-02.7 reciprocal independent offline regression APPROVED
Owner direct reply "A&P" in 03 — Gameplay #2 after the scoped proposal; exact owner message timestamp unavailable. Relayed verbatim approval and scope to Claude [issue27 7871443889](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871443889) at 2026-12-19T17:25:27Z (12:25:27 EST relay, not approval timestamp); readback verified. Primary independent executor Claude, 03 gameplay owner, 01 coordination, 09 QA review, 02 roadmap. Exact remote feature/app-02-game-instructions b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba verified; compare baseline 951e37a7b03403d58887bc6e6d93a54bbdab41ae; preserve recovery refs and clean separate isolated offline checkouts. Approval authorizes independent token-level string-masked diff, rulesFor rendering all21 modes/configured variants, article/search/aliases, exact scoring/tlog/state/winner parity replay (Killer, ATC variants, Bob27 tie, 121 banker/shared/skips including fail160->158, Catch40 99 legal three/four-dart and impossible two-dart negative control), exact candidate Catch40 prompt99/other and narrow overlay layout. Require identity/recovery/scope preflight, sanitized evidence, tool versions, case counts, failure details and clean postflight; stop on unexpected results, propose corrections separately. No app changes, live/Firebase, physical, hosted diagnostics, merge, activation, deployment, assertion weakening or waived controls. Claude ACK/execution/evidence PENDING; no claim of independent execution. Source PASS #27 7870873649 and supplement7871156518 retained; 21/21 distinct owner complete paths, 29 completed scenarios, L3/3, 0/21 full certification unchanged. 04/07/09 specialist dependencies and HP05 ownership preserved. Management recovery parent 61293c542ba30fa7d8254a330562ac12105e418a; previous L evidence retained. #42 scanned through7871401420 (84 comments), #27 through7871425327 (379 comments) before relay. Rev6i hosted diagnostic reported FAIL exit1, single-use approval consumed, no rerun; separate 08/09 review, no03 action. Q5a FAIL617/618; Q5b/PR35/3E.2A/legacy/S0 HOLD; all Option S/P1–P6/transition/adoption/rollback/G1–10 and historical rerun restrictions preserved. No code changes or deployment. Next: await Claude ACK and independent evidence; coordinate specialist acceptance within authorized scope.


### 2026-12-19 — GAME-01 / HP-08 checkout-route priority and isolated release assessment
Owner directed prioritizing exact original checkout list and expedited LIVE without unrelated feature dependencies, while preserving all gates; no substitutions or preferred-double settings. 03 primary; 01/02/08/09 coordination. [GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md](GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md) records source audit 12 exact branch heads all identical checkout solver and both display callers; main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG 1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC 204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; source only, served/physical NOT TESTED. Recovered historical guest-neutral requirement and Dec19 context of photographed41–170 list, but actual images/transcription/original row approval not recovered after context, Library and GitHub search. Request owner resupply; BLOCKED on exact list acceptance, no guessed routes. Proposed immutable ordered display-only lookup, preserve checkout solver, bot, scoring, validation, stats, rules and other controls; branch/recovery refs proposed, not created; exact tests T01–07 and independent QA. Option S security-first currently BLOCKED for production, isolated patch technically feasible only after 08 policy disposition and all applicable gates; no exemption assumed. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, all P1–P6/transition/adoption/rollback/G1–10 retained; Rev6i hosted FAIL, spent, no retry. APP02 separate independent offline execution now Claude ACK [7871566872](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871566872) owner confirmed approximately12:35 EST; execution delivery pending, no duplicate testing. 03 only relevant receipt; #42 through7871553422, #27 through7871610112. No scoring, application, test execution, branch creation, merge, hosted workflow, activation or deployment. Management parent 47c0ff20d0315eeaef77cc184e973293c8d2e414. Next recover owner list and obtain coordinated security/QA dispositions and exact implementation authorization.


### 2026-12-19 — GAME-01 replacement chart accepted; source data ready
Owner supplied three Winmau/PDC checkout-table screenshots (two enlargement views + overview) and stated exactly "Not the original one I provided but it will work all the same" (exact timestamp unavailable). [GAME-01-CHECKOUT-TABLE-V1.md](GAME-01-CHECKOUT-TABLE-V1.md) is the authoritative ordered replacement list, not recovered original historical chart. Source-only approval clears missing-list blocker, not implementation/release gates. 123/123 data route arithmetic/legal token/final double and coverage checks PASS (59 two-dart +64 three-dart), seven expected bogeys, zero duplicate/invalid/missing legal rows. Current main ranking comparison model from read-only exact source: 71 changed, 52 identical; five deliberate longer recommendations 50,101,104,107,110 retained exactly. No candidate/browser/independent tests yet. No alternatives on chart, no preferred-double settings, no source design copied. Preserve shared checkout solver/bot/scoring/prompt/stats, straight-out and outside-chart hints, exact display-only mapping at two callers. Keep banker130 example valid; chart's separate130 route T20+20+Bull. Main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba refreshed unchanged. Recovery and candidate branch proposed, not created. Await scoped owner implementation A&P, 08 policy disposition/09 QA plan; production BLOCKED Option S; no unrelated feature dependency assumed, no gate waiver. Prior original approval history remains incomplete, replacement accepted. #42 scan through7871734217 (91), #27 through7871737082 (386), no newer messages or ACKs. APP02 separate Claude ACK retained, execution pending. Management parent ebb6f3a4c74323bf90abfe3f49902fb2e09bfd90; no application edits or deployment. All prior holds preserved.


### 2026-12-19 — GAME-01 security disposition and source-recovery closure (03 c-log)
08 Security policy disposition [#42 7871811762](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871811762), relayed #27 7871812720, reaffirmed after replacement acceptance [#42 7871856344](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871856344): no documented maintenance exemption under Option S. Protocol-independent isolated display-only implementation eligible following separate exact owner scope approval; **LIVE BLOCKED, no main merge** until security-first clearance and applicable G1–10/security/integration/device/served/rollback gates, independent QA, owner acceptance and explicit release approval. No unrelated feature completion requirement, no exemption/waiver. Owner-approved replacement table at 88aea39a76a16b5c01aab594a6590dbfb4613366 GAME-01-CHECKOUT-TABLE-V1.md; 123/123 03 data validations (not independent), source blocker cleared. Claude recovery search [#27 7871846604](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871846604) NOT RECOVERED (attachments not searchable); historical source gap retained, superseded for current source selection. 03 ACK receipt only; 09 source/coverage review pending, 01 coordinate exact implementation approval, 02 reconcile priority. 03 no application implementation approval yet; candidate/recovery branch proposed/not created, regression NOT TESTED. APP02 independent execution delivery pending, Claude prior ACK retained; no duplicate execution. #27 revised D06-A proposal 7871854952 outside03, 08/09 primary review, no new authority or action for03. Scanned #42 through7871856344 (94 comments), #27 through7871854952 (390 comments). Management parent 88aea39a76a16b5c01aab594a6590dbfb4613366. All holds preserved, no new tests, app changes, merge, activation or deployment. Next owner A&P for exact isolated GAME01 scope; security clearance required before LIVE.


### 2026-12-19 — GAME-01 isolated implementation / contributor regression
Owner direct "A&P" (Dec 19, exact timestamp unavailable) approved proposed recovery, isolated display-only implementation and targeted offline regression, not deployment or release. 03 primary; 09 independent QA, 08 security disposition, 01 coordination, 02 roadmap. Candidate **775528a6e8317486f6c8ce24eebdfe545f0fdc69** on feature/game-01-exact-checkout-routes, sole parent LIVE-source ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; recovery backup/game-01-pre-checkout-20261219 at exact parent. Full tree comparison PASS: only index.html (100644) changed, 51 leaf entries each. Exact accepted replacement chart blob ab9ec6bee78a59703e42fe114c2f34870d86a43a, 123 rows, 7 bogeys; original historical list not recovered. Display lookup and two callers only, solver byte-identical, no new settings, no alternative chart routes. 2723 contributor-executed extracted-source assertion executions PASS (not unique tests, full game or browser); 1086 solver parity +1086 lookup, 369 chart renders using stubs, remaining scope/syntax/bogey/straight-out/hints-off/typed-priority/double-in/shorter-finish checks. [Implementation and reproducibility evidence](GAME-01-IMPLEMENTATION-REGRESSION.md). Independent QA source arithmetic 123/123 already corroborated, screenshot fidelity independently pending; T01–07 plan conditionally accepted in #42 7871943307 / #27 7871943576. Browser NOT TESTED: installed wrapper lacks executable and Playwright browser cache absent; no download, no app execution against live services. Browser, physical, independent review/execution, security, integration, served/cache/rollback gates and owner acceptance PENDING. No push-triggered workflow runs reported for candidate at check; no manual workflow dispatch. Main/STG/SEC/APP02 refs readback unchanged, no merge or deployment. Option S LIVE BLOCKED, no main merge; no unrelated feature dependency. Prior Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, Rev6i spent/FAIL, P1–P6, minimum applicable 48h transition/adoption, G.1–G.10 preserved. Next: independent review planning and browser availability/isolated test preparation; seek scoped authority for independent execution, environmental and release gates separately. APP02.7 Claude delivery #27 7871727791 received, independently verified source identity/diff by09 only; 139/139 ranges,75/75 checks,12 replays,16 screenshots contributor-reported; raw evidence requested #27 7871885185. Preserve three corrected harness defects, 0/21 full certification, no reruns yet. Rapid-switch Killer animation observation is separate, no correction authorized. 03 reviewed #42 through7871943307, #27 through7871977564 at pre-publication scan; D06-A outside03. Management parent 89656c1f5997412b63846615e27e423ed0eb3847.


## DOC-01.10 — Usage optimization (owner approved 2026-12-20)
DOC-01.10 / UO-01–10 is a documentation/operating-policy subtask under existing DOC-01 (01 primary, 02 oversight); no new top-level roadmap ID. Owner direct "A&P" 2026-12-20 to scoped proposal (exact message timestamp unavailable). Follow [USAGE-OPTIMIZATION-POLICY.md](USAGE-OPTIMIZATION-POLICY.md) (UO-01–10). Start from verified checkpoints; reconcile relevant changes and unresolved dependencies, check identities before retrieving unchanged records, reuse valid evidence only when permitted, and retain all applicable approval, testing, security and release controls. Adoption ACKs pending per recipient; monitor during normal c-log and weekly read-only audit. All 49 roadmap IDs and existing approvals, workstreams, dependencies, historical protections, open failures and holds are retained without reclassification. Baseline 8bcea1793ea10ce5fbda0425f82e481295ee0741.
