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
