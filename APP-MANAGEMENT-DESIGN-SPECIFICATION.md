# DartFusion — App Management Design Specification V1

Date: 2026-12-19. Owner: 10 — Play Store & App Management; contributor: ChatGPT. Priority: existing P2 APP-01 planning queue; security and release priorities unchanged.
Owner A&P explicitly authorizes APP-01.1–APP-01.7 documentation-only publication of this specification and eight management records. Final design acceptance and implementation remain separately controlled.
Recovery baseline: ca72d6392be423924f63c26ef09bee74bea37cf1 on docs/project-management. Earlier coordination baseline f307e91f1f1dd96407d3e19eef879c7812575e0a; reviewed 0a098824a9fcb6ccb5576720f7449d5a1974d8ad. Preserve 25 intervening commits and all 49 primary roadmap IDs. This is not a public release history or legal compliance certification.

## APP-01.1–2 — Inventory and identity
Previously inspected source baselines: LIVE/main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; STAGING staging/scoreboard-alignment 1bd6f72c7d6f4d5d6d94593795687ba270602079; SECURITY security-hardening-v1 204f2f295c541596930346ac2e1341ba4300b55b; graphical feature/small-screen-gameplay-v1 3185ee16a3dd5b40b8fa81034e341ed6427eb55a. Source inventory within inspected scope only, not current served or installed identity. Existing PWA manifest, standalone shell, service worker and icons are foundations; native package/tooling not established. Root manifests and icons may differ from deployed substitutions; SECURITY identity and origin/cache isolation require verification. Preserve historical served sw.js failure. No new source defect or runtime pass inferred.
DartFusion public brand selected; proposed store title DartFusion – Darts Scorer, clearance pending. Preserve Precision V3 approved foundation, Fusion Energy future main branding and Championship Edition future competitive direction. Concept artwork is not production artwork. No public renaming, internal identifier changes, package changes, premium appearance or separate application authorized.
APP-02 candidate 348226a44b00e057c146b9fd38f2cbaebc121510 supersedes 951e37a7b03403d58887bc6e6d93a54bbdab41ae used in 04 return. Shared home navigation must be reconciled with 03/04. APP-02.7 owner preflight 24 reported passes; browser tooling BLOCKED, Batch B NOT TESTED, full certification 0/21. See APP-02-7-REGRESSION.md; no test credit transferred.

## APP-01.3 — Interface (proposed, not accepted)
Additive home-footer About & Support destination; preserve home controls, conditional resume/rejoin/session controls, Settings and APP-02 Game Instructions. Five sections: About; Release History; Help & Support; Account & Data; Privacy & Legal. About displays actual running version, build, environment and build date. Release History includes What's New and expandable verified releases. Help includes FAQ, authoritative APP-02 link, bug reports, feature suggestions and simplified public roadmap. Account & Data includes account management, retention and deletion information. Privacy & Legal includes privacy policy, terms and third-party licenses. Play Store rating/sharing only after publication.
Small phone and foldable cover: single column, wrap without overflow. Unfolded foldable: adaptive width. Tablet portrait: expanded single/two column; landscape and desktop: width-limited side-by-side navigation/content. Preserve theme tokens, custom colors, supported text scaling, visible focus, accessible contrast and minimum 44 CSS px targets. No removal of existing features. Illustrative previews are not tested interfaces or approved artwork.

## APP-01.4 — Version management (REL-03 owned by 09)
Distinguish exact source revision, built artifact, served release, actual installed identity, owner acceptance. Each requires separate evidence; merge/build/deployment alone does not prove next stage. Proposed metadata: public version, build ID, generated timestamp, environment, distribution type; future Android versionName/versionCode and package ID; internal artifact checksum and signing fingerprint. Actual running build metadata, never remote latest version masquerading as installed. Missing/inconsistent metadata must report unavailable/unverified. Preserve environment markers and isolation. 10 consumes approved 09 metadata contract; no competing infrastructure. No official version number assigned.

## APP-01.5 — Public history and What's New
Public history only verified owner-accepted production releases; exclude implementation, tests, merges, STAGING/SECURITY and unaccepted production deployments. Separate internal development history; exclude restricted security evidence, private data and unreleased features. Expandable release entries with version, date, features, improvements and corrections. Proposed significant-release notice once per installation/browser profile per accepted release, dismissible and reopenable; minor fixes in history. Never interrupt gameplay/setup/online session. No new server tracking merely for dismissal. Cache/served identity regression mandatory.

## APP-01.6 — Support and feedback
FAQ: getting started, scoring, players, statistics, online, spectators, updates/cache, accounts, privacy; game rules link to APP-02 rather than duplicate. Bug report category, description, optional reproduction steps; optional explicit opt-in sanitized diagnostics (version, environment, build ID, device category, browser version). Preview before submission; no credentials, account IDs, player records, raw logs or automatic screenshot/database upload. Support address or secure feedback service undecided; separate approval and privacy review. Feature suggestions and simplified public roadmap; no promise of unapproved features.

