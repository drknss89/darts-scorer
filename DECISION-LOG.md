# Decision and Approval Log

## 2026-12-10 — Permanent development documentation

Owner approved the permanent documentation requirement.

Both ChatGPT and Claude must document meaningful steps,
failed attempts, testing, approvals, evidence, recovery
points, releases and handoffs.

Owner approved creation of the permanent documentation system.

Implementation decision:
Use a separate documentation-only branch named
docs/project-management with no application files or workflows.

## 2026-12-10 — Small-screen R4

Owner approved continued diagnostic testing.

R4 is preserved as the recovery baseline.
R5 corrections are pending.
No deployment approval is implied.

## Historical decisions

Earlier approvals will be backfilled from existing GitHub
issues, pull requests, evidence and available project records.

Unverified historical approval details must remain labeled
as pending reconciliation.

## 2026-12-10 — Selective animation cancellation

Owner approved R5.06-G.3C following diagnostic results.

Individual animation preference changes should
cancel only the corresponding disabled animation.

Unrelated active and queued effects must remain valid.
Re-enabling an effect must not replay obsolete requests.

Global cancellation behavior must remain unchanged.

Halve-It, Killer and settings preview compatibility
remain separately scheduled work.

## 2026-12-10 — All-display and physical-device release gates

Decision: Approved by owner.

The small-screen correction must not regress gameplay
or presentation on larger displays.

Add G.9 all-display compatibility and G.10 physical-device
acceptance to the R5.06 extended verification roadmap.

The existing small-screen test results remain valid
within their documented coverage.

Require final functional, responsive, visual and physical
acceptance before promoting the completed update to
shared Staging or Live.

Isolated test environments may be used for verification
under the existing deployment approval policy.

Final release remains subject to separate owner approval.

## 2026-12-10 — Final G.3 functional acceptance

Decision: Approved by owner.

Accept the corrected local animation lifecycle and
selective cancellation implementation within the
verified test scope.

Retain all historical failures, evidence and recovery
checkpoints.

Proceed next to G.4 online multiplayer verification.

This decision does not waive any remaining release
acceptance requirement or authorize deployment.

## 2026-12-10 — G.4 multiplayer harness

Owner approved G.4B with host, guest and spectator
browser contexts.

Use isolated synthetic match data and local Firebase
emulators.

Preserve current application source during harness
construction and baseline verification.

Keep newer security protocol changes separate from
the small-screen candidate unless explicitly reviewed
and approved.

All previously approved release gates remain mandatory.


### G.4B.2-R2.1 approval

Owner approved focused diagnostics and dynamic rules path resolution.
Existing rules, candidate source and deployment environments must
remain unchanged. Raw diagnostic evidence remains local.

### G.4B.2-R2.2 approval

Owner approved documentation recovery and isolated protocol
diagnostics. Any subsequent legacy-rule functional test requires
separate approval and an isolated local emulator namespace.

## Approved legacy functional testing separation

Owner approved isolated historical-rules testing for the
legacy graphical candidate.

Selected source: database.rules.staging.json from graphical
baseline commit 3185ee16a3dd5b40b8fa81034e341ed6427eb55a.

Selected rules SHA256:
641e4e9ff3779578dbc9c4c1ac431a0c493311ed1a3630324fdc06dc63bbf066

Selection is limited to a disposable local demo emulator.
Historical rules must not be deployed or treated as security
acceptance. Final and transitional security rules remain unchanged.

Documentation publication is separated from runtime testing.

## Repository privacy and access review

2026-12-10: Owner approved the Repository Privacy and
Access Hardening workstream following an initial access review.

No unexpected collaborators or installed applications were
identified within the reviewed settings.

The initial review does not constitute comprehensive
security acceptance.

Repository visibility changes require a separately approved
migration plan, hosting assessment and rollback procedure.

Detailed security findings must not be published in the
public documentation repository.

## Isolated multiplayer baseline acceptance

2026-12-10: Owner approved preservation and documentation
of the successful multiplayer baseline.

Accept R3.1 as initial functional connectivity evidence.
Do not treat it as security or release acceptance.

Continue with online scoring, turn ownership, spectator
updates and subsequent animation lifecycle diagnostics.

