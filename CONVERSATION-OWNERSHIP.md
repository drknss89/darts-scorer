# Conversation Ownership Register

Owner approved 2026-12-10. Documentation only. ROADMAP.md remains authoritative for status; this register assigns ownership, not implementation or release authorization.

Owner-approved numbered migration, 2026-12-16. The following assignments supersede older primary-category names; historical cross-category responsibilities below remain supporting responsibilities. No status or implementation approval changes.

## 01 — General Updates

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| DOC-01 | Permanent documentation | In development |

## 02 — Master Roadmap

Oversight of all 49 IDs; no duplicate primary ownership.

## 03 — Gameplay

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| APP-02 | Game instructions library | Under review |
| GAME-01 | Universal checkout routes | Approved planning; implementation reconciliation pending |
| GAME-02 | Complete finishing placements | Approved concept |
| GAME-03 | Preserve universally closed Cricket targets | Approved concept |
| GAME-04 | Multiple handicap methods | Proposed |
| GAME-05 | Checkout Survival | Deferred |

## 04 — Graphics & UI

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| UI-01 | Small-screen V1.12 | In development |
| UI-02 | Multiplayer 01 responsive layout | Awaiting testing |
| UI-03 | Multiplayer Cricket centering | Approved |
| UI-04 | Round visibility and scrolling | In development |
| UI-08 | Professional Gameplay V2 integration | Awaiting testing |
| UI-09 | Home screen consistency | Approved |
| UI-10 | Game setup redesign | Approved planning |
| UI-11 | Settings organization | Approved planning |

## 05 — Animations & Sound

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| UI-05 | Animation visual corrections | Approved |
| ANIM-01 | Professional celebrations | In development |

## 06 — Online & Spectators

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| SPEC-01 | Simplified TV spectator | Approved concept |
| SPEC-02 | Extended spectator history | Approved concept |
| SPEC-03 | Circular broadcast layout | Approved concept |
| SPEC-04 | Leg starter indication | Approved concept |
| SPEC-05 | Multiplayer spectator integration | Approved concept |
| SPEC-06 | Local game spectator broadcasting (Corrections) | Proposed |
| ONLINE-01 | Online beta graduation | Proposed |
| CAM-01 | Camera improvements | Proposed |
| FUT-01 | Autodarts | Proposed |
| FUT-02 | Online video and camera-only participation | Deferred |

## 07 — Statistics & Game Reports

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| STAT-01 | Statistics integrity audit | Deferred until security |
| STAT-02 | In-app statistics and history redesign | Approved planning |
| REPORT-01 | Game report redesign | Deferred until security |
| FUT-03 | Advanced spectator statistics | Proposed |

## 08 — Security

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| SEC-01 | Security hardening V1 | In development |
| SEC-02 | Repository privacy and access | Approved |
| SEC-03 | SECURITY banner and installed identity | Awaiting testing |
| SEC-04 | Authentication and preflight reliability | Under review |
| SEC-05 | Production security rollout | Blocked |

## 09 — Testing, Bugs & Releases

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| INT-01 | Cross-branch integration and release reconciliation | Approved |
| UI-06 | All-display compatibility | Approved |
| UI-07 | Physical-device acceptance | Approved |
| QA-01 | Historical regression and deployment reconciliation | Approved |
| REL-02 | Full release regression | Proposed |
| REL-03 | Version and release infrastructure | Approved planning |

## 10 — Play Store & App Management

| ID | Workstream | Planning baseline at registration |
|---|---|---|
| APP-01 | About, support and release management | Approved |
| REL-01 | Privacy, legal and account management | Approved planning |
| REL-04 | Premium design | Proposed |
| REL-05 | Play Store preparation | Proposed |
| REL-06 | Publication | Proposed |
| FUT-04 | Premium implementation | Proposed |
| FUT-05 | Postrelease support and growth | Proposed |

## Cross-category responsibilities

- Graphics/UI owns appearance, responsive layout and visual acceptance; Gameplay owns scoring, rules, animation triggers/cancellation and synchronization. Testing owns independent regression and release gates. Security owns access and isolation.
- SPEC-04: Gameplay owns starter tracking; Graphics/UI owns presentation. SPEC-05: Gameplay owns synchronization; Security owns permissions. ANIM-01: Gameplay owns lifecycle; Graphics/UI owns visual design.
- STAT-01/02 and REPORT-01: Statistics owns data accuracy and reporting; Gameplay owns event capture; Security owns secure sharing; Graphics/UI supports presentation.
- APP-01 and REL-01: App Management owns public-facing support/legal requirements; Security owns deletion and privacy controls; Testing owns actual build/release evidence. REL-04/FUT-04 require Security and Gameplay review.
- INT-01 and REL-03: Testing coordinates integration and version infrastructure with Security and all affected owners. General Updates owns master coordination.

