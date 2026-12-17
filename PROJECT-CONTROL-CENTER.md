# Darts Scorer — Project Control Center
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
