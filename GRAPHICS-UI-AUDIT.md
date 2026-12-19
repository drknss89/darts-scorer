# DartFusion — Graphics & UI audit

Date: 2026-12-19. Owner: 04 — Graphics & UI (ChatGPT); independent reviewer: Claude, with 09 — Testing, Bugs & Releases for acceptance. Roadmap scope: UI-01–04 and UI-08–11. Repository: drknss89/darts-scorer. Documentation branch: docs/project-management. Recovery/parent: `f307e91f1f1dd96407d3e19eef879c7812575e0a`.

## Authority and evidence boundaries

Owner A&P approved publication of this audit and ROADMAP.md, CURRENT-STATUS.md, HANDOFF.md, CHATGPT-TASKS.md, CLAUDE-TASKS.md, TESTING-REGISTER.md and KNOWN-ISSUES.md only. All existing record content and 49 roadmap IDs (48 primary table entries plus SPEC-06 overlay) are retained. The approval is not implementation, candidate execution, issue/PR modification, infrastructure activation, merge, deployment or release authorization. DOC-01.8 organizational acceptance is not application acceptance. The documentation commit itself identifies the resulting revision; no self-referential commit hash is asserted in its content.

The preceding read-only reconciliation inspected application source, management records and historical requirements. Publication preflight reconfirmed the four branch and index.html Git blob identities below, and read the current management records at the immutable documentation parent. Git object IDs are not SHA-256 fingerprints, served-asset identity or runtime results. Earlier screenshots, local unpublished changes, recovery points and test logs must be retained. Full historical transcripts, original exact approval artifacts and local V1.12 R5 source/evidence are not all accessible from GitHub; no reconstruction is presented as an original artifact. No private player names, local paths, raw restricted evidence or credentials are published.

## Source checkpoints (not served builds)

| Branch | Commit | index.html blob |
|---|---|---|
| main | `ddf4f8f25136ffce5a8b5922bf92cb500cdb2766` | `9f8e73b254f9189fc253ccc98015c98c30bca51a` |
| staging/scoreboard-alignment | `1bd6f72c7d6f4d5d6d94593795687ba270602079` | `f4ae0d673b9cd4f642df24ab29ddba498aa978a5` |
| security-hardening-v1 | `204f2f295c541596930346ac2e1341ba4300b55b` | `b861019cbb26cb02a36d7a264b9f54c2954e43a5` |
| feature/small-screen-gameplay-v1 | `3185ee16a3dd5b40b8fa81034e341ed6427eb55a` | `b7faf7a1dc053e9fa28435ee261722814e4abb1a` |

