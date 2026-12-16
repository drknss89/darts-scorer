# APP-02 — Game Instructions Library — Specification V1
2026-12-16 | Under review | Owner favorable review of draft, with 130 banker correction. Not implementation or release approval.
Baseline main ddf4f8f25136ffce5a8b5922bf92cb500cdb2766; index blob 9f8e73b254f9189fc253ccc98015c98c30bca51a. Issue #13. Source review only; recheck current integration target before coding.

## Requirements
One canonical registry keyed by CATS game IDs, all 21 modes; shared X01 template. Search/category filters, objective, setup, rules, winning, worked example, app controls. Home tile, game selection, options and player setup, direct gameplay header and retained menu, read-only spectator access. Signed-out access proposed subject to auth review; offline content without new network dependencies. Theme/text-size inheritance, keyboard/focus, responsive layout. No new settings. Generic library describes variants; contextual guides reflect actual settings or match.opts, not unrelated setup state. Medley shows match and current-leg guides. Preserve originating screen/menu and focus on close. No scoring, persistence, stats, permissions, intents or session changes from guide navigation. Never disclose future Wild targets. No wholesale graphical merge; security-first release and separate approvals preserved.

## Guide content
### 601 / 501 / 301 / 101 (four registry entries)
Objective: reduce respective starting score to zero. Up to three darts per visit; single/double/treble face value times multiplier, outer bull 25, inner 50. Straight-in counts all darts; double-in counts opening double and later darts only. Straight-out any scoring dart; double-out final double including inner bull. Overshoot bust; double-out leaving one or wrong finishing segment also bust. Restore pre-visit score. Win leg at zero; required majority of legs and sets (best of five requires three). Example: 80 = T20 + D10. Enter valid visit total, zero for bust, confirm finishing darts if prompted; Tap-to-Set remaining score when enabled. App cannot verify physical double from total alone.
### Medley
Alternate 501 and Cricket, restart each set with 501. Selected in/out and points settings apply. If scheduled deciding leg reached, bull-off winner chooses game and starts. Required majority of legs/sets wins. Example best of three: 501, Cricket, deciding choice if needed. Use active-leg controls.
### Cricket
Close 15–20 and bull with three marks; S/D/T one/two/three, outer/inner bull one/two. Excess marks score while opponent open; universally closed targets do not score. No-points mode only closure matters. Close all with points at least equal to every opponent, or close all in no-points mode. Example T20 closes, later D20 scores 40 if opponent open. Record darts and submit turn.
### Cut-Throat Cricket
Same targets/marks; excess marks add points to every opponent still open. Universally closed targets no score. Close all with points no higher than any opponent. Example closed 20 then T20 adds 60 to each open opponent. Record darts and submit.
### Hammer Cricket
Eight rounds 20,19,18,Wild,17,16,15,Wild. Wild from 12–20 or bull, revealed when current. Open counts all valid rings; Masters only treble or inner bull. Positional multipliers 1/2/3, final 1/3/5. No qualifying dart subtracts three times base target (bull 75). Highest wins; ties shared. Example third T20 normal round 180; no qualifying dart costs 60. Enter in order including misses.
### Killer
At least two players; unique number 1–20 or bull, manual/random assignment. Own hits build lives S/D/T 1/2/3, outer/inner bull 1/2. Exactly selected limit becomes Killer; exceeding eliminates. Killer attacks opponents after their first completed turn; invalid attacks not accepted. Own hit as Killer eliminates; below limit loses Killer status. Below zero eliminates, zero survives. Last standing wins. Example limit three: own double plus single. Record legal hits/misses.
### Halve-It
Start zero; 12 rounds 20, Even,19,Odd,18,Triple,17,Double,16,Choice,15,Bull. Number rounds count target value; Even positive even whole visit, Odd odd whole visit. Triple/Double qualifying segments; Choice select target before throw; Bull both bull segments. Zero scoring halves accumulated total rounded up. Highest wins, ties shared. Example 90→45→23. Enter totals for Even/Odd, individual darts otherwise.
### Shanghai
Selected rounds target 1 onward; only target scores face value times multiplier. Single+double+treble in same visit wins on submission without equalizing turns. Otherwise highest total, ties shared. Example S5+D5+T5=30 and Shanghai. Record darts and submit.
### Baseball
Nine innings target 1–9; single/double/treble one/two/three runs, other targets zero. Highest runs, ties shared. Example T4+D4+S4=6 runs. Record darts and submit.
### Golf
Nine holes target 1–9. Last dart determines score: double 1, treble 2, single 3, miss 5. Stop after any dart up to three. Lowest total, ties shared. Example D4 on hole four, keep one. Record attempts and KEEP SCORE (verify exact label).
### Around the Clock / Doubles Around the Clock / Trebles Around the Clock (three entries)
Targets 1–20 then bull. Standard any ring; Doubles only double; Trebles only treble. Each hit advances one target; miss does not. Doubles ends inner bull; other variants either bull. First completion wins immediately; solo minimize darts. Example hit 1/D1/T1 then 2/D2/T2 respectively. Record hit only if actual target and ring correct, otherwise miss.
### Bob's 27
Start 27; D1–D20 then inner bull. Three darts each; each hit adds double value; all misses subtract value once. Below zero eliminated, zero survives. Highest surviving score wins; if all eliminated most completed turns wins; ties shared. Example two D5 add 20, zero hits subtract 10. Enter hit count 0–3.
### Count-Up
Selected rounds, three darts each; all valid scores added. Highest total wins, ties shared. Example 60+100+140=300. Submit visit total or Tap-to-Set when enabled.
### JDC Challenge
Shanghai 10–15; then one dart each D1–D20 and inner bull, doubles 50 and bull 100; then Shanghai 15–20. Both Shanghai sections award +100 for S/D/T same visit. Highest wins; maximum 3380. Example S15+D15+T15=90+100=190. Follow displayed targets in order.
### 121 Ladder
Start 121, nine darts/three visits per attempt, double-out. Success advances next eligible checkout, failure drops one eligible target, never below 121 or banker. Finish within three darts to establish higher banker. Skip 159,162,163,165,166,168,169. Bust consumes visit, remaining unchanged. Shared ladder for multiple players alternating visits. Unlimited attempts until 170 completed or manual end. Ranking highest checkout then successful finishes. Owner correction: checkout 130 with T20,T20,D5, banker 130 (assuming no higher banker); advance 131, failure returns 130, repeated failures cannot drop below 130. Submit visit totals and confirm finishing darts.
### Catch 40
Targets 61–100, six darts/two visits each, double-out. Two darts earns 3 points, three earns 2, four–six earns 1, failure zero. Advance regardless; bust consumes visit, remaining unchanged. Highest points wins, max 120, ties shared. Example T11+D14=61, three points. Submit visit totals and confirm finishing darts.

## Acceptance tests and review gates
Registry exact 21 IDs/no duplicates; all guides render; search/filter empty state; variant settings and Medley context; independently validate examples, max scores, setup controls, ties and edge cases against pinned source and executed tests. Verify exact control labels, team/bot restrictions and signed-out access. Open/close each entry path, preserve focus and prior screen, pending score/checkout/undo, host/guest/spectator roles; compare match/history/stats and network writes/intents before/after. Online incoming updates must continue normally; do not freeze remote state or overwrite it on close. Test offline, supported themes/text sizes, keyboard, mobile portrait/landscape/tablet/desktop, long content and names. No external dependencies or permission changes. Regression all modes, security review, Claude independent review, staging and physical-device acceptance before separate production authorization.
## Handoff
Claude: independently review content and source assumptions, especially 121 banker, JDC maximum, Killer invalid attacks, Hammer Masters/bull, X01 manual bust, Medley and navigation isolation. Report exact source references, discrepancies, tests actually executed and proposed corrections. Review only; no implementation, merge, deployment or security changes. Animation G4–G10 hold preserved. Full runtime/cross-branch verification outstanding.
