# DartFusion Spectator Design Specification V1
Version 1.0 — 2026-12-17. Owner approved all eight sections for documentation publication only. SPEC-01–06; no implementation, merge, activation or deployment authorization. Existing roadmap and ownership controls prevail.

## Evidence and limitations
Historical conversation reconciliation records approved simplified/extended and Classic/Precision concepts, starter indicator correction, full placements and Cricket closure persistence. Indexed descriptions of Neon 501 Spectator Showdown.png and Cricket Spectator Mode: Ryan Wins.png recovered; original artwork, prototype and verbatim approval transcripts not recovered. Reconstructed previews in conversation 06 are illustrative, not original assets or final visual acceptance. Existing source audit found history, match.legStarter, match.cur and hardened spectator role foundations; dedicated presentation implementation not established. No runtime tests performed for this specification.

## 1. Styles and modes (SPEC-01–03)
Two independently selectable styles, each with Simplified/TV and Extended modes: Classic Broadcast (horizontal scoreboard) and Precision Broadcast (circular score panels, animated progress rings, illuminated active player, curved side-mounted checkout tiles, leg/set counters, rotating statistics and celebrations). Preserve curved inner edges following score circle; do not reinstate rejected small dart icon beneath score.
Simplified prioritizes distance readability, names, large scores, current thrower, starter, match progress, checkout suggestions where applicable, placements and celebrations. Extended adds complete visit history, previous-leg history and detailed/final statistics where available. Four configurations share one authoritative state.
Preferences are independent per spectator device: style, detail, celebrations, sound and rotating statistics. Proposed defaults and persistence require implementation review. Respect themes, custom colors, text scaling, contrast and reduced motion. Black/purple broadcast styling and metallic titles are references, not fixed colors; gold/silver/bronze denote confirmed placements.

## 2. Starter and current thrower (SPEC-04)
Keep starter visible throughout leg; update on new leg. Current thrower follows authoritative turn state. Both may identify same player. Clearly distinguish without relying solely on color. Existing match.legStarter and match.cur are source foundations; no scoring changes authorized.

## 3. Multiplayer and Cricket (SPEC-05)
When continued-placement play is enabled, first finish does not end match. Keep finished players and authoritative positions visible; remaining players continue, with updated turn order and scores. Show complete final standings; do not infer finishing position from score alone. Cricket marks and points remain visible; universally closed targets stay closed after first place, with visible locked state. Valid authorized correction/undo restores authoritative state; spectator must not enforce scoring independently. Historical 501 four-player and Cricket three-player artwork descriptions support these requirements.

## 4. Game-specific displays
01: remaining scores, averages, checkout, legs/sets. Cricket: marks, points, closed targets. Count-Up: totals, rounds, last visit. Shanghai: target, round, standings. Halve-It: target, score, halving. Killer: lives, numbers, eliminations. Around the Clock: target/progress. Baseball: inning/runs. Golf: hole/strokes. Checkout practice: target, attempts, lives/progress. Medley: current game, match progress and cumulative results. Broader coverage is planning scope only, subject to actual supported game rules and statistics.
Use shared universal checkout logic: photographed routes 41–170, existing 2–40, alternatives where appropriate, guest-neutral/no preferred-double personalization. Named checkout celebrations reflect actual recorded darts, not suggested route; do not invent dart-level detail.
Celebrations: 180, Round of 9, 100+ checkout, Big Fish 170, Little Fish 130, Game Shot, Winner, Halve-It reduction, Killer Danger Heart/elimination. Respect independent preferences; do not delay sync. Cancel stale effects on undo/correction/replacement/applicable leg transitions; coordinate 05.