## Historical feature reconciliation

FEATURE-REGISTER.md and history/FEATURE-MILESTONES.md remain authoritative historical inventories. Preserve every entry and requirement, including:

| Historical group | Primary owner |
|---|---|
| Isolated security hosting, credentials, environment verification, trusted runner, C1 emulator CI | Security |
| Permanent staging, deployment evidence, recovery, regression, physical devices | Testing, Bugs & Releases |
| Small-screen V1–V1.12, title sizing, contrast, row centering, portrait history, compact labels, long names, visual recapture, Cricket layout, auto-scroll | Graphics/UI |
| Interface redesign, keypad V4, Danger Heart V2, beta labels/settings V3, icon | Graphics/UI |
| Tap-to-Set V4, lineup V4, rematch, guest/profile associations, checkout routes, Lives practice, full placements, closed targets, instructions | Gameplay |
| Spectator simplified/extended/circular presentation and curved checkout panels | Graphics/UI |
| Spectator starter logic, multiplayer integration and full placements | Gameplay |
| Dart totals, best leg, scoring buckets, checkout attempts, match summary, game detail, performance, match counts, game-specific stats, secure web/email reports, PDF/CSV, career stats | Statistics & Game Reports |
| About/footer, version display, environment identity, public history, What's New, privacy/terms/deletion information, licenses, feedback, FAQ, public roadmap, ratings/sharing, premium and publication | Play Store & App Management |

Preserve lineup as standard behavior, including owner exclusion, order and untracked players; one life regenerated per successful checkout and end/endless choice after 170; guest-neutral checkout routes; all finishing places and universally closed Cricket targets; instructions at gameplay top and home; complete extended spectator history and distinct starter/current thrower indicators. No historical merge is assumed to prove current deployment.

## Operating rules

- Claude leads security; ChatGPT leads non-security work during Claude limits. Independent review and handoffs required. Owner retains approvals and release authority.
- Every new feature receives a stable roadmap ID, one primary category, supporting categories, status, dependencies, evidence and next action. Cross-reference rather than duplicate.
- At continuation, read PROJECT-CONTROL-CENTER.md, CURRENT-STATUS.md, ROADMAP.md and HANDOFF.md; reconcile newer evidence before execution.
- Weekly audit checks missing IDs, duplicated ownership, historical coverage, stale checkpoints and release gates. Existing schedule is not changed by this document.
- Latest GitHub checkpoint at review: G.4B.3 passed, G.4C next; 3/10 major gates complete. Conversation claims of later G.4C substeps require evidence reconciliation; do not advance canonical status without evidence.
- Full dedicated chat transcripts and historical implementation/deployment verification remain outstanding. This register is a planning reconciliation, not certification of complete implementation.
- Never merge documentation branch into application branches; no application changes or deployments authorized.

### Premium proposal handoff
Play Store & App Management owns [PREMIUM-PROPOSAL.md](PREMIUM-PROPOSAL.md) under REL-04/FUT-04; consult Security, Gameplay, Statistics & Game Reports, Graphics/UI and Testing before implementation. No ownership/status changes.


## DOC-01.6 / DOC-01.7 — Continuity reconciliation (2026-12-17)
Owner A&P approved documentation only. [HISTORICAL-CONTINUITY.md](HISTORICAL-CONTINUITY.md) published at 4ae2067ae4feee54b49871e6c57dd351b773e251, exact readback PASS; recovery 5f5a6e0b255dd662b5a9d469002e86719453c814. Preserve all 49 IDs, ten numbered owners, HP mapping and historical records. Individual full transcripts and original approvals/evidence remain incomplete; assistant-reported results are not independent verification. December 10 G.4B.3/G.4C next and pre-R5 instructions are historical, not authority. Q5a FAIL617/618, Q5b/PR35 HOLD, legacy diagnostics HOLD, G5-FB06/LD05 deferred unresolved, security-first release BLOCKED. Preserve all security/release gates. No new tests or application/issue/PR/branch lifecycle/activation/merge/deployment changes. DOC-01.8 operational acceptance pending.
Primary assignments unchanged; historical cross-category entries are supporting only. Owner setup confirmation is not full transcript verification.