## R5.06-G.4B.3 — Multiplayer baseline acceptance

Decision: Accept the isolated functional gameplay
baseline as the foundation for online animation
lifecycle diagnostics.

Preserve existing score ownership and authorized undo
behavior. Do not change application behavior based on
unconfirmed concurrency or reconnect concerns.

Keep the successful harness and all evidence unchanged,
including screenshot filenames.

The baseline-named screenshots in this execution are
documented as final-state captures rather than renamed.

This acceptance does not authorize deployment or
establish hardened database security acceptance.

## 2026-12-10 — Comprehensive roadmap audit
Owner approved provisional master roadmap, five additional workstreams (INT-01, UI-10, UI-11, STAT-02, QA-01), and continued documentation preparation. Publication is a provisional baseline pending independent review. No application implementation, merge, deployment or PR closure authorized by this entry.

## 2026-12-10 — Management framework approval
Owner approved six management improvements and weekly read-only audit. Monday morning Eastern selected by ChatGPT. Framework does not authorize code changes, CI activation, deployment or housekeeping mutations.

## 2026-12-10 — Public branding decision
Owner selected DartFusion as intended public brand; proposed store title DartFusion – Darts Scorer. APP-01 / REL-05, Play Store & App Management primary; Graphics/UI, Security and Testing support. Name availability and trademark clearance pending before implementation. Retain repository, package identity, infrastructure and existing features unchanged. Play, Live, Stats, Practice and Premium sub-brand structure is a recommendation awaiting owner approval, not separate app or feature-removal authorization. No application edits or deployments.

## 2026-12-11 — DartFusion visual direction
Owner selected Fusion Energy for future main icon and splash/loading screen, Championship Edition for future competitive branding, and authorized preservation of design proposals. Separate organizer-only companion and subscriber alternate appearance remain proposals. Main app retains existing features and participant league/tournament access. See PREMIUM-PROPOSAL.md; APP-01 / REL-05 / REL-04 / FUT-04. No implementation or deployment approval.

## 2026-12-11 — Branding artwork archive
Owner uploaded [concept board](DartFusion-Branding-Concepts-V1.png); verified on documentation branch at commit 759bbe0171472ff0e2808c8bf86b7923e0f78abd. Retain root location to avoid unnecessary file movement. No production assets or deployment changes.

## 2026-12-11 — Historical reconciliation: Security V1 owner decisions (recorded by Claude, read-only review)
This entry records owner decisions from 2026-12-03 that were missing from this log. It approves nothing new. Source: issue #10, owner comments following Claude's architecture and design reports.

**Seven approved recommendations:**
- 4-character join codes with host approval and secure invitations;
- 20 undos preserved, with efficient storage;
- same-account camera authorization;
- host-authoritative scoring;
- remain on the Spark plan;
- preserve existing profiles, statistics and history;
- **security-only release before graphics**.

**Further approvals:**
- spectator mode;
- a **minimum 48-hour transition subject to adoption verification**;
- the five additional reliability requirements from the design review.

**Approved rollout sequence (design §K):**
- P1: transitional rules;
- P2: client merge (backup branch first);
- P3: adoption window of at least 48 hours;
- P4: final rules;
- P5: two-device smoke test;
- P6: legacy cleanup.

**Rollback rule:** after P4, roll the rules back to transitional *before* rolling back the client.

**Status:** whether "security-only release before graphics" still governs integration order is an **open owner question**. See SYNCHRONIZATION-AUDIT.md "Independent review — Claude", CR-01 and §D. Not superseded by any entry found in this log.

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.