## APP-01.7 / REL-01 — Privacy and account management
08 preliminary audit identifies Firebase App/Auth/Realtime Database SDK dependencies in SECURITY source; complete third-party inventory and deployed behavior unverified. Accurate data/service inventory, privacy and terms, retention/backups/shared records/deletion exceptions, guest vs authenticated account deletion, sanitized support disclosures, independent deletion verification, accurate Play data declarations and applicable legal review required. Proposed lifecycle: request, disclose consequences/retention, reauthenticate and confirm, securely process deletion/revoke applicable access, prevent stale sessions or queued writes recreating deleted private data, verify and accurately report outcome. Security determines implementation, ordering, failure handling and verification. Never report incomplete deletion as success. Guest deletion separate. 07/08 coordinate shared statistics retention; 10 owns public requirements; 04 interface; 09 independent verification; owner/legal review required. No compliance certification.

## REL-05 — Future Android acceptance matrix
All NOT TESTED; no package produced. Architecture comparison Capacitor vs TWA remains proposed, neither selected. Before preparation verify then-current Play requirements, account/testing tracks, policy, legal/IP, signing and tooling with separate owner authorization.
| Area | Evidence required |
|---|---|
| Package | Correct application ID |
| Environment | Correct backend and markers; isolation |
| Version | Actual versionName/versionCode |
| Signing | Expected certificate fingerprint |
| Artifact | Exact authorized build and integrity |
| Fresh install | Clean installation |
| Upgrade | Supported upgrade without unintended data loss |
| Cache | Current assets and isolation |
| Offline | Safe accurate disconnected behavior |
| Physical devices | Phone, foldable, tablet acceptance |
| Rollback | Approved compatible recovery; version-code/signing restrictions |
| Distribution | Actual distributed installed build verification |
Do not assume older Android package can be reinstalled. No tooling setup, credentials, packaging or Play Console activity authorized.

## Commercial and release scope
APP-01 Approved; REL-01/REL-03 approved planning; REL-04–06 and FUT-04–05 proposed; no status promotion. Preserve PREMIUM-PROPOSAL.md: existing free functionality, unlimited standard local play, optional personal premium proposal, no gameplay-interrupting ads, data access after cancellation, equal security/accessibility/fixes. Basic online participation subject cost/abuse planning; organizational/organizer companion and competitive appearance proposals not approved implementation. No pricing, billing, paywall or separate app authorized. Optional premium, Autodarts and video not automatic first-release blockers.

## Coordination and acceptance
04 return: additive home footer, responsive/theme/accessibility, preserve approved branding and controls; return final interface requirements to 04 and coordinate 03. 08 return: privacy/deletion/data lifecycle and stale writes; return requirements/blockers to 08/01. 09 return: five identities, accepted public history and Android matrix; return metadata contract/acceptance to 09/01. Owner supplied returns, not independent execution or issue27 ACK. 01 coordinates approvals/Claude; 02 reconciles roadmap; owner transfers messages. 03 navigation dependency remains pending.
APP-01.1–2 inventory/reconciliation complete within inspected source scope; .3–6 draft ready; .7 requirements ready; .8 owner design acceptance pending; .9 isolated implementation not authorized; .10 regression NOT TESTED; .11 reciprocal independent review pending; .12 integration/release HOLD. These are subordinate planning checkpoints, not new primary roadmap IDs.
Future acceptance: navigation parity, no interruption, responsive/text/theme/focus/44px tests, verified build identity and cache mismatch handling, accepted-release-only history, dismissal behavior, sanitized feedback, legal/privacy/deletion verification, independent review, physical device and owner acceptance. No tests executed in this documentation task.

## Holds and change control
Preserve Q5a FAIL 617/618; Q5b/PR35/3E.2A HOLD; legacy diagnostics HOLD; hardened G4-01/02 pending; G5-FB06/G5-LD05 deferred unresolved and require Claude review/resource QA/disposition before public release. Rev6f ddd700a1ed9d58aeac219d499fe0438db261488e contributor-reported 117/121 initial, 157/157 final; independent review/qualification pending, hosted HOLD. Preserve Option S security-first, P1–P6, applicable minimum 48-hour transition/adoption, rollback, G.1–G.10, independent/physical/served/privacy/legal/statistics/integration gates. Production release BLOCKED.
Only nine documentation files in approved scope. No application changes, account deletion implementation, security changes, credentials, billing, packaging, dispatch, activation, merge or deployment. Sanitized planning only; no restricted raw evidence. Verify publication by exact readback and scope comparison. Next: owner design acceptance and read-only 03/04/08/09 coordination; implementation requires separate scoped approval and recovery point.
