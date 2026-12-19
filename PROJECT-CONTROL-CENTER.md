# Darts Scorer — Project Control Center

## Current reconciliation — 2026-12-17 (DOC-01)

Owner approved documentation-only publication (A&P). ChatGPT, 02 — Master Roadmap. Recovery baseline 555ba1b16b8cd66fce7471f311d977547be85cbb. All 49 IDs and numbered ownership preserved. Latest verified source heads: main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; staging 1bd6f72c7d6f4d5d6d94593795687ba270602079; security 204f2f295c541596930346ac2e1341ba4300b55b; graphical 3185ee16a3dd5b40b8fa81034e341ed6427eb55a; APP-02 951e37a7b03403d58887bc6e6d93a54bbdab41ae; probe 8b752d224457eb69710197c48334963c16db062e. Source identity only, not current served verification.

- QA-01/REL-03 (09/08): PRs 36/40/41 merged; runner implementation is not qualification. Rev6e Claude-reported 121/121 offline; prior ChatGPT targeted 32/32 executions (one duplicate vector), not full suite. Earlier rev6c/6d unsupported execution claims excluded. See [review](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7758170218). Exact raw fingerprints, full-suite evidence and fresh exact-SHA owner authorization required before hosted diagnostic. Q5a FAIL 617/618; Q5b and PR35 HOLD. PR34 merged; PR35 unmerged at 80e2741fd6a4052146b7a704810d7a5ccbae1902.
- UI-01/02/04, UI-05/ANIM-01 (04/05/09): 3E.2A offline readiness withheld. Prior host regression 10/10, independently reviewed archive 37/37 entries, enumerated historical host integrity 28 manifests/395 entries, replacement integrity 1944/1944; static scan 233 records triaged, not safety certification. Original D1/D2 anchors, complete inventory and remaining source classification pending. Claude review requested; no candidate execution. See [issue25 checkpoint](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792237254) and [archive review](https://github.com/drknss89/darts-scorer/issues/25#issuecomment-7792166488). Preserve local recovery evidence, G5-FB06/G5-LD05 deferred unresolved, legacy diagnostic hold and hardened G4-01/02 verification.
- APP-02 (03): 687 isolated checks recorded, not full gameplay acceptance; recovery c2e0fd7; all-game matrix, browser, persistence, statistics, multiplayer and Claude independent review pending. UI-03 dependency review only before isolated work.
- DOC-01.3 label creation complete per newer records (50 labels); classification DOC-01.4 separately controlled. Preserve SPECTATOR-DESIGN-SPECIFICATION.md (planning, SPEC-06 proposed) and STATISTICS-EVIDENCE-INVENTORY.md (55 proposed traceability requirements; STAT-01/REPORT-01 deferred, STAT-02 approved planning, FUT-03 proposed). No new feature approvals.
- Inventory at reconciliation: 70 branches returned, 10 open issues, five open PRs (#18/19/20/26/35). Preserve all; housekeeping proposals require approval. Issue27 migration notification 7795654030 latest returned at prior read; coordinate via 01 before overlapping work.

Option S, P1–P6, minimum 48h transition subject to adoption, rollback rules, reciprocal independent testing and G.1–G.10 remain mandatory. No new tests, application changes, merge, activation or deployment in this documentation task. Full historical conversation/PR/source reconciliation and served verification incomplete. Prior dated entries retained as history; this summary supersedes stale status statements only, not approvals. See ROADMAP.md, CURRENT-STATUS.md and assistant task registers for continuation.

Owner-approved 2026-12-10. Start here at every continuation. Refresh evidence before relying on this snapshot.

## Authoritative records
[Roadmap](ROADMAP.md) · [Current status](CURRENT-STATUS.md) · [Handoff](HANDOFF.md) · [Testing](TESTING-REGISTER.md) · [Decisions](DECISION-LOG.md) · [Known issues](KNOWN-ISSUES.md) · [Release history](RELEASE-HISTORY.md) · [Operating framework](OPERATING-FRAMEWORK.md).

48 roadmap workstreams; 12 integration gates. Provisional baseline pending independent review. Public release not authorized.

## Active assignments
Claude: security hardening, infrastructure, security reconciliation and independent review of graphical changes.
ChatGPT: graphical gameplay R5.06-G.4C, roadmap and documentation, independent review of security changes.
Shared: repository privacy and controlled integration planning; coordinate before editing overlapping files.
Owner: approvals, physical acceptance and production release authorization.
Before starting, inspect latest issue, branch, commit and handoff; record task owner, scope, target, recovery point and review responsibility. Do not assume these assignments remain current.

## Environment register (last reconciled source checkpoints, not served hashes)
| Environment | Branch | Source checkpoint | Verification |
|---|---|---|---|
| LIVE | main | 70215c3 | Current served verification pending |
| STAGING | staging/scoreboard-alignment | e92f02a | Current served verification pending |
| SECURITY | security-hardening-v1 | 70d54a2 | Historical hosting workflow success; current served verification pending |
| Graphical | feature/small-screen-gameplay-v1 | 3185ee1 | Published baseline; newer local candidate not independently reconciled |

For every release record exact source SHA, build identity, environment, served checksums, deployment evidence, rollback and acceptance. Do not publish sensitive evidence.

## Next checkpoint
G.4C online animation lifecycle; security independent reconciliation; local candidate and served build verification. Keep release blocked pending mandatory gates.
Weekly read-only audit scheduled Monday mornings Eastern beginning 2026-12-14; reports recommendations only.

## Management assurance controls
Read [Conversation ownership](CONVERSATION-OWNERSHIP.md) and [Management assurance](MANAGEMENT-ASSURANCE.md) before continuation. CURRENT-STATUS.md top summary governs documented checkpoint; reconcile newer local evidence before advancing. All six dedicated reconciliation entries are recorded in DEVELOPMENT-LOG.md; 48 primary IDs accounted for. G.4C.3 remains reported, G.4C.4 conditional on verification.

## Verification addendum — 2026-12-11 (Claude independent review)
These are additions; the register above is unchanged.

- **STAGING:** served build verified byte-identical to `e92f02a` (11/11 files, deployed 2026-12-09 04:33 GMT).
- **SECURITY:** deploy-time served check passed for `70d54a2` (run `48239030833`). Claude reproduced the build hashes offline. Current state not re-fetched.
- **LIVE:** Pages deployment `70215c3` success. Bytes not fetched.
- **STAGING database rules:** last recorded *transitional* (2026-12-03). Current state undocumented (CR-08).
- **SECURITY:**
  - lacks scoreboard alignment (CR-02);
  - installed app uses the production manifest and icons.
- **Open owner decision CR-01:** integration order, given the 2026-12-03 "security-only release before graphics" decision (DECISION-LOG).

See SYNCHRONIZATION-AUDIT.md "Independent review — Claude".

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.


## 2026-12-12 — Owner-directed independent pre-merge testing gate
Owner requested that ChatGPT independently execute its own tests before recommending any merge during communication-log review. Effective immediately: review exact candidate SHA, run relevant existing regression tests plus independently designed targeted/adversarial tests in isolated nonproduction environment; record commands, environment, SHA, actual pass/fail/blocked counts and evidence. Developer-reported results and static review alone do not clear merge. If execution capability, dependencies or required evidence are unavailable, report HOLD / testing blocked; arrange trusted isolated runner with owner as needed, distinguish owner-executed from independently executed tests. No unapproved deployment, workflow activation or production access. Re-run affected tests on changed candidate; physical acceptance remains separate. Reciprocal reviewer testing recommended for ChatGPT-authored changes, subject to owner confirmation. Applies to pending PR35. No merge authorization implied.


## 2026-12-12 — Reciprocal independent QA approved
Owner explicitly approved reciprocal testing: Claude independently reviews ChatGPT-authored implementation and tests, executes relevant regression and independently designed edge-case tests; ChatGPT does the same for Claude-authored work. Review test assertions, coverage, false positives and reproducibility. Both assistants reconcile discrepancies before recommending merge of exact tested SHA. Missing execution or reviewer evidence means HOLD/testing blocked, not PASS. Owner retains merge authorization; existing security, environment and physical acceptance gates remain. This supersedes the pending reciprocal-approval qualification in the preceding independent testing decision. No application changes or deployment authorized.

## Organizational migration checkpoint — 2026-12-16
49 primary IDs, ten numbered conversations; earlier counts and environment checkpoints above are historical. Start with CONVERSATION-OWNERSHIP.md and CROSS-CHAT-ROUTING.md plus CHATGPT-TASKS.md and CLAUDE-TASKS.md. APP-02 active per latest ROADMAP.md; Catch 40 isolated correction recorded, full acceptance pending. Issue #27 latest reviewed checkpoint rev6e, Q5a FAIL, Q5b/PR35 HOLD; fresh exact-SHA approval required for any new hosted probe. Legacy diagnostics remain paused. No current served environment verification claimed. Reconcile newer evidence before work. No deployment authority.


## DOC-01/QA-01 — Historical feature protection (2026-12-17)
Owner A&P; [register](HISTORICAL-FEATURE-PROTECTION.md) published at f68049f853e17143fb24ec48fcd6b37427ebacbf, exact readback PASS. Recovery baseline 6697b19fab501360e6fb3a9c17016c2a82948d78. 28 traceability groups, no new roadmap IDs. ChatGPT coordinates historical traceability; Claude independently reviews applicable candidate regressions. QA-01 records actual exact-candidate evidence; current runtime checks PENDING. No application changes or new test/deployment authority; preserve all holds.


## DOC-01.5 — Branch register (2026-12-17)
Owner approved documentation-only publication. [BRANCH-REGISTER.md](BRANCH-REGISTER.md) published at bab913d3bbb411212524da66fd30bfb43468319b; exact readback PASS. 70 branches, full SHAs, six reported protected, eight categories; all retained. Recovery baseline 27bbe23886dd46236a15daf4166dc1ec59306336; concurrent historical feature protection records preserved. Prior ancestry and pending functional supersession/protection reviews recorded. No branch lifecycle/protection, issue/PR, application, merge or deployment changes. Existing holds unchanged. Next DOC-01.6 historical continuity reconciliation; no retirement authority.


## DOC-01.6 / DOC-01.7 — Continuity reconciliation (2026-12-17)
Owner A&P approved documentation only. [HISTORICAL-CONTINUITY.md](HISTORICAL-CONTINUITY.md) published at 4ae2067ae4feee54b49871e6c57dd351b773e251, exact readback PASS; recovery 5f5a6e0b255dd662b5a9d469002e86719453c814. Preserve all 49 IDs, ten numbered owners, HP mapping and historical records. Individual full transcripts and original approvals/evidence remain incomplete; assistant-reported results are not independent verification. December 10 G.4B.3/G.4C next and pre-R5 instructions are historical, not authority. Q5a FAIL617/618, Q5b/PR35 HOLD, legacy diagnostics HOLD, G5-FB06/LD05 deferred unresolved, security-first release BLOCKED. Preserve all security/release gates. No new tests or application/issue/PR/branch lifecycle/activation/merge/deployment changes. DOC-01.8 operational acceptance pending.
Use continuity register, branch register and HP register alongside current status and handoff; reconcile newer evidence before work.


## DOC-01.8 — Owner operational acceptance (2026-12-17)
Owner explicitly A&P accepted organizational migration with all outstanding verification items retained. ChatGPT 01; recovery c385364b9b1fb647cf8fa9f8d527b9ad4f60b85e. Read-only acceptance audit: 49 IDs (48 table + SPEC-06 overlay), 50 labels, 15 classified open records, 70 branches, 69 non-doc heads unchanged, both task registers and continuity navigation present. Organizational migration accepted 16/16; not application completion or release clearance. Full historical transcripts, original approval/local evidence, functional supersession, effective protection and live weekly audit configuration verification remain pending; Claude acknowledgment pending. Preserve HP01–28, all roadmap IDs, prior approvals and existing assignments. Q5a FAIL617/618; Q5b/PR35 HOLD; legacy diagnostics HOLD; G5-FB06/LD05 deferred unresolved; security-first release BLOCKED. Option S, P1–P6, applicable 48h transition/adoption, rollback, G.1–G.10, independent and physical/served acceptance remain mandatory. No new tests, application changes, branch lifecycle changes, merges, activation or deployments. Notify Claude via issue27; continue only existing scoped authorized tasks through numbered owners.


## QA-01 / REL-03 — Rev6e and Q5a read-only reconciliation (2026-12-19)

Owner A&P directly approved documentation-only publication in 09 — Testing, Bugs & Releases on 2026-12-19 (exact time not available). Contributor: ChatGPT; security/infrastructure lead and reciprocal reviewer: Claude / 08. Repository: drknss89/darts-scorer; branch: docs/project-management; recovery/parent: `29c91da78d8689c611f6293061ca2639f48256ab`. The preceding 04 Graphics & UI publication at this parent is retained. No change to existing roadmap IDs, priority, ownership or release authority.

See [detailed evidence and review findings](TESTING-REGISTER.md#qa-01--rel-03--rev6e-and-q5a-read-only-reconciliation-2026-12-19).

QA-01/REL-03 P0: source and archive integrity verified; qualification remains incomplete. Rev6e unchanged, Q5a FAIL, Q5b/PR35 HOLD. Four source-review findings pending 08/Claude disposition; independent suite and exact-candidate authorization pending. 01 coordinates, 02 reconciles, 09 retains independent verification. No new tests or release authority.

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
Existing requirements and historical records preserved.