## 5. Shared architecture and permissions
Proposed: authoritative scoring state -> hardened synchronization -> presentation-only spectator view model -> four configurations. No separate scoring engine or authoritative spectator writes. Authorized match/history viewing, local preferences and leaving allowed. Score submission, undo, turn edit, seat claim, match settings, state modification, join approval and unauthorized private records denied by hardened authorization, not UI alone.
Connection states: connected, reconnecting, delayed/stale, disconnected, ended/revoked. Never label stale data live. Reject obsolete revisions, deduplicate, recover authorized history on reconnect. Preserve current-leg editing requirements, per-game undo removal only after verified replacement, separate forfeit statistics and existing owner decisions. Coordinate security and gameplay owners.

## 6. SPEC-06 local broadcasting — PROPOSED ONLY
Local scoring independent of internet. Opt-in confirmation; reuse match-code location, red WiFi inactive/no code; connecting state; green code only after authenticated successful publication. Copy/share, stop, mid-match state/history, continuity across legs/sets/medley where supported, reconnect/resync and cleanup. Spectators read-only, never scoring participants; owner-only authenticated publication, minimal data, consent/privacy. Network loss never interrupts local scoring. Review architecture/security separately before implementation. No activation authorized.

## 7. Proposed phases
S0 security/integration readiness (HOLD); S1 shared foundation; S2 Classic both modes; S3 starter/placements/Cricket; S4 Precision both modes; S5 cross-game expansion; S6 local broadcast (separate approval); S7 release acceptance. Sequence is planning only; existing priorities and gates prevail.

## 8. Proposed acceptance register
| ID | Requirement | Status |
|---|---|---|
| SP-T01 | Classic Simplified | NOT TESTED |
| SP-T02 | Classic Extended | NOT TESTED |
| SP-T03 | Precision Simplified | NOT TESTED |
| SP-T04 | Precision Extended | NOT TESTED |
| SP-T05 | Independent preferences | NOT TESTED |
| SP-T06 | Starter | NOT TESTED |
| SP-T07 | Current thrower | NOT TESTED |
| SP-T08 | Complete history | NOT TESTED |
| SP-T09 | Leg/set/medley transitions | NOT TESTED |
| SP-T10 | Full placements | NOT TESTED |
| SP-T11 | Cricket closure persistence | NOT TESTED |
| SP-T12 | Write restrictions | Existing test foundation; not rerun |
| SP-T13 | Late join/history | Existing test foundation; not rerun |
| SP-T14 | Reconnect/revision ordering | PENDING |
| SP-T15 | Animation cancellation/deduplication | PENDING |
| SP-T16 | Theme/text scaling | NOT TESTED |
| SP-T17 | Physical TV readability | NOT TESTED |
| SP-T18 | Phone/tablet | NOT TESTED |
| SP-T19 | Long-match performance | Existing test foundation; not rerun |
| SP-T20 | Local broadcast lifecycle | HOLD |
Representative resolutions: 3840x2160, 1920x1080, 1366x768, 1024x768, 844x390, 320x568. Test actual supported games and device configurations. Exact candidate identity, automated regression, reciprocal independent execution/review, owner visual acceptance, physical devices and explicit release approval required. P1–P6, Option S, 48h adoption/rollback, legacy G.4C.5-D hold and G4-01/02 hardened verification remain controlling.

## 9. Coordination and checkpoint
06 owns spectator workstream; 01 coordinates approvals/c-log; 02 owns roadmap/queues; 03 gameplay scoring; 04 presentation/theme; 05 animation lifecycle; 07 statistics; 08 security (Claude leads); 09 independent QA. Follow CONVERSATION-OWNERSHIP.md and CROSS-CHAT-ROUTING.md. No ownership transfer. Historical Q5a 617/618 FAIL; Q5b/PR35 HOLD; rev6e 8b752d224457eb69710197c48334963c16db062e reported 121/121 offline, independent full-suite evidence and fresh exact-SHA approval required before hosted diagnostic. No served identity verification. Original artwork recovery pending. Documentation approval only; SPEC-06 remains proposed. No roadmap edits or application/deployment changes. Next: route published revision to owners for reconciliation and planning only.