- Published graphical V1.11 source: feature/small-screen-gameplay-v1 at 3185ee1, open draft [PR #26](https://github.com/drknss89/darts-scorer/pull/26) as previously inspected. Evidence branch evidence/small-screen-gameplay-v1 at `16490429c4352d1f000eee72f36b3c8119bd2749`. Retain both. This is the recoverable GitHub source baseline, not latest local R5 or a release candidate.
- Local V1.12 R5 / R5.06 corrections and evidence are newer than 3185ee1. The management record and [issue #25](https://github.com/drknss89/darts-scorer/issues/25) govern recovery; do not restart from V1.11, overwrite unpublished work, discard failure evidence or label old source as R5. Original exact candidate hashes, manifests, approval scope and screenshot inventory must be reconciled before any new implementation or candidate execution.
- Security source 204f2f29 and pending PR #35 candidate `80e2741fd6a4052146b7a704810d7a5ccbae1902` are separately controlled by 08. Preserve security-specific changes, environment identity/configuration and authorization boundaries. Historical deployment/served checks in RELEASE-HISTORY.md and TESTING-REGISTER.md remain point-in-time evidence, not freshly verified served identity.
- APP-02 isolated candidate was recorded at `951e37a7b03403d58887bc6e6d93a54bbdab41ae`; 687 isolated checks are recorded in the current management summary, not full acceptance. 03 owns APP-02 and gameplay. Refresh its exact revision before any overlapping work.

## Findings and retained requirements

The dispositions below supplement, not replace, the existing roadmap status rows and approval history. Source presence or source similarity is not proof of responsive geometry, accessibility, preference persistence, functional parity, deployment or owner acceptance.

### UI-01 — Small-screen gameplay V1.12

Disposition: in development/recovery; candidate execution HOLD. Graphical V1.11 source includes compact short portrait CSS (height up to 680px, width up to 699px), dock/entry control sizing and 44px button treatments; compact landscape CSS (560–899px width, height up to 500px) uses a two-column layout, scrolling game region and compact header. Additional Classic Cricket minimum-height, compact round and 121 Ladder styles are present. These are published source observations, not the local R5 corrections. Preserve all local R5.06 lifecycle, cancellation, Halve-It and related verification evidence, approved compact layouts, long-name handling, history and keypad visibility. Recover local exact source, dependencies, manifest and screenshot evidence; compare without mutating either original. Any unresolved visual defects, exceptions and superseded historical findings must be tagged by exact revision, not conflated with the old GitHub base.

### UI-02 — Responsive multiplayer 01 scoreboard

Disposition: responsive corrections/acceptance outstanding. All four source revisions use a form of `.hdr.many{grid-template-columns:repeat(auto-fit,minmax(140px,1fr))}`; the compact graphical landscape rules reduce the minimum to 100px. The renderer uses the many-player header for counts other than two; no explicit final-row centering rule was identified in that path. Historic incomplete-row left alignment remains a requirement to verify and correct; no new geometry measurement. Consider responsive wrapping or equivalent final-row centering with consistent card widths while preserving the two-player layout. Do not alter scoring, player order, active-turn identity, controls, stats, placement, or undo behavior.

Source-level risk interactions: fixed keypad heights, multiple header rows, sticky mode/status banners, compact landscape grid, specialized keypads, longer names, large text and history viewport. These are review targets, not proven runtime defects. Preserve permanent small-phone typed-total keypad clipping and shared dialog-sizing corrections; the owner-approved SECURITY-only exception is not production acceptance. Preserve keypad zero placement and stability, minimum applicable tap targets, reserved/shortened instruction row, unavailable hint dimming, predicted remaining, checkout highlighting, Classic compact stats, history readability, non-clipping and text-size scaling. Coordinate WINNER/title contrast with 05 and display acceptance with 09.

### UI-03 — Multiplayer Cricket centering

Disposition: approved Option 2 design; dependency review and source correction outstanding. Identical renderCricketBoard() source across the four inspected revisions divides players using ceil(n/2) for the left side and the remainder on the right, with shared double/single/triple target controls. This explains the asymmetry of odd counts at source level; it is not the approved non-grid Option 2 for three or more players/teams. Preserve centered two-player layout. Recover original approved Option 2 reference before finalizing visual specifications; do not invent the historical layout or restart it.

Preserve 44px minimum target touch areas. Main retains legacy variable heights; STAGING has 44px non-Classic target/row minimum treatments; graphical extends Classic minimum-height treatments; SECURITY has an invisible vertical hit-area extension in narrow layouts. CSS minimum height or pseudo-elements alone do not prove actual touch boundaries, safe hit-testing, width compliance or overlap prevention. Test actual controls on narrow layouts and while scrolling. Maintain marks, target labels, universally closed targets and continued finishing placements (GAME-02/03 owned by 03), color-independent readability, team labels, long names, score/active-turn identity and undo. Spectator Cricket is owned by 06. No changes to rules, scoring or authorization under UI-03.

### UI-04 — Current-round visibility and automatic scrolling

Disposition: source implementation located, exact final-candidate acceptance pending. syncBoard(), boardState(), boardReveal() and renderGame() contain scroll preservation and current-row reveal behavior, including the next row when space permits. Generic reveal code present on older branches is not proof of the full staging scoreboard alignment/auto-scroll port on SECURITY. The graphical branch evolves compact-round and compact 121 handling. Cover Shanghai, Halve-It, Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC and relevant checkout variants; ATC/Killer active-player visibility and 01 newest history as applicable. PR #26 recorded a limitation in sixteen Halve-It next-row cases and Shanghai toolbar ellipsis; preserve the historical evidence rather than declare either fixed from source. Acceptance: current target visible, next target visible when feasible, preserve meaningful user scroll where appropriate, no unnecessary motion/scroll jumps, no dock/header obstruction; verify undo, turn change, final row, orientation, resizing, larger text and preferences.

### UI-08 — Professional Gameplay Redesign V2 integration

Disposition: approved design; integration and acceptance pending. STAGING and graphical source contain Professional Gameplay V2 (gp-* styling, non-Classic card presentation); main and security lack the equivalent V2 presentation, not the legacy keypad styles. Preserve Classic, Metallic, Arcade and Tournament, Keypad V4 behavior, Tap-to-Set Score V4, Danger Heart V2 including last-life/zero-life presentation, Beta labels and Settings Polish V3. Do not reset preferences. Preserve distinct scoreboard styles and compact stats, between-leg status, checkout highlighting, theme colors/contrast and text-size settings.

The inspected V2 render01Board() history priority is Bust > checkout > 180 > 140+ > current row > normal; checkout takes priority over a 140+ score, with the green scoring threshold 140 or more (not 100). Source palettes include green #193a2a/#a2edb8, checkout teal #123f42/#a4f8ee, maximum gold #513c19/#ffda70 and bust red #49202b/#ff9aa4; verify effective contrast and custom theme compatibility, not just literal colors. Preserve score highlight behavior for three or more players/teams. Turn animation is gated by non-Classic style, animation preferences and reduced-motion settings, with CSS reduced-motion handling; 05 owns animation timing/lifecycle. Filtered gp CSS differs between the two V2 revisions (75 vs 85 selected lines); no declaration of exact CSS cascade or pixel parity. Integrate only scoped reviewed patches onto the approved hardened lineage after the security-first gates, preserving request-slot/scoreboard region/tabindex/ARIA, contrast, permissions, role and undo validation, identity and configuration. No wholesale graphical merge.

### UI-09 — Home screen consistency

Disposition: implementation located; renderer/scoped CSS parity only. renderHome() matches across the four inspected commits; 27 extracted home-specific CSS lines also match (not full stylesheet cascade). Preserve dashboard/hero, Play local/online beta, resume/rejoin/end session, players/statistics/settings navigation, applicable environment identity banners, accessibility and long-name handling. Dependencies may change runtime behavior, including PR #35 resume and APP-02 home library access. 03 owns APP-02; 10 owns About, support, branding/application identity. Do not rebuild an already matching renderer without a verified gap; confirm approved home and gameplay consistency across environments, themes, text sizes and devices.

### UI-10 — Game setup redesign

Disposition: existing redesign located; acceptance vs original requirements pending. Named renderSetup() source slices are 12,124 characters in main/STAGING/graphical, 12,125 in security; inspected difference is joincode maxlength 40 vs legacy 4. Preserve the security-specific input treatment pending 08 review; input allowance is not proof of code format. Existing three-stage game/options/players flow, skipped options stage when inapplicable, quick start/explore, resume/join, game rules, match format/start order, team navigation and last lineup retention (names/order/use-stats flags, account owner excluded if removed) must survive. APP-02 guest entry and in-game help belong to 03. Verify original approvals, long names, overflow, readable controls, touch sizing, back navigation, themes and text sizes. No new setup redesign is implied.

### UI-11 — Settings organization

Disposition: existing organization located; acceptance/persistence pending. Named renderSettings() source slices (3,325 characters) match across the four commits. Preserve categorized settings with child sections/back navigation, local preferences, preset/custom main/highlight/background, theme reset (Neon Purple), contrast warning, camera and preview entry points. Helper behavior, persistence and complete CSS cascade are not established by renderer parity. Preserve Beta labels/Settings Polish V3, all four keypad styles, text sizes, custom themes/colors, Tap-to-Set availability setting, animation/audio/reduced-motion and preview isolation (05), camera and spectator preferences (06). Verify actual usability and settings persistence rather than replace the existing approved structure.

## Verification ledger — no new runtime execution

| Gate / item | Disposition at audit |
|---|---|
| G.1–G.3 | Historical accepted scope retained; not a new pass on any integrated revision. |
| G.4 | Partial historical results retained; legacy G.4C.5-D and further legacy diagnostics HOLD. Hardened G4-01/02 verification remains pending. |
| G.5 | Prior local evidence retained; latest 3E.2A offline readiness withheld (below). No execution authorized by this audit. FB06/LD05 not resolved. |
| G.6–G.7 | Pending final candidate acceptance; coordinate Killer, preview/sound and lifecycle with 05/09. |
| G.8 | Full functional regression on final integrated exact candidate PENDING. |
| G.9 | All-display matrix PENDING; approved scope unchanged. |
| G.10 | Physical-device and installed/served acceptance PENDING for final candidate. |
| Claude reciprocal independent review | PENDING; no independent execution claimed from past assistant results. |
| UI-01–04, UI-08–11 | Read-only source/reconciliation completed to published baseline; all applicable runtime, screenshots, accessibility, persistence and owner acceptance remain pending. |

Historical G.5E.7 reported 10 suites/1101 assertion executions, 114 manifest entries and 278 prior checkpoint entries in HISTORICAL-CONTINUITY.md; original evidence and exact identity remain incomplete. Earlier G.5F.1A preparation failure/boot gap remain historical and must not be represented as the latest authorized next step. The latest documented 3E.2A offline readiness is withheld: prior host regression 10/10, independently reviewed archive 37/37 entries, historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending; Claude review requested. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Distinguish these documented historical results from direct execution. No candidate/harness, emulator, runtime, browser, physical-device, hosted or live-service test was launched for this audit.

G.9 approved viewports: 320x568, 640x360, 390x844, 844x390, 800x1280, 1280x800, 1366x768, 1920x1080, 2560x1440. Four keypad styles x supported one–eight players x five text sizes x nine viewports = 1440 potential configurations; planning count only, confirm supported combinations and document exclusions. Cover supported game modes, theme/custom colors, longest names, team/odd-player rows, target hit areas, history and scroll, orientation, zoom/text sizing, dialogs, checkout/undo and match transitions, animation cleanup and spectator layouts with owners. Verify keyboard/focus, accessible labels and contrast; capture candidate-specific geometry/screenshot evidence. G.10 includes Fold cover/unfolded, Tab S4 portrait/landscape, representative phones, laptop/desktop, larger displays, installed PWA/app identity and relevant environment/network scenarios. Record exact build, device, viewport, browser, input and result; historical S4 or Fold testing is not final candidate acceptance.

## Holds, corrections and preservation

Preserve Option S (security first), P1–P6, the applicable minimum 48-hour transition subject to adoption verification, rollback requirements, G.1–G.10, reciprocal independent review/testing, exact-candidate owner approvals, 3E.2A offline readiness HOLD, Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD and G5-FB06/G5-LD05 deferred unresolved. No release gate is waived.

G5-FB06: residual overlay when both removal methods fail; bounded recovery/accumulation and resource review pending. G5-LD05: abort-listener retention if removal throws; cleanup/resource review pending. These are explicitly deferred unresolved items, not accepted fixes; require independent review and explicit disposition before public release. Reopen earlier if observed naturally. Retain original failed and passed evidence.

Keep all historical owner approvals and approved visual designs, local recovery points, candidate changes, screenshots and verification evidence, HP01–28, original sequence and negative test results. Do not reset styles, scoring, rules, lineup retention, rematch, undo, statistics, authorization, security isolation or environment-specific asset identity. No source overwrite, branch lifecycle change, issue/PR changes or deployment. Any original artifacts recovered later need exact provenance and privacy review before publication.

## Coordination and next authorized activities

| Destination | Dependency / acceptance |
|---|---|
| 01 — General Updates | Coordinate cross-chat approvals, recovery and Claude review via agreed owner-controlled process; no issue #27 write in this publication. |
| 02 — Master Roadmap | Record audit dispositions on existing eight IDs; retain 49 IDs, priorities, dependencies and all gates. |
| 03 — Gameplay | Read-only review of APP-02 overlap and shared renderHome/renderSetup/renderHeader/renderGame, GAME-02/03 Cricket scoring and placements; preserve rules and functionality. |
| 05 — Animations & Sound | Preserve R5 lifecycle, Danger Heart V2, transition/contrast, Halve-It, Killer, preview/audio; coordinate unresolved G5 items and independent review. |
| 06 — Online & Spectators | Separate spectator centering, scrolling and layouts; keep protocol boundaries and SPEC-06 proposal separate. |
| 07 — Statistics & Game Reports | Protect scoring/statistics presentation; report redesign remains separately controlled. |
| 08 — Security | Maintain Option S, hardened protocol, source/config guards, permissions and readiness holds; review security-specific touch/input and integration impact. |
| 09 — Testing, Bugs & Releases | Reconcile local evidence, 3E.2A readiness, G.9 matrix and G.10 physical acceptance; no candidate execution while held. |
| 10 — Play Store & App Management | Preserve approved branding, icon and environment naming; public release depends on applicable gates. |

Next: continue read-only recovery/inventory of the exact unpublished R5 candidate and original Option 2 approval assets; coordinate dependency/source comparison with 03/05/08/09. Prepare bounded protocol-independent design corrections only where consistent with existing approvals and the verified candidate. For any new implementation, establish exact recovery point, confirm no concurrent edits, specify scope/acceptance and obtain applicable owner approval; no runtime or release authority is conveyed by this audit. Return findings to 04 and 01; route roadmap implications to 02. 
