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
