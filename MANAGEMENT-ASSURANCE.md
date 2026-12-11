# Management assurance register
Owner approved 2026-12-10. Documentation/tracking only; no application, repository settings, PR closure or deployment authorization.

## Current checkpoint and historical records
CURRENT-STATUS.md top summary is the canonical documented checkpoint; dated older entries are historical. Reconcile local G.4C.3 evidence before accepting G.4C.4 continuation. Do not overwrite historical failures or approvals.

## Candidate tracking
| Candidate | Published source | Local status | Acceptance |
|---|---|---|---|
| Graphical V1.11 | 3185ee1 | Superseded by local V1.12 R5 | Not release candidate |
| V1.12 R5 | Not reconciled | G.4C.3 reported | Raw logs, source hashes, recovery and controlled publication pending |
Record exact SHA, dirty-tree state, asset hashes, evidence manifest, recovery point, reviewer and target before integration. Keep raw sensitive evidence private.

## Test accounting
Report hard assertion executions, repeated baseline executions, new assertions, desired-behavior observations, failures, corrected failures, configurations and physical devices separately. Never equate executions with unique tests. Canonical recorded totals: 4818 corrected successful executions, 9334 historical successes, 301 evidence entries, six recovery checkpoints; G.4C.3 reported 144 hard assertions (26 repeated,118 new), 81 desired-behavior passes, excluded pending reconciliation.

## Feature/environment matrix (initial source evidence, not served verification)
| Feature | LIVE | STAGING | SECURITY | Graphical |
|---|---|---|---|---|
| Player retention | V4 merge #22 | V2 merge #21 | V4 merge #23 | Reconcile |
| Tap-to-Set | V4 merge #5 | Reconcile | Reconcile | Reconcile |
| Keypad V4, Danger Heart V2, beta polish V3 | Historical production merges | Reconcile | Reconcile | Reconcile |
| Professional Gameplay V2 | Reconcile | Reconcile | Reconcile | Reconcile |
| V1.12 R5 | Not released | Not released | Integration pending | Local testing |
| Security V1 | Rollout blocked | Reconcile | Under review | Integration pending |
For each feature expand implementation, test, merge, deployment and served verification separately with evidence and SHA. All current served identities remain unverified. QA-01 owns expansion against FEATURE-REGISTER.md.

## Compatibility register
| Concern | Owner | Gate |
|---|---|---|
| Legacy hosting vs hardened V2 protocol | Security + Gameplay | INT-01 integrated hardened host/join/spectator regression |
| Retention V2/V4 divergence | Gameplay + Testing | Source comparison and environment regression |
| Local R5 vs published V1.11 | Graphics/UI + Testing | Candidate reconciliation before integration |
| Environment identity/configuration | Security + Testing | Isolation and served verification |
| Existing scoring, stats, animation and UI features | All affected owners | Integrated regression and physical acceptance |
Do not wholesale merge environment-configured branches.

## PR housekeeping
Testing reviews #18–20 for capability/superseded status, #26 as earlier graphical baseline, and all other open PRs against current evidence. No closures, merges or labels performed here; propose dispositions for owner review.

## First-release checklist (planning, not new scope approval)
Mandatory existing security, integration, G.8–10, visual/physical acceptance and owner release approval remain. Assess build identity, privacy/terms, deletion, signing, installed identity, Digital Asset Links, Play Console and applicable policy/testing requirements before publication. Owner must approve first-release feature scope. Premium, Autodarts, video and other proposed future features are not automatic launch blockers.

## Weekly reconciliation
Compare all 48 baseline IDs (and approved additions) against CONVERSATION-OWNERSHIP.md, six reconciliation records, historical features, current status, handoff, branch/PR/issue evidence, environment matrix, compatibility and release gates. Report missing/duplicate ownership, stale records, evidence gaps, severity, owner and next action. Read-only; no changes or deployments.

## Documentation sensitivity
Public repository: sanitize all records before publication; exclude credentials, tokens, private user data, raw security evidence and unnecessary operational details. Review existing documentation for exposure without reproducing sensitive findings; escalate privately. Privacy migration remains SEC-02, separately controlled.

## Remaining work
Actual local evidence, served builds, full historical implementation coverage, PR dispositions, independent security review, integrated tests and first-release scope remain pending. Tracking controls do not certify implementation.

## Synchronization preparation — 2026-12-11
See [SYNCHRONIZATION-AUDIT.md](SYNCHRONIZATION-AUDIT.md) for fresh branch/asset comparison, initial expanded feature matrix and permanent synchronization procedure. INT-01/QA-01 preparation authorized; integration and deployments require separate approval. Full semantic and served verification pending.

## Feature/environment matrix — independent verification addendum, 2026-12-11 (Claude)
Source/ancestry verification, not runtime or served-behaviour certification. The original matrix above is preserved.

| Feature | LIVE `70215c3` | STAGING `e92f02a` | SECURITY `70d54a2` | GFX `3185ee1` |
|---|---|---|---|---|
| Player retention (one patch; "V2"/"V4" are PR names) | present | present | present | present (via STAGING) |
| Tap-to-Set V4 (`6201a56` ancestor) | present | present | present; ARIA labels changed | present |
| Keypad V4 / Danger Heart V2 / Beta V3 / interface redesign (ancestors) | present | present | present; contrast, tap areas and join text changed | present |
| Scoreboard alignment & auto-scroll | production port (Classic) | staging variant (with V2 figures) | **absent** | staging variant + V1.9–V1.11 scrolling |
| Professional Gameplay V2 (`16e8f75`) | absent (intentional, #12) | present (83/86 exact lines + 3 evolved) | absent | present |
| Hardened online protocol v2 | absent | absent | present | absent |

Served identity: STAGING verified 2026-12-11; SECURITY verified at deploy; LIVE pending (see TESTING-REGISTER).