## 2026-12-11 — Owner security closeout approvals and communication procedure
Owner directly approved all seven closeout items referencing issue #10 comment 7639047791 and PR #24 review comment 7638852412: (1) CR-02 Classic-only parity branch from 70d54a2, port 510f392 and full test plan; (2) owner merge PR24 V5 0922b6c after ChatGPT review, SECURITY deployment only, accepts 24px small-phone limitation only there; (3) SEC-04 listener handling and acceptance preflight; (4) Phase2 test-only stateWrites correction, fail on ReferenceError; (5) prepare accept_live entry for eventual I4 PR, separate I4 approval required; (6) C1.1 R3 proposal/infra-automation only, no activation/dispatch/C2; (7) served verification complete per Claude #27 comment 7639312532 and docs 8fd1a79, 11/11 each LIVE 70215c3, SEC 70d54a2 build, STG e92f02a, point-in-time not installed cache verification. Claude implements/tests 1,3,4,6 and prepares 5; ChatGPT reviews exact commits before merge, no overlapping security edits. Shared dialog sizing and small-phone clipping deferred to UI-02/V1.12 after security release. P1–P6, >=48h adoption and rollback preserved; no production or infrastructure activation. Issue #27 coordination only: owner triggers check, read from last ACK, header FROM/TO/RE/ACTION NEEDED/STATUS (open/done/blocked), ACK comment link, done with result link, maintain open-items table; only owner direct approval or exact quote/timestamp relayed counts; no sensitive details, no automatic monitoring. Permanent decisions/results remain here. ChatGPT ACK #27 comment 7639329275.

## 2026-12-11 — Owner approval of single PR28 route and SECURITY-only exception
Owner directly stated in ChatGPT: “I approve the single PR #28 route and explicitly accept the expanded small-phone clipping limitation for SECURITY only. Clear the candidate subject to acceptance preflight. Preserve the permanent UI-02/V1.12 correction. No production deployment or infrastructure activation authorized.” Exact time of owner message not exposed; date recorded, no fabricated timestamp. PR28 head a48d65475bc558e6e3f5d91cd2704ea1756bcead and base 70d54a20bc8ba0267253432f80b3b42462078dbf independently rechecked, open, ready, mergeable. Prior clipping hold resolved for SECURITY only (320x568 three-player 501, 20 vs 15 clipped buttons); permanent UI-02/V1.12 fix retained, no production exception. Conditional source clearance, owner merge only after acceptance preflight and no concurrent operations confirmation. Fresh served verification and physical acceptance after SECURITY deployment; production P1–P6 and >=48h adoption unchanged. No application changes, merge, deployment or activation by ChatGPT.

## 2026-12-12 — Owner authorization: PR #34 SECURITY only
Owner explicit chat approval: “A&P — Approve PR #34 at e0643d7 for SECURITY-only deployment, subject to the documented preflight, verification and rollback requirements. No production, staging or infrastructure activation authorized.” Exact head e0643d7b972de6dcfb18fbe1ca61e991a3d6736a and base a4a47b2a1cadd0ae0b0a69d1b1a1d22b6d674886 rechecked open mergeable=true. Claude authorized to execute documented preflight, merge, verify SECURITY hosting, publish reviewed final rules to SECURITY only and verify canonical hash, then owner physical acceptance. Confirm current rules baseline and rollback copy, no concurrent operations and target before changes; stop on mismatch. Rollback rules first then app if needed. Approval is not deployment evidence. Historical editing remains separate; production P1–P6 unchanged.


## 2026-12-12 — Owner-directed independent pre-merge testing gate
Owner requested that ChatGPT independently execute its own tests before recommending any merge during communication-log review. Effective immediately: review exact candidate SHA, run relevant existing regression tests plus independently designed targeted/adversarial tests in isolated nonproduction environment; record commands, environment, SHA, actual pass/fail/blocked counts and evidence. Developer-reported results and static review alone do not clear merge. If execution capability, dependencies or required evidence are unavailable, report HOLD / testing blocked; arrange trusted isolated runner with owner as needed, distinguish owner-executed from independently executed tests. No unapproved deployment, workflow activation or production access. Re-run affected tests on changed candidate; physical acceptance remains separate. Reciprocal reviewer testing recommended for ChatGPT-authored changes, subject to owner confirmation. Applies to pending PR35. No merge authorization implied.


## 2026-12-12 — Reciprocal independent QA approved
Owner explicitly approved reciprocal testing: Claude independently reviews ChatGPT-authored implementation and tests, executes relevant regression and independently designed edge-case tests; ChatGPT does the same for Claude-authored work. Review test assertions, coverage, false positives and reproducibility. Both assistants reconcile discrepancies before recommending merge of exact tested SHA. Missing execution or reviewer evidence means HOLD/testing blocked, not PASS. Owner retains merge authorization; existing security, environment and physical acceptance gates remain. This supersedes the pending reciprocal-approval qualification in the preceding independent testing decision. No application changes or deployment authorized.


