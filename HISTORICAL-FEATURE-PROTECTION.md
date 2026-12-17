# Historical Feature Protection Register

Owner approved A&P, 2026-12-17. DOC-01 / QA-01; ChatGPT, 02 — Master Roadmap. Documentation only. Recovery baseline 6697b19fab501360e6fb3a9c17016c2a82948d78. Existing 49 roadmap IDs and primary ownership unchanged.

Sources: [historical milestones](history/FEATURE-MILESTONES.md), [feature register](FEATURE-REGISTER.md), [ownership](CONVERSATION-OWNERSHIP.md), [roadmap](ROADMAP.md), [testing](TESTING-REGISTER.md), [decisions](DECISION-LOG.md), [release history](RELEASE-HISTORY.md). References below are documented historical evidence, not newly verified ancestry or runtime results. HP identifiers are traceability keys, not new roadmap IDs. Every row has current exact-candidate regression PENDING; environment coverage unverified unless historical evidence explicitly noted. Original approvals remain in source records; no new implementation approval.

| Key | Protected feature / requirement | Historical reference | Coordinating conversation / roadmap | Regression requirement |
|---|---|---|---|---|
| HP-01 | First throw, leg starter, rematch | 3fea3b1, a31f25c, 569d294 | 03 / QA-01, SPEC-04 | Starter rotation and rematch across legs, sets and medleys |
| HP-02 | Player retention, owner exclusion, order, guest and untracked associations | PR21/22/23; e92f02a, 70215c3, 70d54a2 | 03 / QA-01, INT-01 | New game/rematch, duplicates, stale profiles, teams; historical three-branch merge |
| HP-03 | Tap-to-Set V4, optional setting | PR5, d3ed7f1, 6201a56 | 03 / QA-01, UI-02 | Remaining-score equivalence, busts, checkout, permission, no keypad movement |
| HP-04 | Team gameplay and stats | 4c147b1 | 03 / QA-01, STAT-01 | Team order, aggregation, scoring and persistence |
| HP-05 | X01/Cricket bots | c88bc07 | 03 / QA-01, REL-02 | Legal turns, scoring, undo, end game |
| HP-06 | 121 Ladder, shared ladder, Catch 40 | b2e8200, 7599336, 19a1ac2, 21e1e44; APP-02 candidate 951e37a | 03 / APP-02, QA-01 | Progression, rematch, exact rules, Catch40 99 in three darts=3, max120; isolated checks not full acceptance |
| HP-07 | Lives practice / Checkout Survival | ownership register; GAME-05 deferred | 03 / GAME-05 | One life restored per successful checkout; end/endless choice after 170; preserve approved requirements, not implementation claim |
| HP-08 | Checkout routes and darts prompt | fffb134; GAME-01 | 03 / GAME-01, QA-01 | Guest-neutral routes, legal outs, tracked/untracked attempts |
| HP-09 | Full finishing places and universally closed Cricket targets | GAME-02/03 approved concepts | 03 / GAME-02/03 | Continue after first place, closure persists; concept not implementation |
| HP-10 | Cricket marks, end turn, closed targets | c980f57, 30734bb | 03 / QA-01, GAME-03 | Marks, closure, scoring and undo |
| HP-11 | Unfinished matches, undo and current-leg editing | 1844e2d; issue33 | 03 / QA-01, SEC-01 | Preserve authorized undo and issue33 gates; no scope expansion |
| HP-12 | Keypad V4 and calculator | 7b43dad, 6e5995d, PR3 1503d49 | 04 / UI-02, UI-11 | All styles, zero position, stable geometry, predicted remaining, disabled hints, touch and text scaling |
| HP-13 | Themes and responsive layouts | 99b2206, 2de862f, eb79c0d, 963a52c | 04 / UI-01/02/03/06 | Theme contrast, orientations, player counts, incomplete rows, long names |
| HP-14 | Current/next target and scrolling | c55c4ce, PR12 49b5872, 3185ee1 | 04 / UI-04, INT-01 | Current target visible, next where feasible, history, Classic parity; historical Tab S4 acceptance |
| HP-15 | Interface and Professional V2 | a7adb2e, 6e86664, 16e8f75 | 04 / UI-08/09 | Distinct styles, history priority, 140+ highlight, checkout, text scaling, 44px Cricket target objective; staging history not production certification |
| HP-16 | Setup, settings, beta labels | 4a4092e, 4450831, PR4 cd2baab | 04 / UI-10/11, ONLINE-01 | Setup flow, preferences, previews and home consistency |
| HP-17 | Danger Heart, Reaper, Killer effects | PR2 87afa92, 7c84725, ccab134, bac8504 | 05 / UI-05, ANIM-01 | Last/zero life triggers, undo, cleanup, theme and layout |
| HP-18 | Achievement animations and Halve-It | b49028b, 0dc93dd, 959c531 | 05 / ANIM-01, UI-05 | 180, round of nine, high checkout, game shot, winner, named outs; slash and round-up; cancellation, queues, reduced motion, preview isolation |
| HP-19 | Caller voice | 3f7f7e8 | 05 / ANIM-01, QA-01 | Preference, audio synchronization, cancellation |
| HP-20 | Online host/guest/spectator and reconnect | SEC-01/04, PR35 HOLD | 06 / ONLINE-01, SPEC-05, SEC-01 | Hardened authorization, revision order, reconnect, forfeit, mutual rematch; no legacy diagnostics |
| HP-21 | Spectator modes and indicators | SPECTATOR-DESIGN-SPECIFICATION.md | 06 / SPEC-01–06 | Simplified/extended/circular, full history, starter/current thrower, closure, read-only access; SPEC-06 proposed |
| HP-22 | Camera beta | 79a95ca, 251561a | 06 / CAM-01 | Same-account authorization, scoring compatibility, consent and device testing |
| HP-23 | Career records, leaderboards, Medley stats | 521d47c, 741a3da | 07 / STAT-01/02 | Totals, best leg, aggregation, buckets, checkout attempts, undo and persistence |
| HP-24 | Reports and exports | STATISTICS-EVIDENCE-INVENTORY.md | 07 / REPORT-01, FUT-03 | Preserve source values, privacy, PDF/CSV/email/web consistency; deferred until security |
| HP-25 | Service worker and environment identity | d3c2ae3, b0695bc, PR29–31 | 09 / REL-03, QA-01, SEC-03 | Cache, installed identity, exact served assets, isolation and rollback |
| HP-26 | Staging and security foundation | issue9, 60843e0, f18edd4, PR28/34 | 08/09 / SEC-01–05, INT-01 | Environment parity, permissions, security-first rollout, physical acceptance |
| HP-27 | Game instructions | APP-02, issue13 | 03 / APP-02 | Home and gameplay access, all-game rules matrix, browser and independent review |
| HP-28 | Parked video, Autodarts, premium and publication | 14d58b9, PREMIUM-PROPOSAL.md | 06/10 / FUT-01/02/04/05, REL-04–06 | Preserve proposals and existing features; no automatic launch blocker |

