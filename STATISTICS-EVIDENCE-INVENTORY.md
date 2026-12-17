# DartFusion — Statistics and report evidence inventory

Checkpoint 07.05 | 2026-12-17 | Owner-approved documentation publication

Repository: drknss89/darts-scorer; branch: docs/project-management. Workspace 07 — Statistics & Game Reports. Baseline: 9325979172ef6777ac6be8f981418e95d0384edb.

## Scope and status

STAT-01 and REPORT-01 remain deferred pending security clearance; STAT-02 approved planning; FUT-03 proposed. Option S, legacy diagnostic hold, historical data preservation and all release gates remain binding. No application changes, statistical audit, runtime tests, security changes or deployment authorized. Identifiers below are proposed traceability labels, not new roadmap IDs or implementation approvals.

## Evidence register

| ID | Evidence | Status |
|---|---|---|
| EV-STAT-001 | Original six-page report PDF | Raw version 1 recovered; 123538 bytes; SHA-256 rechecked |
| EV-STAT-002 | Accepted V2 HTML report concept | Raw version 1 recovered; 30143 bytes; SHA-256 rechecked |
| EV-STAT-003 | Original redesign discussion | Historical context recovered; incomplete transcript |
| EV-STAT-004 | Original third-party comparison screenshots | Not recovered |
| EV-STAT-005 | Initial illustrative HTML concept | Raw version 1 recovered; 7986 bytes; SHA-256 rechecked; demonstration data only |
| EV-STAT-006 | GitHub feature and roadmap registers | Reconciled |
| EV-STAT-007 | Lineup retention PRs #21–23 | Previously verified |
| EV-STAT-008 | Forfeit handling PR #34 | Previously verified merged |
| EV-STAT-009 | Recovery/reporting PR #35 | Open, head 80e2741fd6a4052146b7a704810d7a5ccbae1902 at preflight |
| EV-STAT-010 | Current-leg editing issue #33 | Open; planning |
| EV-STAT-011 | Independent reference calculations | Deferred |
| EV-STAT-012 | Sanitized regression fixtures | Deferred |

All three recovered raw files match recorded SHA-256 fingerprints and Library byte counts. Fingerprints and original artifacts retained privately; no contemporaneous original digest available. Six-page PDF count and text extraction previously recorded; full visual inspection pending. HTML not executed. No statistical correctness certification. Do not publish raw artifacts, player identifiers, individual results, turn histories or private storage locators.

## Requirements inventory

IDs use heading prefix and sequential R numbers. Consolidated historical requirements and planning recommendations; not implementation approval.

### STAT-01 (22)

1. Accurate dart counts.
2. Accurate X01 three-dart averages.
3. Accurate Cricket MPR.
4. Accurate first-nine averages.
5. Valid checkout percentages.
6. Explicit scoring bucket boundaries.
7. Valid personal bests and eligible best legs.
8. Correct game, leg, set and match aggregation.
9. Correct medley aggregation.
10. Correct doubles and team attribution.
11. Guest profile attribution.
12. Respect disabled statistics tracking.
13. Undo consistency.
14. Current-leg editing consistency, immutable turn identity and atomic updates; edit-then-finish equals correct initial entry.
15. Rematch consistency and lineup retention.
16. Duplicate result prevention and idempotent delivery.
17. Recovery and interrupted-game handling.
18. Separate forfeit totals; exclude from ordinary match wins and personal records as established.
19. Local and online statistical parity.
20. Historical data preservation; no migration without approval and recovery point.
21. Consistent game-specific rules, including Catch 40 and full placement requirements where applicable.
22. Distinguish missing/untracked data from zero.

### STAT-02 (10)

1. Modern career dashboard.
2. Game-specific statistics.
3. Historical match browsing.
4. Personal bests and achievements.
5. Performance trends.
6. Individual and team comparisons.
7. Clear statistical labels.
8. Responsive theme-compatible layouts.
9. Consistency with verified report calculations.
10. Authorized player data access.

### REPORT-01 (18)

1. Preserve accepted V2 design baseline.
2. Modern Match Summary.
3. Detailed game and leg results, including starter and winner.
4. Player Performance.
5. Match Counts.
6. Performance Analysis.
7. Expandable turn histories.
8. Score progression charts using recorded turns; stop at last recorded turn.
9. Career integration.
10. Secure interactive web reports.
11. Summary email reports.
12. Detailed email reports.
13. PDF exports.
14. CSV exports.
15. Forfeit result presentation.
16. Consistent statistics across formats.
17. Responsive layouts and print support.
18. Privacy, consent, minimal disclosure, authorized access and account deletion compatibility.

### FUT-03 (5)

1. Advanced spectator performance statistics.
2. Individual and team comparisons.
3. Consistency with gameplay statistics.
4. Read-only spectator access.
5. Privacy-aware disclosure.

## Preserved observations (not new audit findings)

OBS-01 dart header/detail discrepancy; OBS-02 suspicious best-leg record; OBS-03 cumulative versus exclusive scoring buckets; OBS-04 unavailable checkout percentage; OBS-05 untracked checkout attempts; OBS-06 individual/team aggregation; OBS-07 forfeits; OBS-08 duplicate/missing online results; OBS-09 undo/edit consistency; OBS-10 ambiguous compact labels. Initial concept uses illustrative exclusive buckets and distinguishes untracked attempts from zero; exact production definitions remain to be verified. V2 preserves source values, not corrected or certified values.

## Dependencies and next actions

01 coordinates approvals and issue #27; 02 reconciles roadmap; 03 gameplay rules; 04 presentation; 06 online/spectators; 08 security and privacy; 09 independent QA and release gates; 10 publication/privacy disclosures. ChatGPT leads assigned non-security work; Claude independently reviews implementation. Refresh exact candidate and security status before implementation. Obtain applicable authorization, preserve recovery point, independently audit STAT-01, scope corrections, test and independently review, then resume STAT-02/REPORT-01 under approved scope. FUT-03 remains future. Preserve G.1–G.10 and applicable security, integration, privacy, legal and device acceptance gates. No merge/deployment implied.

Remaining limitations: original comparison screenshots unavailable, no historical hashes, no full visual PDF inspection, no statistical or runtime tests. Documentation publication only; no raw artifacts or private fingerprints published. Existing roadmap statuses and approvals unchanged.