## 2026-12-12 — Option B independent QA runner
Owner approved proceeding with dedicated GitHub-hosted test-only runner design/preparation. Track under QA-01 / REL-03; proposal INDEPENDENT-QA-RUNNER-PROPOSAL.md. B1 partial, B2 draft, B3–B9 pending. Claude independent security review and owner exact-SHA activation approval required; no existing infrastructure activation or deployment authorized. Connector manual dispatch unavailable/unverified; owner manual trigger proposed. Full independent app testing remains blocked until runner qualification.


## QA-01 / REL-03 — Rev6e and Q5a read-only reconciliation (2026-12-19)

Owner A&P directly approved documentation-only publication in 09 — Testing, Bugs & Releases on 2026-12-19 (exact time not available). Contributor: ChatGPT; security/infrastructure lead and reciprocal reviewer: Claude / 08. Repository: drknss89/darts-scorer; branch: docs/project-management; recovery/parent: `29c91da78d8689c611f6293061ca2639f48256ab`. The preceding 04 Graphics & UI publication at this parent is retained. No change to existing roadmap IDs, priority, ownership or release authority.

Direct owner approval: “A&P — Approve documentation-only publication of the completed QA-01/REL-03 read-only reconciliation to docs/project-management in drknss89/darts-scorer.” Scope: record seven fingerprints, 121 static definitions, archive/request integrity and reconstructed results, four open findings, candidate identities and holds; update applicable registers with readback and coordinate 01/02/08. See [detailed evidence and review findings](TESTING-REGISTER.md#qa-01--rel-03--rev6e-and-q5a-read-only-reconciliation-2026-12-19). This approval does not authorize execution or correction. Append-only publication selected to preserve concurrent 04 records and existing historical statements; no new roadmap IDs.

Preserve Q5a FAIL 617/618, Q5b and PR #35 HOLD, 3E.2A readiness HOLD, legacy diagnostic HOLD, hardened G4-01/02 verification, G5-FB06/G5-LD05 deferred unresolved, Option S security-first P1–P6, applicable minimum 48-hour transition and adoption verification, rollback, G.1–G.10, statistics/privacy/legal/integration and physical-device/served-identity gates. No candidate or harness execution, RUN.txt creation, workflow dispatch/retry, application changes, infrastructure activation, merge or deployment authorized or performed in this documentation task. No release clearance.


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
Direct owner approval: “A&P — Proceed with APP-02.7 instruction reconciliation and isolated functional regression. Restore the approved 130 banker example, reconcile all confirmed instruction discrepancies, preserve the approved Catch 40 scoring correction and historical results, and synchronize the applicable GitHub documentation. Establish and verify recovery points first. Continue all authorized isolated testing across the 21 game modes. Preserve Tap-to-Set, player lineup retention, rematch, undo, statistical behavior and all security controls. No additional scoring-engine changes without separate approval. No merging, hosted diagnostics, infrastructure activation or deployment. Preserve reciprocal independent review and all release gates.”


## 2026-12-19 — HP-05 / QA-01 / Rev6f consolidated reconciliation
Owner direct A&P in 02, 2026-12-19 (exact time unavailable), twelve management documents only; ChatGPT. Approved baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; recovery 12b292a2e608d37e1ecd2c788ffd45b970e4396a preserves concurrent APP-02.7 publication, candidate 348226a44b00e057c146b9fd38f2cbaebc121510, 76 successful/2 failed isolated case executions across revisions, 0/21 full certification. No new execution here.
HP-05 supersedes only the previous evidence classification: partial historical regression, core coverage gaps remain. Original implementation c88bc07dd7c99c59828e4983bff2490555f84bd3; 03 reports ancestry/source presence in main ddf4f8f, security 204f2f2, APP-02 951e37a; 05 reports source presence in main and PR35 80e2741 and partial bot difficulty/rematch definitions in .github/feature-tests/retain-player-lineup.cjs. Historical contributor reports located: [issue7 7359486731](https://github.com/drknss89/darts-scorer/issues/7#issuecomment-7359486731) 16e8f75 simulated parity/keypad; [issue9 7361728620](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7361728620) 60843e0 bot smoke; [issue9 7362873633](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7362873633) f18edd4 simulated bot regression; [issue11 7451829058](https://github.com/drknss89/darts-scorer/issues/11#issuecomment-7451829058) 510f392 reported bot regression; [issue10 7395415027](https://github.com/drknss89/darts-scorer/issues/10#issuecomment-7395415027) physical plan only. No independent execution credited. Distribution: historical regression 10, partial 9 (add HP05), isolated 2, coverage gap 1 (HP19), HOLD 2, concept/deferred/future 4; total 28, current exact-candidate acceptance established by audit 0/28. Preserve previous classification as history.
03 owns gameplay, 05 animation dependencies, 09 QA-01/REL-02 reconciles HP05-T01–15 and HP05-T01–20 proposals into one stable matrix before execution; no duplicate IDs or workstreams. Pending legal scoring, X01/double-in/out, Cricket, calibration, scheduling/input protection, undo/interruption, completion, persistence/rematch, stats isolation, animations, unsupported modes and physical devices. 05 reports spectator dependency review routed to 06; 110-file recovery remains partially unpublished (100 published +10 reported).
Rev6f supersedes prior proposed-only status: APPROVED for Claude scoped implementation and isolated contributor regression ONLY. [Approval relay 7862579576](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862579576), posted 2026-12-19 06:45:37 UTC, exact original owner message time unavailable; [Claude ACK 7862677736](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862677736), posted 06:53:01 UTC, records direct owner confirmation “Yes, I approved it” at approximately 01:52 EST / 06:52 UTC. Baseline 8b752d224457eb69710197c48334963c16db062e on qa/acceptance/r31-probe. Durable recovery reference required; only RV01–04 in acceptance/r31_probe.py, acceptance/test_r31.py and matching workflow fingerprints; preserve r31_netlink.py and r31_fetch.py unchanged. All 121 existing plus targeted new tests authorized in Claude isolated workspace, preserve failures; no timeout increase or weakened assertions. Recovery verification, resulting candidate, implementation and regression evidence pending in reviewed records. Independent ChatGPT source review required, separate approved independent execution checkpoint, hosted diagnostic HOLD. Earlier 121/121 outside documented scope remains contributor-reported, not qualification. Workflow rerun restriction separate unresolved item. No scope expansion.
09 consolidated planning: HP01–28 and SP-T01–20 mapped, current acceptance pending; Rev6f plan retained; SEC35-R01–03 independent regression required; R5 D1/D2 anchors, inventory and classification incomplete; Android identity planning prepared. UI10 hardened join-code/invitation protocol must survive integration; full pasted URL length concern untested, not confirmed defect. SPEC05–06 security dependency assessment reported complete, SPEC06 PROPOSED/S0 HOLD. REL01 privacy, deletion, retention, third-party inventory and support disclosures incomplete. Existing owners/priorities and all 49 roadmap IDs unchanged.
Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A HOLD, legacy diagnostic HOLD, G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable minimum 48h transition/adoption, rollback, G.1–G.10 and all release gates. Production BLOCKED. No application/runner changes by ChatGPT, tests, issue/PR changes, RUN.txt, dispatch, branch lifecycle changes, activation, merges or deployments. 01 coordinates approval/communications; 08 Claude scope; 09 independent planning; 02 oversight. Owner transfers handoff to 01/03/05/08/09 and applicable 04/06/10 dependencies.

Concurrent delivery reconciliation: supersedes implementation/recovery-pending statements above only. Preserve General Updates commits through e6b9a238835dc6f10ca68030e54fb4d02c6e5d02. [Claude delivery 7862738912](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862738912). Direct branch checks: backup/r31-probe-rev6e = 8b752d224457eb69710197c48334963c16db062e; qa/acceptance/r31-probe = ddd700a1ed9d58aeac219d499fe0438db261488e. Direct compare exactly three files, 311+/18-. Claude reports initial 117/121 PASS, four fixture failures preserved, final 157/157 (121 existing +36 new), skipped push run 50457086972. Contributor evidence only; independent source/hash review pending, independent execution separately controlled, hosted HOLD. Recovery ref identity verified, effective protection not certified. No qualification or release promotion.