## Acceptance and maintenance

For each applicable candidate, record exact SHA, environment, source/served identity, original approval reference, test classification, actual results, evidence, reviewer, failure/disposition and recovery point. Historical passes are not current passes. QA-01 owns the regression matrix; numbered primary owners retain their existing assignments. Shared rows are coordination references only. Expand rows when evidence warrants; do not silently remove historical behavior or infer approval. Full historical commit ancestry, original conversation reconciliation, environment parity and runtime tests remain pending. Preserve Option S, P1–P6, minimum 48h transition/adoption, rollback, G.1–G.10, Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic hold and reciprocal testing. No application changes, activation, deployment or new test execution authorized by this register.


## Historical regression evidence mapping — 2026-12-17
DOC-01/QA-01, ChatGPT (02), owner Proceed within approved documentation scope. Recovery 4a7faa169bab37d3ac15ea3a46dda7e696b8deba. Read-only review of TESTING-REGISTER.md, RELEASE-HISTORY.md, historical milestones and protection register. Classification is preliminary evidence availability, not current test status or proof of missing functionality.

| Evidence class | HP groups | Next evidence required |
|---|---|---|
| Historical regression (10) | 02,03,12,13,14,15,16,17,18,25 | Pin original test/candidate and rerun applicable exact release candidate after authorization |
| Partial (8) | 01,04,08,10,11,21,22,23 | Locate explicit feature assertions, environment coverage and missing edge cases |
| Isolated checks (2) | 06,27 | APP-02 687 isolated checks recorded; full rules matrix, browser, persistence, stats, multiplayer and independent review pending |
| Coverage gap (2) | 05,19 | Locate bot and caller voice test evidence; if absent propose targeted tests; absence in reviewed records is not proof no tests exist |
| HOLD (2) | 20,26 | Hardened exact candidate verification, PR35 and runner qualification, physical and served acceptance |
| Concept/deferred/future (4) | 07,09,24,28 | Preserve requirements and existing scope; no automatic implementation or release blocker |

Historical evidence: PR5 120 checkout,260 scaling,10 scoring,49 validation,20 tap checks; PR3 10 acceptance,4164 button comparisons,25 preference,38 simulated multiplayer; PR2 trigger/undo/layout/theme checks; PR4 7 acceptance,60 previews,47 settings and home30/31 expected miss; PR12 historical owner Tab S4 acceptance; PR21–23 retention regression and three branch merges; R4/R5 historical graphical assertions include corrected failures and repeated executions, not unique cases; G4 legacy emulator evidence not hardened acceptance; PR29–31 served/cache history includes failed sw.js verification and later reported correction. No new tests executed. All 28 current exact-candidate acceptance statuses PENDING or HOLD/not applicable until scoped. QA-01 owns detailed regression planning; 03/05 to locate HP05/19 evidence, 08/09 preserve Q5a FAIL617/618, Q5b/PR35 HOLD, legacy diagnostic hold and all release gates. No new approvals or changes to application/deployment.
