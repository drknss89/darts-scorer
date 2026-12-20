# Project operating framework
Owner approved 2026-12-10. Applies to both assistants; existing security and release controls take precedence.

## Lifecycle
Proposal → scoped owner approval → isolated development and recovery point → functional/visual/security regression → independent review → authorized staging → owner acceptance → explicitly authorized production → final documentation. Document throughout. No blanket approval.

## Milestones and dependencies
| Milestone | Exit requirement |
|---|---|
| M1 Secure foundation | SEC-01/02 and applicable infrastructure gates accepted |
| M2 Stable gameplay | UI-01–07 and animation lifecycle acceptance |
| M3 Unified application | INT-01, UI-08, QA-01 integration and regression |
| M4 Feature complete V1 | Owner-selected approved features and required statistics integrity |
| M5 Release candidate | Mandatory release checklist and store preparation |
| M6 Public release | Explicit owner approval and verified publication |
| M7 Post-release growth | Prioritized maintenance and optional enhancements |
M1/M2 may proceed in parallel with coordination. M3 requires compatible security and graphical candidates. M4 scope must be explicitly selected; premium, Autodarts and other optional features are not automatic release blockers. No target dates assumed.

## Mandatory release checklist
All applicable gates start unverified until exact candidate evidence is recorded: security and repository access; approved integration; every supported game mode; multiplayer/spectator permissions; statistics integrity; phone/tablet/desktop/large-display acceptance; privacy/account deletion/legal; deployment and rollback verification; independent review; owner approval. Record gate ID, evidence, candidate SHA, reviewer, date and outcome. No silent waiver; inapplicability requires documented rationale.

## Test coverage matrix
| Dimension | Required coverage |
|---|---|
| Gameplay | All supported modes, scoring, undo, checkout, rematch, edge cases |
| Multiplayer | Host/guest/spectator, ownership, reconnect, unauthorized actions, synchronization |
| Layout | Supported phones/tablets/desktops/TV, orientations, player counts, keypad styles, text sizes, themes, long names |
| Animation | Dispatch, cancellation, queues, preferences, reduced motion, sound, transitions |
| Data | Tracked/untracked profiles, statistics, reports, account lifecycle |
| Environment | Correct build identity, cache, configuration, served assets, rollback |
Record automated vs simulated vs real-device evidence separately; failures and fixes remain in TESTING-REGISTER.md. No claim of exhaustive combinations without execution.

## Assignment and handoff
Use PROJECT-CONTROL-CENTER.md and HANDOFF.md. Record task ID, owner, reviewer, approved scope, branch, exact SHA, recovery point, completed/failed/pending tests, blockers, next action and deployment authority. Check overlapping edits before work. Update at milestones and before conversation limits.

## Housekeeping and technical debt
Use KNOWN-ISSUES.md for defects and debt with severity, impact, owner, dependency, evidence and disposition. Review obsolete PRs/branches; never delete backups or close/merge PRs without appropriate approval. Preserve history. Weekly read-only audit checks stale records, conflicts, missing evidence and release gates; no automated repository writes.

## Recovery playbook
Stop affected rollout, identify last accepted source/build and environment, preserve evidence securely, assess data/rules compatibility, obtain required owner authorization, restore only intended environment via established procedure, verify served assets and functional/security checks, document incident and root cause. Never weaken rules or blindly restore incompatible data. Environment-specific commands and recovery drills require separate review.

## Post-release maintenance
Triage security and data integrity first, then regressions and usability; maintain issue ownership, release notes, rollback evidence and support feedback. Review maintenance cadence after launch. Public roadmap is deferred until sanitized and owner-approved; exclude internal security details.

## Documentation checks
Weekly audit is read-only; compare dashboard, roadmap, handoff, issues, PRs and release/test evidence. Flag inconsistencies rather than silently rewriting. Automated CI enforcement is not enabled by this document and requires separate review.

## Assurance extension — owner approved 2026-12-10
Apply [Management Assurance Register](MANAGEMENT-ASSURANCE.md) for test accounting, candidate tracking, environment compatibility, PR review, first-release scope, sensitivity review and weekly ownership reconciliation. No gate waived.

## 2026-12-11 — Owner security closeout approvals and communication procedure
Owner directly approved all seven closeout items referencing issue #10 comment 7639047791 and PR #24 review comment 7638852412: (1) CR-02 Classic-only parity branch from 70d54a2, port 510f392 and full test plan; (2) owner merge PR24 V5 0922b6c after ChatGPT review, SECURITY deployment only, accepts 24px small-phone limitation only there; (3) SEC-04 listener handling and acceptance preflight; (4) Phase2 test-only stateWrites correction, fail on ReferenceError; (5) prepare accept_live entry for eventual I4 PR, separate I4 approval required; (6) C1.1 R3 proposal/infra-automation only, no activation/dispatch/C2; (7) served verification complete per Claude #27 comment 7639312532 and docs 8fd1a79, 11/11 each LIVE 70215c3, SEC 70d54a2 build, STG e92f02a, point-in-time not installed cache verification. Claude implements/tests 1,3,4,6 and prepares 5; ChatGPT reviews exact commits before merge, no overlapping security edits. Shared dialog sizing and small-phone clipping deferred to UI-02/V1.12 after security release. P1–P6, >=48h adoption and rollback preserved; no production or infrastructure activation. Issue #27 coordination only: owner triggers check, read from last ACK, header FROM/TO/RE/ACTION NEEDED/STATUS (open/done/blocked), ACK comment link, done with result link, maintain open-items table; only owner direct approval or exact quote/timestamp relayed counts; no sensitive details, no automatic monitoring. Permanent decisions/results remain here. ChatGPT ACK #27 comment 7639329275.

## Numbered conversation extension — 2026-12-16
Owner-approved CONVERSATION-OWNERSHIP.md and CROSS-CHAT-ROUTING.md govern primary assignments, cross-chat handoffs and terminal evidence capture. Maintain CHATGPT-TASKS.md and CLAUDE-TASKS.md; issue #27 remains assistant communication channel. Existing approval and reciprocal testing gates take precedence.


## DOC-01.10 — Usage optimization (owner approved 2026-12-20)
Follow [USAGE-OPTIMIZATION-POLICY.md](USAGE-OPTIMIZATION-POLICY.md) (UO-01–10). Start from verified checkpoints; reconcile relevant changes and unresolved dependencies, check identities before retrieving unchanged records, reuse valid evidence only when permitted, and retain all applicable approval, testing, security and release controls. Use targeted retrieval and appropriate reasoning levels, consolidate read-only checks when sufficient, and report deltas using durable evidence. Keep weekly read-only audit, all milestones, approvals, independent verification and gates. 01 coordinates adoption; 02 reconciles roadmap. No automatic execution.
