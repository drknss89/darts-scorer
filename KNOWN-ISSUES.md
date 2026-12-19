# Known Issues

## Current reconciliation — 2026-12-17 (DOC-01)

Owner approved documentation-only publication (A&P). ChatGPT, 02 — Master Roadmap. Recovery baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. All 49 IDs and numbered ownership preserved. Latest verified source heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; APP-02 951e37a7b03403d58887bc6e6d93a54bbdab41ae; probe 8b752d224457eb69710197c48334963c16db062e. Source identity only, not current served verification.

- QA-01/REL-03 (09/08): PRs 36/40/41 merged; runner implementation is not qualification. Rev6e Claude-reported 121/121 offline; prior ChatGPT targeted 32/32 executions (one duplicate vector), not full suite. Earlier rev6c/6d unsupported execution claims excluded. See [review](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7758170218). Exact raw fingerprints, full-suite evidence and fresh exact-SHA owner authorization required before hosted diagnostic. Q5a FAIL 617/618; Q5b and PR35 HOLD. PR34 merged; PR35 unmerged at 80e2741fd6a4052146b7a704810d7a5ccbae1902.
- UI-01/02/04, UI-05/ANIM-01 (04/05/09): 3E.2A offline readiness withheld. Prior host regression 10/10, independently reviewed archive 37/37 entries, enumerated historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending. Claude review requested; no candidate execution. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Preserve local recovery evidence, G5-FB06/G5-LD05 deferred unresolved, legacy diagnostic hold and hardened G4-01/02 verification.
- APP-02 (03): 687 isolated checks recorded, not full gameplay acceptance; recovery c2e0fd7; all-game matrix, browser, persistence, statistics, multiplayer and Claude independent review pending. UI-03 dependency review only before isolated work.
- DOC-01.3 label creation complete per newer records (50 labels); classification DOC-01.4 separately controlled. Preserve SPECTATOR-DESIGN-SPECIFICATION.md (planning, SPEC-06 proposed) and STATISTICS-EVIDENCE-INVENTORY.md (55 proposed traceability requirements; STAT-01/REPORT-01 deferred, STAT-02 approved planning, FUT-03 proposed). No new feature approvals.
- Inventory at reconciliation: 70 branches returned, 10 open issues, five open PRs (#18/19/20/26/35). Preserve all; housekeeping proposals require approval. Issue27 migration notification 7795654030 latest returned at prior read; coordinate via 01 before overlapping work.

Option S, P1–P6, minimum 48h transition subject to adoption, rollback rules, reciprocal independent testing and G.1–G.10 remain mandatory. No new tests, application changes, merge, activation or deployment in this documentation task. Full historical conversation/PR/source reconciliation and served verification incomplete. Prior dated entries retained as history; this summary supersedes stale status statements only, not approvals. See ROADMAP.md, CURRENT-STATUS.md and assistant task registers for continuation.



## Confirmed — Animation lifecycle

Evidence: Step 9D.2J.5B.

- Maximum animation survives undo.
- Maximum animation survives a new match.
- Winner animation survives undo.
- Game Shot animation survives the next leg.
- Active and queued effects survive a new match.

All five reproduced in the representative 320x568,
three-player Classic configuration.

Normal scoring and layout remained functional afterward.
Natural engine cleanup eventually completed.

## Visual findings — Correction or investigation pending

- Incomplete multiplayer scoreboard rows are left aligned.
- Crowded portrait history may show a partially clipped row.
- Classic compact statistics labeling needs review.
- WINNER title clipping on narrow portrait screens.
- Introductory animation text contrast needs review.
- Long inactive player names may truncate.

## Evidence limitations

Some screenshots were captured while effects were active.
Clean screenshot regeneration is required.

Earlier animation checks established candidate dispatch and
promise completion, not complete visual playback correctness.

Abandonment, settings changes, asynchronous race conditions
and peak animation title containment require further testing.

No R5 correction is marked complete.

## R5.06-F verification update

The five previously reproduced stale achievement animation
defects now pass targeted cancellation tests.

Status: corrected in representative browser testing.
Full acceptance remains pending.

Additional verification:
- Abandonment and preference changes.
- Asynchronous loading races.
- Online match replacement and remote undo.
- Halve-It score visibility and input cleanup.
- Killer Reaper compatibility.
- Independent settings previews and sound cancellation.
- Full regression and visual acceptance.

## R5.06-G.2 verification update

The five original stale achievement animation
defects now pass all 48 tested configurations.

Status: corrected across the tested local
multiplayer small-screen matrix.

Broader lifecycle and animation compatibility
acceptance remains pending.

## R5.06-G.3B — Individual animation cancellation

Status: confirmed, correction approved.

Disabling an individual active animation does not
immediately stop playback.

Reproduced with Maximum in two configurations.
Future disabled effects remain suppressed.

Correction requirements:
- Cancel matching active effect.
- Remove matching queued effects.
- Preserve unrelated active and queued effects.
- Prevent obsolete delayed requests after disable/re-enable.
- Preserve global cancellation behavior.

Mixed queues and delayed individual preference
changes require additional verification.

Halve-It cancellation remains a separate G.5 task.

## R5.06-G.3C.4 — Individual cancellation correction

Status: correction verified in original diagnostic cases.

Independent engine: 102/102.
Application regression: 96/96.

Both original individual active Maximum cancellation
failures now pass.

Expanded application preference-race and mixed-queue
verification remains pending before final acceptance.

Halve-It cancellation, Killer compatibility, online
lifecycle and preview isolation remain separate tasks.

## R5.06-G.3C.5 selective cancellation verification

No new defects identified in the 178-assertion suite.

Original individual Maximum cancellation failures
remain corrected in both representative configurations.

Expanded 48-configuration verification pending.
Online lifecycle, Halve-It, Killer, preview isolation,
sound and full regression remain separate tasks.

## R5.06-G.3D expanded verification

Selective cancellation correction passed all 4272
assertions across 48 small-screen configurations.

No new functional failures identified in this suite.

Larger-display compatibility is not established by
these results.

Outstanding acceptance:
- Online multiplayer lifecycle.
- Halve-It cancellation.
- Killer compatibility.
- Preview isolation and sound.
- Full functional regression.
- All-display compatibility.
- Physical-device testing.
- Visual acceptance.

Permissive local emulator rules are not security
acceptance. Security remains a separate workstream.

## R5.06-G.3 closure

Local animation lifecycle and selective preference
cancellation corrections accepted for tested scope.

The two historical individual Maximum cancellation
failures are corrected and remain documented.

Pending release acceptance:
- G.4 online multiplayer lifecycle.
- G.5 Halve-It cancellation.
- G.6 Killer compatibility.
- G.7 preview isolation and sound.
- G.8 full functional regression.
- G.9 all-display compatibility.
- G.10 physical-device acceptance.
- Outstanding visual inspection.
- Independent security acceptance.

G.3 closure does not authorize deployment.

## G.4 online lifecycle audit observations

The following are unconfirmed potential issues:

- G4-01: Older remote revisions may be accepted.
- G4-02: Concurrent client writes may conflict.
- G4-03: Reconnection may replay missed achievements.
- G4-04: Session termination may delay cancellation.

Reproduce through controlled runtime diagnostics before
implementing corrections.

Coordinate any synchronization protocol or security
changes with the security workstream.

Do not assume that rejecting older revisions alone
resolves concurrent writes.


### G.4B.2 harness blockers

- H-G4-01: Configuration declaration parsing. Corrected in R1.
- H-G4-02: Host initialization timeout. Root cause unresolved.
- H-G4-03: Incorrect relative rules path. R2.1 uses repository root.

These are harness blockers, not confirmed application defects.

### H-G4-04 — Test protocol incompatibility

The legacy small-screen candidate is being exercised against
the newer hardened database rules. Source-level incompatibility
is established, but the exact runtime failure remains unverified.

Do not weaken deployed rules or modify the security branch.

## Online test protocol incompatibility — confirmed

The legacy graphical candidate cannot establish an online
match using the tested final security rules. Runtime evidence
confirms database connectivity and a denied game-code lookup.

The application displays a generic connection notification
for this authorization failure.

This is a confirmed test-environment incompatibility.
It is not evidence of a new graphical regression.

Legacy functional testing will use the committed historical
staging rules in a disposable local emulator namespace.
Integrated security and functional acceptance remains required.

## Multiplayer test harness initialization

R3 initialization failure: resolved in R3.1.

The correction affected only the isolated test harness.
No new application defect was established by this failure.

Previously identified online lifecycle concerns remain
subject to targeted runtime testing.

## R5.06-G.4B.3 — Remaining verification

The tested normal scoring, turn ownership, spectator
scoring restrictions and authorized undo behavior passed.

Online animation lifecycle behavior remains unverified
because animations were disabled for this functional run.

Remote undo cancellation, reconnect behavior, stale
animation suppression, match transitions and session
termination remain scheduled for diagnostic testing.

Screenshot integrity has been established; visual
acceptance remains pending.

No new application defect was established by this run.

## 2026-12-11 — Added by Claude's independent synchronization review (read-only)
Details and evidence are in SYNCHRONIZATION-AUDIT.md, "Independent review — Claude".

**High:**
- **CR-05 (existing):** production database access-control exposure, previously recorded in #9/#10. It persists until SEC-05 production rollout. Details intentionally not repeated in this public file.
- **CR-02:** SECURITY (`70d54a2`) lacks Scoreboard Alignment and Automatic Scrolling, which LIVE has. A SECURITY→LIVE release without a port would regress LIVE.
- **CR-03:** a textual merge of the graphical branch into SECURITY silently brings in the staging Firebase config and disables email. Never merge wholesale.
- **CR-04:** the legacy-protocol online lifecycle concerns G4-01/G4-02 concern code that SECURITY replaces. Re-verify them on the hardened protocol rather than correcting the legacy paths.

**Medium:**
- **CR-08:** STAGING database rules state is undocumented; the last recorded state is transitional (2026-12-03).
- **CR-11:** the SECURITY Phase 2 suite's stale-revision assertions report "`stateDoc is not defined`" (four known false positives), so that check is not exercised. Also: the installed SECURITY app uses the production name and icons.
- **CR-11:** PR #24 tablet keypad clipping (B1) and the baseline 360×640 keypad clipping on SECURITY.

**Low:**
- STAGING root `/` served with `max-age=3600` (finding F7) is still live on 2026-12-11; SECURITY's configuration fixes it.
- After a wrong password, the email field is cleared (F8, pre-existing in production).

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.

## 2026-12-11 — Owner approval of single PR28 route and SECURITY-only exception
Owner directly stated in ChatGPT: “I approve the single PR #28 route and explicitly accept the expanded small-phone clipping limitation for SECURITY only. Clear the candidate subject to acceptance preflight. Preserve the permanent UI-02/V1.12 correction. No production deployment or infrastructure activation authorized.” Exact time of owner message not exposed; date recorded, no fabricated timestamp. PR28 head a48d65475bc558e6e3f5d91cd2704ea1756bcead and base 70d54a20bc8ba0267253432f80b3b42462078dbf independently rechecked, open, ready, mergeable. Prior clipping hold resolved for SECURITY only (320x568 three-player 501, 20 vs 15 clipped buttons); permanent UI-02/V1.12 fix retained, no production exception. Conditional source clearance, owner merge only after acceptance preflight and no concurrent operations confirmation. Fresh served verification and physical acceptance after SECURITY deployment; production P1–P6 and >=48h adoption unchanged. No application changes, merge, deployment or activation by ChatGPT.


## 2026-12-16 — Gameplay evidence reconciliation and D.2-A legacy diagnostic (HOLD)
Owner requested ongoing GitHub documentation. Local graphical base reported 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; modified candidate SHA256 index 23449276f9f15de5421013a54b84c9b4547a48e2cdafc0c95f54aaa492a93d74, engine fcebf11b95c1aa8c4ada6a986e3b8455f38e6f8ad5682fee8618f3188ed4b5c0, halveit 3807e241d3ddeb80b6b52b5a6a9af2e908a802821eacd30f063c6984b54cbaf8. Owner-executed local evidence reviewed: 21 manifests passed; historical G4C.3 225, C.4 239, C.5-C.1 239, C.2 158, identical 171, reverse R2 198 = 1230 recorded successful checks (not unique), 189 screenshots reported; C.4/C.1 distinct hashes; reverse original keypad selector and R1 nonexistent Dev.page harness failures preserved. D.1 inspection passed, not runtime acceptance. Six complete recovery directories match applicable manifests (18 files); initial R5 partial reference pending. G4C.3 screenshot integrity pending. D.2-A owner ran ChatGPT-designed extracted actual listener with mocked dependencies on Node22.22.1, /tmp/g4c5d2a-offline-diagnostic.log: two passes (older own revision rejected, newer remote accepted), two desired failures (remote rev9 overwrote rev11 score261 to501 and erased history while counter stayed11; identical rev12 reapplied, extra render/storage write). Exit0 means completion only. All three candidate checksums passed before/after. Mock fxContextChanged always true; invalidation count not real animation evidence. No browser/emulator run, application edit, merge or deployment. G4-01 reproduced in legacy listener simulation; duplicate processing observed, concurrency and hardened protocol unverified. IMPORTANT: recovered Dec11 owner CR-01/04 decision explicitly paused new legacy diagnostics and deferred G4C.5-D to hardened protocol. ChatGPT overlooked that hold when proposing D.2-A; preserve result but stop further legacy diagnostics/corrections. Do not override security-first Option S. Next: reconcile latest hardened candidate with Claude, plan hardened verification under existing approval gates; preserve local evidence, continue protocol-independent work only after dependency review. No new release authorization. Ubuntu commands requiring returned output should tee to named log and include separate PowerShell wsl cat /tmp/<log> | Set-Clipboard.


## Graphics & UI source reconciliation — 2026-12-19

Owner A&P authorized documentation-only publication of [GRAPHICS-UI-AUDIT.md](GRAPHICS-UI-AUDIT.md) and seven management record updates. ChatGPT, 04 — Graphics & UI; UI-01–04 and UI-08–11. Documentation recovery/parent: `f307e91f1f1dd96407d3e19eef879c7812575e0a`.

Open/review items (source observations, not newly reproduced defects): incomplete 01 multiplayer rows lack identified explicit final-row centering; published Cricket renderer is not approved 3+ player/team Option 2; actual 44px target area overlap/hit-testing unverified; PR26 historical Halve-It next-row limitations and Shanghai toolbar ellipsis require exact-candidate reconciliation; small-phone typed-total keypad clipping and shared dialog sizing remain permanent corrections (SECURITY-only exception not production acceptance); V2 absent from inspected main/SECURITY presentation; long names, text scaling, current/next row, checkout priority, custom-color contrast and overflow require final regression. Home/setup/settings source similarities do not prove complete acceptance; no rebuild indicated without verified gap. Local R5 source/recovery/evidence incomplete, 3E.2A readiness withheld. Preserve prior defect statuses, G4 hardened verification, G5-FB06 residual overlay and LD05 abort listener retention deferred unresolved, original issue25 references and explicit pre-public-release disposition. Preserve Option S (security first), P1–P6, the applicable minimum 48-hour transition subject to adoption verification, rollback requirements, G.1–G.10, reciprocal independent review/testing, exact-candidate owner approvals, 3E.2A offline readiness HOLD, Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD and G5-FB06/G5-LD05 deferred unresolved. No release gate is waived.


## QA-01 / REL-03 — Rev6e and Q5a read-only reconciliation (2026-12-19)

Owner A&P directly approved documentation-only publication in 09 — Testing, Bugs & Releases on 2026-12-19 (exact time not available). Contributor: ChatGPT; security/infrastructure lead and reciprocal reviewer: Claude / 08. Repository: drknss89/darts-scorer; branch: docs/project-management; recovery/parent: `29c91da78d8689c611f6293061ca2639f48256ab`. The preceding 04 Graphics & UI publication at this parent is retained. No change to existing roadmap IDs, priority, ownership or release authority.

See [detailed evidence and review findings](TESTING-REGISTER.md#qa-01--rel-03--rev6e-and-q5a-read-only-reconciliation-2026-12-19).

R31-RV-01 filesystem errors during profile-removal verification/negative controls; R31-RV-02 execution versus cleanup deadline; R31-RV-03 initial snapshot validation/manual acceptance; R31-RV-04 unexpected/duplicate output records. All OPEN/PENDING disposition under existing QA-01/REL-03 and SEC dependencies; not confirmed runtime defects, no new roadmap IDs. 08/Claude to review and document disposition; 09 independently reconciles. Q5a archived evidence integrity PASS, original test FAIL unchanged; raw individual assertion logs unavailable. No retry or waiver.

Preserve Q5a FAIL 617/618, Q5b and PR #35 HOLD, 3E.2A readiness HOLD, legacy diagnostic HOLD, hardened G4-01/02 verification, G5-FB06/G5-LD05 deferred unresolved, Option S security-first P1–P6, applicable minimum 48-hour transition and adoption verification, rollback, G.1–G.10, statistics/privacy/legal/integration and physical-device/served-identity gates. No candidate or harness execution, RUN.txt creation, workflow dispatch/retry, application changes, infrastructure activation, merge or deployment authorized or performed in this documentation task. No release clearance.


## 2026-12-19 — UI-05 / ANIM-01 animation evidence publication

Owner direct A&P, 2026-12-19 (exact timestamp unavailable), conversation 05: “Approve UI-05 / ANIM-01 documentation-only publication.” Scope: sanitized inventory and eight management updates, latest branch verification, recovery point, preservation of concurrent work and readback; coordinate 01/02. ChatGPT contributor; Claude reciprocal reviewer pending readiness. Repository drknss89/darts-scorer; branch docs/project-management; recovery/parent cd3e71f5109c625a7f98a11979799d6417767c48.

See [ANIMATION-EVIDENCE-INVENTORY.md](ANIMATION-EVIDENCE-INVENTORY.md).

Historical/source observations, not newly reproduced defects: 25 registered IDs, 20 dedicated/grouped V2 non-Halve paths, four generic fallbacks (high, elite, madhouse, bust). Original individual approved previews incomplete; Winner fireworks and bust split outstanding. Preserve Halve-It ceil/geometry and installed module, Danger Heart V2, turn transitions, Motown guards, API and approved artwork. Reaper V10 still, six V3–V8 prototypes, five nine-panel sheets and five Dreamina review videos recovered. Purple reference retained, later blue correction outstanding; left-hand behind orb, natural wrist, dynamic number retained until capture, six seconds 1920×1080 minimum 30 preferred 60fps; 360-frame target not located. Video metadata ~5.06s 720p ~24.12fps 121 frames, not final. Separate approved sound assets not located; oscillator preference and preview isolation preserved; audio quality/sync NOT TESTED.

FB06 residual overlay and LD05 listener retention deferred unresolved; no closure. Preserve historical WINNER clipping, title overlap, lifecycle/preview race and replacement visibility concerns.

Preserve all 49 roadmap IDs, ownership, priorities, approvals and recovery points; Option S security-first, P1–P6, applicable minimum 48-hour transition subject to adoption verification, rollback, G.1–G.10, reciprocal independent review/testing, exact-candidate owner acceptance and statistics/privacy/legal/integration/physical-device/served-identity gates. 3E.2A readiness HOLD (D1/D2 anchors, inventory, classification and Claude review pending), Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved. Rev6e conditional preflight only; Rev6f proposed not approved. No candidate/harness execution, new tests, RUN.txt, workflow dispatch/retry, application edits, raw asset uploads, issue/PR changes, branch lifecycle changes, infrastructure activation, merges or deployments.


## QA-01 / REL-03 — Rev6f proposed regression and evidence acceptance (2026-12-19)

Owner directed documentation reconciliation and preparation only in 09 — Testing, Bugs & Releases, 2026-12-19 (exact approval time unavailable). ChatGPT independent reviewer; 08/Claude security/infrastructure lead. Recovery parent `14d250582d63fce9fdf3cbed6e1831ce4ebe31cb`; retain intervening Animations & Sound publication. Baseline `qa/acceptance/r31-probe` at `8b752d224457eb69710197c48334963c16db062e` verified unchanged. [Claude disposition and migration ACK](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862120403) (06:10:36Z); [ChatGPT ACK](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862165895) (06:12:47Z). Rev6f PROPOSED, not approved or implemented; no candidate SHA yet. No new execution authorized.

See [Rev6f regression and evidence acceptance](TESTING-REGISTER.md#qa-01--rel-03--rev6f-proposed-regression-and-evidence-acceptance-2026-12-19).

Independent source reconciliation confirms RV01 profile lexists fail-open and RV04 ambiguous record acceptance; RV02 cleanup timing/budget gap and RV03 initial snapshot semantic gap confirmed. All four OPEN, correction proposed, runtime reproduction/correction NOT TESTED. No closure from Claude disclosure. Historical hosted run 49704976996 FAIL at 7b7ff5e7c1517c23657f6b80fb260a833cdac78b remains separate. 08 to resolve scope details and propose Rev6f; 09 independently reviews exact candidate and tests only when separately authorized.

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
Missing 130 banker example and contextual discrepancies corrected; acceptance pending. Two test-expectation failures reconciled; no scoring defect or issue closure.


## 2026-12-19 — HP-05 / QA-01 / Rev6f consolidated reconciliation
Owner direct A&P in 02, 2026-12-19 (exact time unavailable), twelve management documents only; ChatGPT. Approved baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; recovery 12b292a2e608d37e1ecd2c788ffd45b970e4396a preserves concurrent APP-02.7 publication, candidate 348226a44b00e057c146b9fd38f2cbaebc121510, 76 successful/2 failed isolated case executions across revisions, 0/21 full certification. No new execution here.
HP-05 supersedes only the previous evidence classification: partial historical regression, core coverage gaps remain. Original implementation c88bc07dd7c99c59828e4983bff2490555f84bd3; 03 reports ancestry/source presence in main ddf4f8f, security 204f2f2, APP-02 951e37a; 05 reports source presence in main and PR35 80e2741 and partial bot difficulty/rematch definitions in .github/feature-tests/retain-player-lineup.cjs. Historical contributor reports located: [issue7 7359486731](https://github.com/drknss89/darts-scorer/issues/7#issuecomment-7359486731) 16e8f75 simulated parity/keypad; [issue9 7361728620](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7361728620) 60843e0 bot smoke; [issue9 7362873633](https://github.com/drknss89/darts-scorer/issues/9#issuecomment-7362873633) f18edd4 simulated bot regression; [issue11 7451829058](https://github.com/drknss89/darts-scorer/issues/11#issuecomment-7451829058) 510f392 reported bot regression; [issue10 7395415027](https://github.com/drknss89/darts-scorer/issues/10#issuecomment-7395415027) physical plan only. No independent execution credited. Distribution: historical regression 10, partial 9 (add HP05), isolated 2, coverage gap 1 (HP19), HOLD 2, concept/deferred/future 4; total 28, current exact-candidate acceptance established by audit 0/28. Preserve previous classification as history.
03 owns gameplay, 05 animation dependencies, 09 QA-01/REL-02 reconciles HP05-T01–15 and HP05-T01–20 proposals into one stable matrix before execution; no duplicate IDs or workstreams. Pending legal scoring, X01/double-in/out, Cricket, calibration, scheduling/input protection, undo/interruption, completion, persistence/rematch, stats isolation, animations, unsupported modes and physical devices. 05 reports spectator dependency review routed to 06; 110-file recovery remains partially unpublished (100 published +10 reported).
Rev6f supersedes prior proposed-only status: APPROVED for Claude scoped implementation and isolated contributor regression ONLY. [Approval relay 7862579576](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862579576), posted 2026-12-19 06:45:37 UTC, exact original owner message time unavailable; [Claude ACK 7862677736](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862677736), posted 06:53:01 UTC, records direct owner confirmation “Yes, I approved it” at approximately 01:52 EST / 06:52 UTC. Baseline 8b752d224457eb69710197c48334963c16db062e on qa/acceptance/r31-probe. Durable recovery reference required; only RV01–04 in acceptance/r31_probe.py, acceptance/test_r31.py and matching workflow fingerprints; preserve r31_netlink.py and r31_fetch.py unchanged. All 121 existing plus targeted new tests authorized in Claude isolated workspace, preserve failures; no timeout increase or weakened assertions. Recovery verification, resulting candidate, implementation and regression evidence pending in reviewed records. Independent ChatGPT source review required, separate approved independent execution checkpoint, hosted diagnostic HOLD. Earlier 121/121 outside documented scope remains contributor-reported, not qualification. Workflow rerun restriction separate unresolved item. No scope expansion.
09 consolidated planning: HP01–28 and SP-T01–20 mapped, current acceptance pending; Rev6f plan retained; SEC35-R01–03 independent regression required; R5 D1/D2 anchors, inventory and classification incomplete; Android identity planning prepared. UI10 hardened join-code/invitation protocol must survive integration; full pasted URL length concern untested, not confirmed defect. SPEC05–06 security dependency assessment reported complete, SPEC06 PROPOSED/S0 HOLD. REL01 privacy, deletion, retention, third-party inventory and support disclosures incomplete. Existing owners/priorities and all 49 roadmap IDs unchanged.
Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A HOLD, legacy diagnostic HOLD, G4-01/02 pending, FB06/LD05 deferred unresolved, Option S, P1–P6, applicable minimum 48h transition/adoption, rollback, G.1–G.10 and all release gates. Production BLOCKED. No application/runner changes by ChatGPT, tests, issue/PR changes, RUN.txt, dispatch, branch lifecycle changes, activation, merges or deployments. 01 coordinates approval/communications; 08 Claude scope; 09 independent planning; 02 oversight. Owner transfers handoff to 01/03/05/08/09 and applicable 04/06/10 dependencies.

Concurrent delivery reconciliation: supersedes implementation/recovery-pending statements above only. Preserve General Updates commits through e6b9a238835dc6f10ca68030e54fb4d02c6e5d02. [Claude delivery 7862738912](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7862738912). Direct branch checks: backup/r31-probe-rev6e = 8b752d224457eb69710197c48334963c16db062e; qa/acceptance/r31-probe = ddd700a1ed9d58aeac219d499fe0438db261488e. Direct compare exactly three files, 311+/18-. Claude reports initial 117/121 PASS, four fixture failures preserved, final 157/157 (121 existing +36 new), skipped push run 50457086972. Contributor evidence only; independent source/hash review pending, independent execution separately controlled, hosted HOLD. Recovery ref identity verified, effective protection not certified. No qualification or release promotion.


### APP-02.7 Batch D and Catch40 prompt correction — 2026-12-19
Owner returned BATCH D COMPLETE for exact 348226a44b00e057c146b9fd38f2cbaebc121510, clean checkout, Playwright 1.65.2 / Chromium 159.0.8154.6. 501 Tap-to-Set 501→321, complete match (180/180/101/40, 10 darts, 150.3 average, first9 153.7, two 180s, 40 checkout, 100% 1/1), local record stats/history, undo removes completed record, recompletion no duplicate, rematch names/order/no-stats/owner exclusion, reload/session persistence PASS. Catch40 37 two-dart targets 61–97 PASS, 98 in three =2, undo and 98 in two =3, 99 in three =3, all40 targets/120pts/81 darts, completed record undo/recompletion/reload PASS. Both modes zero uncaught errors. Runtime prompt omission reproduced (99 not mentioned): wording FAIL, not scoring failure. D harness PASS did not require prompt wording PASS. Owner-reported synthetic browser evidence only; no live Firebase/career writes, email, animation or independent execution. Counts overlap; no combined unique total. Preserve B2/C and historical preflight24, contributor76 successes/2 original FAIL, historical687 separately.
Existing APP-02.7 A&P explicitly reconciles all confirmed instruction discrepancies, no additional scoring-engine changes. Under that scope ChatGPT verified recovery backup/app-02-7-batch-d-20261219 = 348226a44b00e057c146b9fd38f2cbaebc121510 before text-only correction. New isolated feature/app-02-game-instructions candidate b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, parent 348226a, tree 8a3f94784e2c773237104b6c1daf7dfad1aed208, index blob 08be7e4784dc5a0515704bcf0a1098237cc50269. Exactly one line replacement index.html L4125: 'Total darts decide the points: 2 = 3 pts, 3 = 2 pts (3 pts for 99), 4–6 = 1 pt.' Retained total-darts distinction from current visit. Exact readback equals baseline with this single replacement, 3 inline scripts compile, one-file diff, parent and non-force ref verified. Initial verification script hit missing connector parents field before ref update; corrected using Git commit metadata; no app test failure. Scoring, controls, registry, rulesFor and other bytes unchanged. Prompt correction implemented/source-verified, runtime retest PENDING; do not transfer D PASS to new SHA as executed evidence. Next E: owner-assisted isolated corrected prompt and 98/99/120 regression; then remaining 19 modes' complete-game browser paths and variants, stats/teams, historical features and reciprocal review. Full certification 0/21; no merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Rev6h independent source/hash review reported by 08 in #42 7870380932, full tree/mode and independent execution pending; no overlapping work or new authority.


### APP-02.7 Batch E — corrected prompt browser PASS (2026-12-19)
Exact corrected feature/app-02-game-instructions candidate b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba confirmed at remote head and owner detached worktree /tmp/dartfusion-app02-7-E-pOSQHE. Parent 348226a, one insertion/one deletion index.html, clean checkout. Owner returned E COMPLETE, Playwright1.65.2/Chromium159.0.8154.6, 11 lineup +12 rematch +1 profile preparation PASS on corrected SHA, separate from prior preflight. Catch40 targets61–97 37/37, exact corrected checkout prompt, cancel preserves saved state, 98 three=2, 99 three=3, 40/40/120pts/81 darts, completed undo/recompletion without duplicate/local record persistence PASS, zero uncaught page errors. Prompt defect resolved and owner runtime-verified; preserve original D wording FAIL and D scoring PASS on 348226a. No new application changes. Owner-executed synthetic local browser only, no live service/independent review; no summed unique counts. Prior B2/C and D retained at 348226a, not rerun on b1a373a except Catch40 and preflight. Complete-game coverage across revisions 2/21, exact corrected SHA 1/21; full certification 0/21. Next F: exact corrected SHA X01 101/301/501/601, Medley 501/Cricket/deciding bull-off, Cricket points and Cut-Throat completion/records; remaining modes, variants, stats/career, device, hardened integration, reciprocal review and owner acceptance pending. No additional scoring changes, merge, hosted diagnostics, activation or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 retained. Both logs scanned; no new 03-directed messages after #42 7870419383/#27 7870281555; no new authority.


### QA-01 / REL-03 / SEC-01–05 — Rev6h independent offline regression PASS (2026-12-19)
09 ChatGPT independently executed the owner-approved isolated suite on exact 357e6901b2f22f133c85861ae7eb0c55a245f1f7. Owner wording relayed [#42 7870417017](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870417017); original timestamp corroborated 11:17:45 EST. Candidate parent/recovery Rev6g f6793be2625403399061a4c4add4fa5d649e9430 and Rev6f ddd700a1ed9d58aeac219d499fe0438db261488e, untruncated five-file trees 100644, all five raw SHA-256 each, exact Git object and clean detached shallow checkout, offline unprivileged isolation and postflight PASS. 190/190 independent tests (19.736s, exit0); exact ten Rev6h controls against isolated unchanged Rev6g: five expected failures (four RV04-A, one RV04-B), five passes, zero errors/skips; test exit1 expected, wrapper exit0. Full sanitized logs, fingerprints, preflight tooling failures/corrections (no candidate executed until isolation PASS), all five negative failure tracebacks and limitations: [R31-REV6H-INDEPENDENT-OFFLINE-REGRESSION.md](R31-REV6H-INDEPENDENT-OFFLINE-REGRESSION.md). Claude contributor 190/190 and earlier historic failures separately retained; no hosted qualification. 08 evidence review pending; 01 coordinate separate owner decision only after review; 02 reconcile roadmap, R31-R01 separate unresolved. No candidate edits, privileged probe, RUN.txt, hosted diagnosis, dispatch/retry, merge, integration, activation, Firebase/app or deployment. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy HOLD, Option S/P1–P6/transition/adoption/rollback/G.1–G.10 and all release gates retained. APP-02.7 E/F owner browser message #42 7870484807/7870545660 acknowledged: 8/21 exact corrected b1a373a7 paths, 13 remain, full certification 0/21; 03 owns G, no duplicate execution.


## 2026-12-19 — 09 R31-R01 Rev6i independent offline checkpoint
Owner A&P 11:58:36 EST corroborated; #42 7871023637 / ACK 7871093503. Exact candidate e2200468ec4656d2204aa552bbac618ab295c952, qa/acceptance/r31-probe; parent/recovery 357e6901b2f22f133c85861ae7eb0c55a245f1f7. Full tree, 5 regular files, raw hashes, four acceptance files unchanged, clean unprivileged isolated shallow checkouts, all refs pre/post PASS. Independent workflow 42/42 PASS; baseline 27 expected failures/15 passes, exact nine structural + eighteen fragment assertion mismatches (MSG unbound, not proof of behavioral bypass); unchanged acceptance 190/190 PASS, 20.103s; postflight PASS. Evidence and logs [R31-REV6I-INDEPENDENT-OFFLINE-REGRESSION.md](R31-REV6I-INDEPENDENT-OFFLINE-REGRESSION.md). Security 08 independent disposition PENDING; 01 coordinates any separately authorized hosted diagnostic, 02 reconciles roadmap. Historical rerun prohibition and single-use consumption preserved; no RUN.txt, real probe, hosted dispatch/retry, candidate edits, force-push, ruleset, integration, merge, activation, deployment. APP02 J/K owner synthetic evidence acknowledged, 29 complete scenarios/21 distinct modes, full certification 0/21; Claude reciprocal source PASS #27 7870873649, separate execution not authorized here; 03 owns L. Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, Option S/P1–P6/transition/adoption/rollback/G.1–G.10 and release gates.


## 2026-12-19 — 09 Rev6i hosted independent evidence disposition
08 accepted scoped offline evidence (#42 7871195121), single-use hosted A&P original 12:13:00 EST corroborated (#27 7871262150; Claude direct confirmation ~12:15 EST), owner trigger 573b5bf3adead5a60faaa913c1567292d84d99e0 exact sole parent e2200468ec4656d2204aa552bbac618ab295c952, sole added RUN.txt. Approval SPENT. Run50516734285 job155872809699 attempt1 FAIL exit1; independent log/record SHA256 match contributor; trigger tree all five unchanged + RUN.txt, seven raw hashes PASS; 190/190 hosted acceptance (19.800s), printed24 PASS/2 FAIL/0 UNVERIFIED, both browser timeouts zero bytes/null/main_exited false/EOF false; final exit0 after cleanup not timely exit; zero live survivors/escaped, zombies11/22, outer namespace zero. Prior Rev5 timeout symptom independently corroborated, exact cause unknown; source confirms stderr discarded and fresh profile HOME already configured. 08 failure disposition #42 7871448776 independently corroborated; no 09 execution, no retry, no qualification or allowlist. Evidence [R31-REV6I-HOSTED-INDEPENDENT-EVIDENCE-REVIEW.md](R31-REV6I-HOSTED-INDEPENDENT-EVIDENCE-REVIEW.md). 08 primary proposes source-only diagnosis/diagnostic design separately if warranted, 01 coordinates owner approval; 02 reconciles. Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, historical rerun prohibition, single-use consumption, Option S/P1–P6 and all gates. No app/Firebase/merge/integration/activation/deployment. APP02.7 L3/3 owner synthetic PASS; Claude reciprocal independent offline approved #27 7871443889/#42 7871461410, exact candidate/baseline; execution delivery PENDING; 09 QA review upon delivery, no duplication; full certification0/21.


### 2026-12-19 — GAME-01 / HP-08 checkout-route priority and isolated release assessment
Owner directed prioritizing exact original checkout list and expedited LIVE without unrelated feature dependencies, while preserving all gates; no substitutions or preferred-double settings. 03 primary; 01/02/08/09 coordination. [GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md](GAME-01-EXACT-CHECKOUT-RELEASE-PLAN.md) records source audit 12 exact branch heads all identical checkout solver and both display callers; main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG 1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC 204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; source only, served/physical NOT TESTED. Recovered historical guest-neutral requirement and Dec19 context of photographed41–170 list, but actual images/transcription/original row approval not recovered after context, Library and GitHub search. Request owner resupply; BLOCKED on exact list acceptance, no guessed routes. Proposed immutable ordered display-only lookup, preserve checkout solver, bot, scoring, validation, stats, rules and other controls; branch/recovery refs proposed, not created; exact tests T01–07 and independent QA. Option S security-first currently BLOCKED for production, isolated patch technically feasible only after 08 policy disposition and all applicable gates; no exemption assumed. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, all P1–P6/transition/adoption/rollback/G1–10 retained; Rev6i hosted FAIL, spent, no retry. APP02 separate independent offline execution now Claude ACK [7871566872](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871566872) owner confirmed approximately12:35 EST; execution delivery pending, no duplicate testing. 03 only relevant receipt; #42 through7871553422, #27 through7871610112. No scoring, application, test execution, branch creation, merge, hosted workflow, activation or deployment. Management parent 47c0ff20d0315eeaef77cc184e973293c8d2e414. Next recover owner list and obtain coordinated security/QA dispositions and exact implementation authorization.


### 2026-12-19 — GAME-01 replacement chart accepted; source data ready
Owner supplied three Winmau/PDC checkout-table screenshots (two enlargement views + overview) and stated exactly "Not the original one I provided but it will work all the same" (exact timestamp unavailable). [GAME-01-CHECKOUT-TABLE-V1.md](GAME-01-CHECKOUT-TABLE-V1.md) is the authoritative ordered replacement list, not recovered original historical chart. Source-only approval clears missing-list blocker, not implementation/release gates. 123/123 data route arithmetic/legal token/final double and coverage checks PASS (59 two-dart +64 three-dart), seven expected bogeys, zero duplicate/invalid/missing legal rows. Current main ranking comparison model from read-only exact source: 71 changed, 52 identical; five deliberate longer recommendations 50,101,104,107,110 retained exactly. No candidate/browser/independent tests yet. No alternatives on chart, no preferred-double settings, no source design copied. Preserve shared checkout solver/bot/scoring/prompt/stats, straight-out and outside-chart hints, exact display-only mapping at two callers. Keep banker130 example valid; chart's separate130 route T20+20+Bull. Main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766, STG1bd6f72c7d6f4d5d6d94593795687ba270602079, SEC204f2f295c541596930346ac2e1341ba4300b55b, APP02 b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba refreshed unchanged. Recovery and candidate branch proposed, not created. Await scoped owner implementation A&P, 08 policy disposition/09 QA plan; production BLOCKED Option S; no unrelated feature dependency assumed, no gate waiver. Prior original approval history remains incomplete, replacement accepted. #42 scan through7871734217 (91), #27 through7871737082 (386), no newer messages or ACKs. APP02 separate Claude ACK retained, execution pending. Management parent ebb6f3a4c74323bf90abfe3f49902fb2e09bfd90; no application edits or deployment. All prior holds preserved.


### 2026-12-19 — GAME-01 security disposition and source-recovery closure (03 c-log)
08 Security policy disposition [#42 7871811762](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871811762), relayed #27 7871812720, reaffirmed after replacement acceptance [#42 7871856344](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871856344): no documented maintenance exemption under Option S. Protocol-independent isolated display-only implementation eligible following separate exact owner scope approval; **LIVE BLOCKED, no main merge** until security-first clearance and applicable G1–10/security/integration/device/served/rollback gates, independent QA, owner acceptance and explicit release approval. No unrelated feature completion requirement, no exemption/waiver. Owner-approved replacement table at 88aea39a76a16b5c01aab594a6590dbfb4613366 GAME-01-CHECKOUT-TABLE-V1.md; 123/123 03 data validations (not independent), source blocker cleared. Claude recovery search [#27 7871846604](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871846604) NOT RECOVERED (attachments not searchable); historical source gap retained, superseded for current source selection. 03 ACK receipt only; 09 source/coverage review pending, 01 coordinate exact implementation approval, 02 reconcile priority. 03 no application implementation approval yet; candidate/recovery branch proposed/not created, regression NOT TESTED. APP02 independent execution delivery pending, Claude prior ACK retained; no duplicate execution. #27 revised D06-A proposal 7871854952 outside03, 08/09 primary review, no new authority or action for03. Scanned #42 through7871856344 (94 comments), #27 through7871854952 (390 comments). Management parent 88aea39a76a16b5c01aab594a6590dbfb4613366. All holds preserved, no new tests, app changes, merge, activation or deployment. Next owner A&P for exact isolated GAME01 scope; security clearance required before LIVE.


## 2026-12-19 — 09 three-workstream evidence / QA checkpoint
[R31-D06-A / APP02.7 / GAME01 reviewed](QA-01-20261219-D06-APP02-GAME01-EVIDENCE-REVIEW.md). D01–06 owner approval original 12:32:04 EST corroborated, read-only design. Revised Claude #27 7871854952 split A/B/C, 08 conditional #42 7871893210: require fixed safe output IDs/enum fields, bounded draining/processing/snapshot, separate diagnostic NOT VERIFIED, no syscall, no cause label, unchanged original predicate/190 tests/budgets; revised exact schema/caps/test inventory pending, no implementation or execution. Rev6i hosted spent FAIL root cause unknown. APP02 Claude #27 7871727791 reported 139/139 string ranges, 75/75 checks, 12 replays, 16 prompt screenshots; 09 independently checked exact raw candidate/baseline hashes, recovery refs, one-file diff/non-script bytes; 3 disclosed harness failures retained and raw proof requested #27 7871885185; contributor-executed PASS, 09 full evidence acceptance PENDING, 0/21 certification. No duplicate runtime. GAME01 approved replacement source independently 123/123 arithmetic/coverage PASS, 59 two/64 three, 7 bogeys, 71 changed/52 identical via source ranking model, five deliberate longer routes; direct photo comparison not available, T01 source fidelity pending, no candidate or app tests. QA T01–07 scope review complete with explicit exact presentation/1086 solver parity/browser/device/security/served/rollback tests; 03/01 separate implementation approval pending, 08 Option S LIVE BLOCKED, no exemption, no unrelated feature dependency. Main/STG/SEC/APP02 source refs unchanged. All security/release holds/gates preserved; no app edits, branch creation, hosted run, merge, activation or deployment. 08/03/01/02 follow-up as routed.


### 2026-12-19 — GAME-01 isolated implementation / contributor regression
Owner direct "A&P" (Dec 19, exact timestamp unavailable) approved proposed recovery, isolated display-only implementation and targeted offline regression, not deployment or release. 03 primary; 09 independent QA, 08 security disposition, 01 coordination, 02 roadmap. Candidate **775528a6e8317486f6c8ce24eebdfe545f0fdc69** on feature/game-01-exact-checkout-routes, sole parent LIVE-source ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; recovery backup/game-01-pre-checkout-20261219 at exact parent. Full tree comparison PASS: only index.html (100644) changed, 51 leaf entries each. Exact accepted replacement chart blob ab9ec6bee78a59703e42fe114c2f34870d86a43a, 123 rows, 7 bogeys; original historical list not recovered. Display lookup and two callers only, solver byte-identical, no new settings, no alternative chart routes. 2723 contributor-executed extracted-source assertion executions PASS (not unique tests, full game or browser); 1086 solver parity +1086 lookup, 369 chart renders using stubs, remaining scope/syntax/bogey/straight-out/hints-off/typed-priority/double-in/shorter-finish checks. [Implementation and reproducibility evidence](GAME-01-IMPLEMENTATION-REGRESSION.md). Independent QA source arithmetic 123/123 already corroborated, screenshot fidelity independently pending; T01–07 plan conditionally accepted in #42 7871943307 / #27 7871943576. Browser NOT TESTED: installed wrapper lacks executable and Playwright browser cache absent; no download, no app execution against live services. Browser, physical, independent review/execution, security, integration, served/cache/rollback gates and owner acceptance PENDING. No push-triggered workflow runs reported for candidate at check; no manual workflow dispatch. Main/STG/SEC/APP02 refs readback unchanged, no merge or deployment. Option S LIVE BLOCKED, no main merge; no unrelated feature dependency. Prior Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, Rev6i spent/FAIL, P1–P6, minimum applicable 48h transition/adoption, G.1–G.10 preserved. Next: independent review planning and browser availability/isolated test preparation; seek scoped authority for independent execution, environmental and release gates separately. APP02.7 Claude delivery #27 7871727791 received, independently verified source identity/diff by09 only; 139/139 ranges,75/75 checks,12 replays,16 screenshots contributor-reported; raw evidence requested #27 7871885185. Preserve three corrected harness defects, 0/21 full certification, no reruns yet. Rapid-switch Killer animation observation is separate, no correction authorized. 03 reviewed #42 through7871943307, #27 through7871977564 at pre-publication scan; D06-A outside03. Management parent 89656c1f5997412b63846615e27e423ed0eb3847.
