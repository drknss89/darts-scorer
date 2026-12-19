# Consolidated feature register

## Current reconciliation — 2026-12-17 (DOC-01)

Owner approved documentation-only publication (A&P). ChatGPT, 02 — Master Roadmap. Recovery baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. All 49 IDs and numbered ownership preserved. Latest verified source heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; APP-02 951e37a7b03403d58887bc6e6d93a54bbdab41ae; probe 8b752d224457eb69710197c48334963c16db062e. Source identity only, not current served verification.

- QA-01/REL-03 (09/08): PRs 36/40/41 merged; runner implementation is not qualification. Rev6e Claude-reported 121/121 offline; prior ChatGPT targeted 32/32 executions (one duplicate vector), not full suite. Earlier rev6c/6d unsupported execution claims excluded. See [review](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7758170218). Exact raw fingerprints, full-suite evidence and fresh exact-SHA owner authorization required before hosted diagnostic. Q5a FAIL 617/618; Q5b and PR35 HOLD. PR34 merged; PR35 unmerged at 80e2741fd6a4052146b7a704810d7a5ccbae1902.
- UI-01/02/04, UI-05/ANIM-01 (04/05/09): 3E.2A offline readiness withheld. Prior host regression 10/10, independently reviewed archive 37/37 entries, enumerated historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending. Claude review requested; no candidate execution. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Preserve local recovery evidence, G5-FB06/G5-LD05 deferred unresolved, legacy diagnostic hold and hardened G4-01/02 verification.
- APP-02 (03): 687 isolated checks recorded, not full gameplay acceptance; recovery c2e0fd7; all-game matrix, browser, persistence, statistics, multiplayer and Claude independent review pending. UI-03 dependency review only before isolated work.
- DOC-01.3 label creation complete per newer records (50 labels); classification DOC-01.4 separately controlled. Preserve SPECTATOR-DESIGN-SPECIFICATION.md (planning, SPEC-06 proposed) and STATISTICS-EVIDENCE-INVENTORY.md (55 proposed traceability requirements; STAT-01/REPORT-01 deferred, STAT-02 approved planning, FUT-03 proposed). No new feature approvals.
- Inventory at reconciliation: 70 branches returned, 10 open issues, five open PRs (#18/19/20/26/35). Preserve all; housekeeping proposals require approval. Issue27 migration notification 7795654030 latest returned at prior read; coordinate via 01 before overlapping work.

Option S, P1–P6, minimum 48h transition subject to adoption, rollback rules, reciprocal independent testing and G.1–G.10 remain mandatory. No new tests, application changes, merge, activation or deployment in this documentation task. Full historical conversation/PR/source reconciliation and served verification incomplete. Prior dated entries retained as history; this summary supersedes stale status statements only, not approvals. See ROADMAP.md, CURRENT-STATUS.md and assistant task registers for continuation.



Reconciled: 2026-12-10.
Owner: Ryan.
Development collaborators: ChatGPT and Claude.

This register combines repository milestones,
previous owner approvals and development backlog.

Implemented, tested, merged and deployed are
distinct statuses. Concept approval does not
authorize production deployment.

## P0 - Security and infrastructure

| Work item | Status |
|---|---|
| Security Hardening V1 | Implemented; final reconciliation pending |
| Isolated Security Hosting | Historical deployment recorded |
| Permanent Firebase staging | Established |
| Credential and service account hardening | Historical checks passed |
| Environment verification | Historical corrections recorded |
| Trusted runner verification | Historical testing passed |
| C1 emulator CI R30 | Merged through PR 17 |
| Subsequent infrastructure work | Claude reconciliation pending |
| Production security deployment | Not established |
| Permanent project documentation | Active |

Security remains Claude's primary workstream.
DOC-03C.1 repository audit completed.
DOC-03C.2 through DOC-03C.5 deferred until
Claude becomes available on Friday.

No security completion or deployment is inferred.

## P1 - Responsive gameplay and stability

Tracking issue: 25.

| Work item | Status |
|---|---|
| Small-screen V1 through V1.11 | Feature branch |
| Multiplayer 01 V1.12 R4 | Local verified checkpoint |
| Animation lifecycle cancellation | Confirmed defect; next task |
| Responsive animation title sizing | Confirmed visual issue |
| Animation text contrast | Confirmed visual issue |
| Incomplete scoreboard row centering | Pending correction |
| Crowded portrait history visibility | Pending correction |
| Classic compact statistics labels | Pending correction |
| Long player name readability | Pending correction |
| Clean animation-free visual recapture | Pending |
| Full R5 regression testing | Pending |
| Multiplayer Cricket responsive layouts | Pending |
| Physical phone and tablet acceptance | Pending |
| Professional Gameplay V2 production integration | Pending |
| Home screen UI consistency | Approved |
| Shanghai and Halve-It automatic scrolling | Partial implementation |

R4 acceptance: 48/48 configurations.
Extended gameplay: 2064/2064.
Targeted gameplay: 960/960.
Final animation assertions: 576/576.
Combined successful assertions: 3648/3648.

Lifecycle diagnostic harness: 50/50.
Desired lifecycle behavior: 0/5.
Five stale animation scenarios reproduced.

Only 96 of 384 selected R4 screenshots
have received visual inspection.

R4 is preserved. R5 has not been implemented.
No application deployment is authorized.

## P2 - Scoring and gameplay

| Work item | Status |
|---|---|
| Interface redesign | Production merge recorded |
| Tap-to-Set Score V4 | Production merge recorded |
| Keypad customization V4 | Production merge recorded |
| Killer Danger Heart V2 | Production merge recorded |
| Beta labels and settings polish V3 | Production merge recorded |
| Player lineup retention V4 | Three application branch merges |
| Rematch lineup retention | Implemented and tested |
| Suggested checkout route improvements | Implementation reconciliation pending |
| Handicap options for 01 and Cricket | Design pending |
| Full game placements | Approved concept |
| Cricket closed-target retention | Approved concept |
| Checkout Lives practice improvements | Implementation reconciliation pending |
| Standardized How to Play | Approved |

### Retained requirements

Player retention is standard behavior, not a setting.
Preserve names, order, profile associations,
untracked players and owner exclusion.

Handicap design should offer alternative methods.
Preserve existing gameplay graphics.

Full placements should continue beyond first place.
Cricket targets already closed by every participant
remain closed when first place is determined.

Checkout Lives practice:
One life regenerated per successful checkout.
After 170, offer completion or endless continuation.

Suggested checkout routes must remain suitable for
guest players without known preferred doubles.

Game instructions should be available at the top
of gameplay and from the home screen.

## P2 - Spectator experience

| Work item | Status |
|---|---|
| Simplified TV 01 spectator | Approved design |
| Extended spectator turn history | Approved design |
| Circular scoreboard option | Approved design |
| Leg starter indicator | Approved concept |
| Full placement spectator integration | Approved concept |
| Multiplayer Cricket spectator improvements | Pending |

Preserve simplified and extended spectator options.
Extended mode includes complete turn history.

Circular checkout panels should follow the
scoreboard curvature.

Leg starter indication must remain distinct from
the current thrower indication.

## P3 - Reports and statistics

| Work item | Status |
|---|---|
| Report data integrity audit | Approved backlog |
| Modern match summary | Approved prototype |
| Game detail and player performance | Approved backlog |
| Match counts and performance analysis | Approved backlog |
| Expanded game-specific statistics | Approved backlog |
| Secure interactive web reports | Approved backlog |
| Summary and detailed email reports | Approved backlog |
| PDF and CSV exports | Approved backlog |
| Career statistics integration | Approved backlog |

Audit dart totals, career best leg, scoring buckets
and untracked checkout attempts before redesign.

The owner approved the report prototype.
Implementation remains parked pending security work.

## P3 - About and support

| Work item | Status |
|---|---|
| Theme-aware About page | Approved |
| Home footer About link | Approved |
| Automatic version identification | Approved |
| Environment identification | Approved |
| Expandable version history | Approved |
| Significant-release What's New notices | Approved |
| Privacy policy and terms | Approved |
| Data deletion information | Approved |
| Third-party licenses | Approved |
| Bug reports and feature suggestions | Approved |
| Support and FAQ | Approved |
| Simplified public roadmap | Approved |
| Play Store rating and sharing | After publication |

Public release history must exclude sensitive
security implementation information.

Version identification should reflect the actual
build rather than manually maintained labels.

## P4 - Publication and future expansion

| Work item | Status |
|---|---|
| Google Play Store publication | Planned |
| Premium subscription options | Exploratory |
| Camera scoring improvements | Future development |
| Autodarts integration | Future development |
| Live video integration | Parked |

Publication requires separate owner approval,
security readiness and physical-device acceptance.

## Development sequence

1. Complete consolidated roadmap publication.
2. Resume V1.12 R5 animation lifecycle correction.
3. Correct remaining R5 visual issues.
4. Recapture clean visual evidence.
5. Complete multiplayer 01 regression.
6. Continue multiplayer Cricket responsive work.
7. Complete physical-device acceptance.
8. Reconcile Claude's security report when available.
9. Reconcile remaining feature and release priorities.
10. Obtain explicit approval before any deployment.

Security reconciliation may proceed in parallel
when Claude becomes available.

The priority ordering is a planning recommendation.
It does not supersede owner approvals or dependencies.

## 2026-12-11 — Corrections from Claude's independent review (history preserved)
- **"Player lineup retention V4 — Three application branch merges":** the same reviewed patch was merged into STAGING (#21, titled V2), LIVE (#22) and SECURITY (#23). The changed lines are byte-identical.
- **Scoreboard alignment and automatic scrolling** is in LIVE and STAGING/GFX but **not in SECURITY**. It must be ported before any SECURITY-based release.
- **Security V1 owner decisions of 2026-12-03** (including "security-only release before graphics" and the ≥48 h transition) are now recorded in DECISION-LOG.md.

## 2026-12-17 — Statistics and report evidence preservation

See [Statistics and report evidence inventory](STATISTICS-EVIDENCE-INVENTORY.md) for 55 proposed traceability requirements, 12 evidence entries and 10 preserved concerns. Existing approvals unchanged: STAT-01/REPORT-01 deferred until security, STAT-02 approved planning, FUT-03 proposed.


## Historical feature protection — 2026-12-17
Owner A&P approved [HISTORICAL-FEATURE-PROTECTION.md](HISTORICAL-FEATURE-PROTECTION.md) under DOC-01/QA-01. ChatGPT (02) created 28 traceability groups at f68049f853e17143fb24ec48fcd6b37427ebacbf; recovery baseline 6697b19fab501360e6fb3a9c17016c2a82948d78; exact content readback PASS. All 49 roadmap IDs and ownership preserved. QA-01 and relevant numbered owners must reconcile historical references and record applicable exact-candidate regression; all current runtime verification pending. No new implementation, tests, merges, activation or deployment. Existing security and release holds unchanged.


## DOC-01.6 / DOC-01.7 — Continuity reconciliation (2026-12-17)
Owner A&P approved documentation only. [HISTORICAL-CONTINUITY.md](HISTORICAL-CONTINUITY.md) published at 4ae2067ae4feee54b49871e6c57dd351b773e251, exact readback PASS; recovery 5f5a6e0b255dd662b5a9d469002e86719453c814. Preserve all 49 IDs, ten numbered owners, HP mapping and historical records. Individual full transcripts and original approvals/evidence remain incomplete; assistant-reported results are not independent verification. December 10 G.4B.3/G.4C next and pre-R5 instructions are historical, not authority. Q5a FAIL617/618, Q5b/PR35 HOLD, legacy diagnostics HOLD, G5-FB06/LD05 deferred unresolved, security-first release BLOCKED. Preserve all security/release gates. No new tests or application/issue/PR/branch lifecycle/activation/merge/deployment changes. DOC-01.8 operational acceptance pending.
Preserve HP01–28 and evidence mapping; historical R5 not implemented statement superseded; bots and caller voice evidence gaps pending.


## 2026-12-19 — UI-05 / ANIM-01 animation evidence publication

Owner direct A&P, 2026-12-19 (exact timestamp unavailable), conversation 05: “Approve UI-05 / ANIM-01 documentation-only publication.” Scope: sanitized inventory and eight management updates, latest branch verification, recovery point, preservation of concurrent work and readback; coordinate 01/02. ChatGPT contributor; Claude reciprocal reviewer pending readiness. Repository drknss89/darts-scorer; branch docs/project-management; recovery/parent cd3e71f5109c625a7f98a11979799d6417767c48.

See [ANIMATION-EVIDENCE-INVENTORY.md](ANIMATION-EVIDENCE-INVENTORY.md).

UI-05 Approved, ANIM-01 In development unchanged. 25 registered IDs, 20 dedicated/grouped V2 non-Halve paths, four generic fallbacks (high, elite, madhouse, bust). Original individual approved previews incomplete; Winner fireworks and bust split outstanding. Preserve Halve-It ceil/geometry and installed module, Danger Heart V2, turn transitions, Motown guards, API and approved artwork. Reaper V10 still, six V3–V8 prototypes, five nine-panel sheets and five Dreamina review videos recovered. Purple reference retained, later blue correction outstanding; left-hand behind orb, natural wrist, dynamic number retained until capture, six seconds 1920×1080 minimum 30 preferred 60fps; 360-frame target not located. Video metadata ~5.06s 720p ~24.12fps 121 frames, not final. Separate approved sound assets not located; oscillator preference and preview isolation preserved; audio quality/sync NOT TESTED.

V2 not superseded; preserve original professional art, V2/backup branches and G5E7. No new feature acceptance.

Preserve all 49 roadmap IDs, ownership, priorities, approvals and recovery points; Option S security-first, P1–P6, applicable minimum 48-hour transition subject to adoption verification, rollback, G.1–G.10, reciprocal independent review/testing, exact-candidate owner acceptance and statistics/privacy/legal/integration/physical-device/served-identity gates. 3E.2A readiness HOLD (D1/D2 anchors, inventory, classification and Claude review pending), Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved. Rev6e conditional preflight only; Rev6f proposed not approved. No candidate/harness execution, new tests, RUN.txt, workflow dispatch/retry, application edits, raw asset uploads, issue/PR changes, branch lifecycle changes, infrastructure activation, merges or deployments.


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
Existing requirements and historical records preserved.


## 2026-12-19 — HP-05 / QA-01 / Rev6f consolidated reconciliation
Owner direct A&P in 02, 2026-12-19 (exact time unavailable), twelve management documents only; ChatGPT. Approved baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; recovery 12b292a2e608d37e1ecd2c788ffd45b970e4396a preserves concurrent APP-02.7 publication, candidate 348226a44b00e057c146b9fd38f2cbaebc121510, 76 successful/2 failed isolated case executions across revisions, 0/21 full certification. No new execution here.
HP-05 supersedes only the previous evidence classification: partial historical regression, core coverage gaps remain. Original implementation c88bc07dd7c99c59828e4983bff2490555f84bd3; 03 reports ancestry/source presence in main ddf4f8f, security 204f2f2, APP-02 951e37a; 05 reports source presence in main and PR35 80e2741 and partial bot difficulty/rematch definitions in .github/feature-tests/retain-player-lineup.cjs. Historical contributor reports located: [issue7 7359486731](https://github.com/drknss89/darts-scorer/issues/7#issuecomment-7359486731) 16e8f75 simulated parity/keypad; [issue9 7361728620](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7361728620) 60843e0 bot smoke; [issue9 7362873633](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7362873633) f18edd4 simulated bot regression; [issue11 7451829058](https://github.com/drknss89/darts-scorer/issues/11#issuecomment-7451829058) 510f392 reported bot regression; [issue10 7395415027](https://github.com/drknss89/darts-scorer/issues/10#issuecomment-7395415027) physical plan only. No independent execution credited. Distribution: historical regression 10, partial 9 (add HP05), isolated 2, coverage gap 1 (HP19), HOLD 2, concept/deferred/future 4; total 28, current exact-candidate acceptance established by audit 0/28. Preserve previous classification as history.
03 owns gameplay, 05 animation dependencies, 09 QA-01/REL-02 reconciles HP05-T01–15 and HP05-T01–20 proposals into one stable matrix before execution; no duplicate IDs or workstreams. Pending legal scoring, X01/double-in/out, Cricket, calibration, scheduling/input protection, undo/interruption, completion, persistence/rematch, stats isolation, animations, unsupported modes and physical devices. 05 reports spectator dependency review routed to 06; 110-file recovery remains partially unpublished (100 published +10 reported).
Rev6f supersedes prior proposed-only status: APPROVED for Claude scoped implementation and isolated contributor regression ONLY. [Approval relay 7862579576](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862579576), posted 2026-12-19 06:45:37 UTC, exact original owner message time unavailable; [Claude ACK 7862677736](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862677736), posted 06:53:01 UTC, records direct owner confirmation “Yes, I approved it” at approximately 01:52 EST / 06:52 UTC. Baseline 8b752d224457eb69710197c48334963c16db062e on qa/acceptance/r31-probe. Durable recovery reference required; only RV01–04 in acceptance/r31_probe.py, acceptance/test_r31.py and matching workflow fingerprints; preserve r31_netlink.py and r31_fetch.py unchanged. All 121 existing plus targeted new tests authorized in Claude isolated workspace, preserve failures; no timeout increase or weakened assertions. Recovery verification, resulting candidate, implementation and regression evidence pending in reviewed records. Independent ChatGPT source review required, separate approved independent execution checkpoint, hosted diagnostic HOLD. Earlier 121/121 outside documented scope remains contributor-reported, not qualification. Workflow rerun restriction separate unresolved item. No scope expansion.
09 consolidated planning: HP01–28 and SP-T01–20 mapped, current acceptance pending; Rev6f plan retained; SEC35-R01–03 independent regression required; R5 D1/D2 anchors, inventory and classification incomplete; Android identity planning prepared. UI10 hardened join-code/invitation protocol must survive integration; full pasted URL length concern untested, not confirmed defect. SPEC05–06 security dependency assessment reported complete, SPEC06 PROPOSED/S0 HOLD. REL01 privacy, deletion, retention, third-party inventory and support disclosures incomplete. Existing owners/priorities and all 49 roadmap IDs unchanged.
Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A HOLD, legacy diagnostic HOLD, G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable minimum 48h transition/adoption, rollback, G.1–G.10 and all release gates. Production BLOCKED. No application/runner changes by ChatGPT, tests, issue/PR changes, RUN.txt, dispatch, branch lifecycle changes, activation, merges or deployments. 01 coordinates approval/communications; 08 Claude scope; 09 independent planning; 02 oversight. Owner transfers handoff to 01/03/05/08/09 and applicable 04/06/10 dependencies.

Concurrent Rev6f delivery update: implementation/recovery-pending statements in the HP-05 reconciliation above are historical. See CURRENT-STATUS.md and [Claude delivery 7862738912](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862738912). Verified refs: backup/r31-probe-rev6e at 8b752d224457eb69710197c48334963c16db062e; qa/acceptance/r31-probe at ddd700a1ed9d58aeac219d499fe0438db261488e; three-file diff 311+/18-. Claude reports initial 117/121, four failures preserved, final 157/157. Independent source/hash review pending, independent execution separately controlled, hosted HOLD. No new acceptance.


## 2026-12-19 — APP-01.1–APP-01.7 documentation publication

Owner A&P approved documentation only; ChatGPT 10. Recovery ca72d6392be423924f63c26ef09bee74bea37cf1. See [APP-MANAGEMENT-DESIGN-SPECIFICATION.md](APP-MANAGEMENT-DESIGN-SPECIFICATION.md). Five-section additive About & Support, actual running build identity, accepted production history, What's New, FAQ/APP-02 link, sanitized opt-in feedback, account/data and legal requirements recorded as proposed design. Preserve Precision V3, Fusion Energy, Championship Edition and existing free functionality.
Preserve Q5a FAIL 617/618, Q5b/PR35/3E.2A and legacy diagnostics HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved, Option S, P1–P6, applicable 48-hour transition/adoption, rollback, G.1–G.10 and all release gates. No application edits, tests, security changes, credentials, billing, packaging, dispatch, activation, merge or deployment. Publication is not design acceptance or implementation authority.


### 2026-12-19 — GAME-01 / HP-08 checkout-route priority and isolated release assessment
Owner directed prioritizing exact original checkout list and expedited LIVE without unrelated feature dependencies, while preserving all gates; no substitutions or preferred-double settings. 03 primary; 01/02/08/09 coordination. [GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md](GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md) records source audit 12 exact branch heads all identical checkout solver and both display callers; main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG 1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC 204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; source only, served/physical NOT TESTED. Recovered historical guest-neutral requirement and Dec19 context of photographed41–170 list, but actual images/transcription/original row approval not recovered after context, Library and GitHub search. Request owner resupply; BLOCKED on exact list acceptance, no guessed routes. Proposed immutable ordered display-only lookup, preserve checkout solver, bot, scoring, validation, stats, rules and other controls; branch/recovery refs proposed, not created; exact tests T01–07 and independent QA. Option S security-first currently BLOCKED for production, isolated patch technically feasible only after 08 policy disposition and all applicable gates; no exemption assumed. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, all P1–P6/transition/adoption/rollback/G1–10 retained; Rev6i hosted FAIL, spent, no retry. APP02 separate independent offline execution now Claude ACK [7871566872](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871566872) owner confirmed approximately12:35 EST; execution delivery pending, no duplicate testing. 03 only relevant receipt; #42 through7871553422, #27 through7871610112. No scoring, application, test execution, branch creation, merge, hosted workflow, activation or deployment. Management parent 47c0ff20d0315eeaef77cc184e973293c8d2e414. Next recover owner list and obtain coordinated security/QA dispositions and exact implementation authorization.


### 2026-12-19 — GAME-01 replacement chart accepted; source data ready
Owner supplied three Winmau/PDC checkout-table screenshots (two enlargement views + overview) and stated exactly "Not the original one I provided but it will work all the same" (exact timestamp unavailable). [GAME-01-CHECKOUT-TABLE-V1.md](GAME-01-CHECKOUT-TABLE-V1.md) is the authoritative ordered replacement list, not recovered original historical chart. Source-only approval clears missing-list blocker, not implementation/release gates. 123/123 data route arithmetic/legal token/final double and coverage checks PASS (59 two-dart +64 three-dart), seven expected bogeys, zero duplicate/invalid/missing legal rows. Current main ranking comparison model from read-only exact source: 71 changed, 52 identical; five deliberate longer recommendations 50,101,104,107,110 retained exactly. No candidate/browser/independent tests yet. No alternatives on chart, no preferred-double settings, no source design copied. Preserve shared checkout solver/bot/scoring/prompt/stats, straight-out and outside-chart hints, exact display-only mapping at two callers. Keep banker130 example valid; chart's separate130 route T20+20+Bull. Main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba refreshed unchanged. Recovery and candidate branch proposed, not created. Await scoped owner implementation A&P, 08 policy disposition/09 QA plan; production BLOCKED Option S; no unrelated feature dependency assumed, no gate waiver. Prior original approval history remains incomplete, replacement accepted. #42 scan through7871734217 (91), #27 through7871737082 (386), no newer messages or ACKs. APP02 separate Claude ACK retained, execution pending. Management parent ebb6f3a4c74323bf90abfe3f49902fb2e09bfd90; no application edits or deployment. All prior holds preserved.


### 2026-12-19 — GAME-01 isolated implementation / contributor regression
Owner direct "A&P" (Dec 19, exact timestamp unavailable) approved proposed recovery, isolated display-only implementation and targeted offline regression, not deployment or release. 03 primary; 09 independent QA, 08 security disposition, 01 coordination, 02 roadmap. Candidate **775528a6e8317486f6c8ce24eebdfe545f0fdc69** on feature/game-01-exact-checkout-routes, sole parent LIVE-source ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; recovery backup/game-01-pre-checkout-20261219 at exact parent. Full tree comparison PASS: only index.html (100644) changed, 51 leaf entries each. Exact accepted replacement chart blob ab9ec6bee78a59703e42fe114c2f34870d86a43a, 123 rows, 7 bogeys; original historical list not recovered. Display lookup and two callers only, solver byte-identical, no new settings, no alternative chart routes. 2723 contributor-executed extracted-source assertion executions PASS (not unique tests, full game or browser); 1086 solver parity +1086 lookup, 369 chart renders using stubs, remaining scope/syntax/bogey/straight-out/hints-off/typed-priority/double-in/shorter-finish checks. [Implementation and reproducibility evidence](GAME-01-IMPLEMENTATION-REGRESSION.md). Independent QA source arithmetic 123/123 already corroborated, screenshot fidelity independently pending; T01–07 plan conditionally accepted in #42 7871943307 / #27 7871943576. Browser NOT TESTED: installed wrapper lacks executable and Playwright browser cache absent; no download, no app execution against live services. Browser, physical, independent review/execution, security, integration, served/cache/rollback gates and owner acceptance PENDING. No push-triggered workflow runs reported for candidate at check; no manual workflow dispatch. Main/STG/SEC/APP02 refs readback unchanged, no merge or deployment. Option S LIVE BLOCKED, no main merge; no unrelated feature dependency. Prior Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, Rev6i spent/FAIL, P1–P6, minimum applicable 48h transition/adoption, G.1–G.10 preserved. Next: independent review planning and browser availability/isolated test preparation; seek scoped authority for independent execution, environmental and release gates separately. APP02.7 Claude delivery #27 7871727791 received, independently verified source identity/diff by09 only; 139/139 ranges,75/75 checks,12 replays,16 screenshots contributor-reported; raw evidence requested #27 7871885185. Preserve three corrected harness defects, 0/21 full certification, no reruns yet. Rapid-switch Killer animation observation is separate, no correction authorized. 03 reviewed #42 through7871943307, #27 through7871977564 at pre-publication scan; D06-A outside03. Management parent 89656c1f5997412b63846615e27e423ed0eb3847.
