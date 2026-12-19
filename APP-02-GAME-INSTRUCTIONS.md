# APP-02 — Game Instructions Library (content draft)

2026-12-16 | APP-02.4 | Under review, not implemented or released.

Source: main index.html blob 9f8e73b254f9189fc253ccc98015c98c30bca51a; scoped cross-branch audit in ROADMAP.md. This describes current application rules, not universal tournament rules. All examples are manually derived; runtime verification pending. Shared controls: existing setup How to Play and gameplay menu How to Play remain; proposed home library and direct header access are not implemented. Back/Undo availability depends on match state and permissions. Online players must not bypass turn or ownership controls. Options shown in active help must reflect actual match configuration. No new dependencies or permissions.

## X01

### 1. 601

**Objective:** Reduce your starting score of 601 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Singles, doubles and trebles score face value times their multiplier; outer bull scores 25 and inner bull 50. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 601 this leaves 516. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit; enter zero for a physical bust that cannot be represented by the aggregate total. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 2. 501

**Objective:** Reduce your starting score of 501 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Singles, doubles and trebles score face value times their multiplier; outer bull scores 25 and inner bull 50. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 501 this leaves 416. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit; enter zero for a physical bust that cannot be represented by the aggregate total. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 3. 301

**Objective:** Reduce your starting score of 301 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Singles, doubles and trebles score face value times their multiplier; outer bull scores 25 and inner bull 50. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 301 this leaves 216. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit; enter zero for a physical bust that cannot be represented by the aggregate total. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 4. 101

**Objective:** Reduce your starting score of 101 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Singles, doubles and trebles score face value times their multiplier; outer bull scores 25 and inner bull 50. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 101 this leaves 16. D8 then finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit; enter zero for a physical bust that cannot be represented by the aggregate total. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 5. Medley

**Objective:** Win a match combining 501 and Cricket.

**Setup:** Configured legs/sets, 501 in/out modes and Cricket points mode.

**How to play and score:** Each set starts with 501. Alternate 501 on odd legs and Cricket on even legs until the scheduled deciding leg of the set, if reached. Throw for bull; the closest player chooses 501 or Cricket and starts. Follow the chosen game's rules.

**Example:** In a best-of-three set, win 501, lose Cricket, then play the bull-selected deciding game.

**Winning:** Majority of legs wins the set; majority of sets wins the match.

**App controls:** Record the bull-off winner and game choice when prompted. Use the active game's scoring controls; consult the 501 or Cricket article for scoring.

## Cricket

### 6. Cricket

**Objective:** Close 15–20 and bull while meeting the points requirement.

**Setup:** With points or no points; configured match format.

**How to play and score:** Single = one mark, double = two, treble = three; outer bull one, inner bull two. Three marks close a target. With points, surplus marks score face value while any opponent remains open. Universally closed targets do not score. No-points mode ignores surplus marks.

**Example:** With two marks on 20, T20 closes it and scores 40 if an opponent is open and points are enabled.

**Winning:** Close all seven targets and have at least as many points as every opponent; in no-points mode simply close all seven first.

**App controls:** Select target and multiplier for each dart; record misses and end turn. Use Back/Undo to correct an entry.

### 7. Cut-Throat Cricket

**Objective:** Close all seven Cricket targets while keeping your points low.

**Setup:** Points are mandatory; configured match format.

**How to play and score:** Use Cricket marks. Surplus marks on a closed target add points to each opponent still open on it. Once everyone closes it, no surplus points are awarded.

**Example:** With 20 closed, T20 adds 60 to each opponent still open on 20, not to you.

**Winning:** Close all seven and have no more points than any opponent.

**App controls:** Enter target and multiplier, record misses, end turn; correct mistaken darts with Back/Undo.

### 8. Hammer Cricket

**Objective:** Achieve the highest total over eight rounds.

**Setup:** Open or Masters.

**How to play and score:** Targets: 20,19,18,Wild,17,16,15,Wild. Wild selects 12–20 or bull and is revealed when that round is current. Open counts all target segments; Masters only trebles or inner bull on bull rounds. Dart position multipliers are 1,2,3; final round 1,3,5. No scoring hit deducts three times target face value (bull 75).

**Example:** On 20, S20 + D20 + T20 scores 20+80+180=280. Three misses deduct 60.

**Winning:** Highest total after eight rounds; equal best totals tie.

**App controls:** Use target-specific buttons in actual dart order; record misses and end turn.

## Party

### 9. Killer

**Objective:** Be the last player alive.

**Setup:** At least two players. Choose 3 or 5 lives; select unique numbers 1–20 or bull.

**How to play and score:** Build lives on your own number: single 1, double 2, treble 3; outer bull 1, inner bull 2. Reach exactly the chosen limit to become a killer; exceed it and you are out. Killers subtract marks from opponents who have completed their first turn. Hitting your own number as a killer eliminates you. Below the limit you lose killer status; below zero you are eliminated. Zero lives is still alive.

**Example:** With a 3-life limit, S7 then D7 makes a player assigned 7 a killer. A victim on 2 lives hit by D of their number reaches zero; another single eliminates them.

**Winning:** Last surviving player wins the game.

**App controls:** Pick or randomly assign numbers using setup controls; enter actual target and multiplier. Rejected attacks do not count as accepted darts.

### 10. Halve-It

**Objective:** Finish with the highest score after 12 rounds.

**Setup:** Fixed sequence; choose a target on Choice round.

**How to play and score:** Start at zero. Targets: 20, Even, 19, Odd, 18, Triple, 17, Double, 16, Choice, 15, Bull. Number/Choice rounds count only that number; Triple/Double count any matching multiplier; Bull counts both bulls. Even/Odd uses the entire visit total, which must be positive and match parity. No qualifying score halves the running total, rounded up.

**Example:** 45 with no qualifying hit becomes 23. On Even, 20+5+1=26 adds 26; zero halves the total.

**Winning:** Highest total after Bull; equal best totals tie.

**App controls:** Select target on Choice; enter individual darts or visit total on Even/Odd; end turn.

### 11. Shanghai

**Objective:** Score highest or win immediately with a Shanghai.

**Setup:** 7 or 20 rounds.

**How to play and score:** Aim at the round number, starting at 1. Only that number scores face value times multiplier. Single, double and treble of the same target in one visit wins on submission without equalizing turns.

**Example:** Round 7: S7+D7+T7=42 and an instant win.

**Winning:** Shanghai wins immediately; otherwise highest total after final round, with ties possible.

**App controls:** Enter actual target hits and misses, then end turn.

### 12. Baseball

**Objective:** Score the most runs in nine innings.

**Setup:** Fixed nine innings.

**How to play and score:** Aim at the inning number, 1–9. Single scores one run, double two, treble three; other numbers score zero.

**Example:** In inning 4, S4+T4+miss scores four runs.

**Winning:** Highest runs after nine innings; equal best totals tie.

**App controls:** Record each hit using target multiplier or miss; end turn.

### 13. Golf

**Objective:** Complete nine holes with the lowest total.

**Setup:** Fixed nine holes.

**How to play and score:** Aim at hole number 1–9. Throw up to three darts. Only the last dart counts: double 1, treble 2, single 3, miss 5. Stop after any dart to keep its score.

**Example:** On hole 6, D6 first gives 1; end turn immediately. If you throw again and miss, the last-dart score becomes 5 unless you improve with a remaining dart.

**Winning:** Lowest total after nine holes; equal best totals tie.

**App controls:** Use Double, Triple, Single or Miss for the actual dart; KEEP SCORE keeps the last result.

## Practice

### 14. Around the Clock

**Objective:** Hit 1–20 then bull in order.

**Setup:** Standard variant.

**How to play and score:** Any segment of the current number counts once; either bull completes the sequence. A hit advances immediately; misses leave the target unchanged. Up to three darts per visit.

**Example:** S1, T2, D3 in one visit advances to 4.

**Winning:** First to finish wins; solo aim for fewest darts.

**App controls:** Press Hit only for the displayed target or Miss; target updates after each hit.

### 15. Doubles Around the Clock

**Objective:** Hit D1–D20 then inner bull.

**Setup:** Doubles variant.

**How to play and score:** Only the current double counts; inner bull is the final target. Advance immediately on a hit; up to three darts per visit.

**Example:** D1, S2, D2 advances to D3.

**Winning:** First to finish wins; solo aim for fewest darts.

**App controls:** Use Hit only for the displayed double or Miss; camera input validates multiplier.

### 16. Trebles Around the Clock

**Objective:** Hit T1–T20 then bull.

**Setup:** Trebles variant.

**How to play and score:** Only the current treble counts on numbers; either bull completes the game. Advance immediately on a hit; up to three darts per visit.

**Example:** T1, D2, T2 advances to T3.

**Winning:** First to finish wins; solo aim for fewest darts.

**App controls:** Use Hit only for the displayed treble or Miss; either bull is valid at the end.

### 17. Bob's 27

**Objective:** Build the highest surviving doubles score.

**Setup:** Fixed 21 rounds.

**How to play and score:** Start at 27. Throw three darts at D1 through D20, then inner bull. Each hit adds the double value; zero hits deducts that value once. Below zero eliminates you; zero survives.

**Example:** Two D5 hits add 20; no D5 hits deduct 10.

**Winning:** Highest surviving total wins. If all are eliminated, most turns survived wins; equal best results tie.

**App controls:** Enter the number of successful doubles (0–3) for the current round.

### 18. Count-Up

**Objective:** Score as many points as possible.

**Setup:** 8 or 10 rounds.

**How to play and score:** Throw three darts per round and add all scored points; misses zero. No checkout or bust rule.

**Example:** T20+T20+S20 adds 140.

**Winning:** Highest total after configured rounds; equal best totals tie.

**App controls:** Enter visit total and submit; impossible three-dart totals are rejected. With Tap-to-Set enabled, enter the new running total instead.

### 19. JDC Challenge

**Objective:** Maximize points across three practice sections.

**Setup:** Fixed sequence.

**How to play and score:** Section 1: three darts each at 10–15. Section 2: one dart each at D1–D20 then inner bull, three targets per visit; doubles 50, inner bull 100. Section 3: three darts each at 15–20. In both Shanghai sections, target segments score face value times multiplier and a single+double+treble in one visit adds 100.

**Example:** At 15, S15+D15+T15=90 plus 100 bonus =190. D1 hit, D2 miss, D3 hit gives 100.

**Winning:** Highest total wins; maximum 3,380; equal best totals tie.

**App controls:** Enter target hits/misses; in doubles section use Hit/Miss for each displayed double.

### 20. 121 Ladder

**Objective:** Climb from 121 to 170 using double-out checkouts.

**Setup:** Unlimited attempts; solo or shared ladder with alternating visits.

**How to play and score:** Nine darts per target. Success advances to next finishable target; failure drops to previous finishable target but never below 121 or your banker. Finish in at most three darts to lock a higher banker. Skip 159,162,163,165,166,168,169. Bust below zero or leaving one uses the visit and leaves remainder unchanged.

**Example:** Checkout 130 with T20 + T20 + D5 in three darts to establish banker 130 (assuming no higher banker). Advance to 131; a failed attempt returns to 130, and repeated failures cannot drop below 130. A successful 158 advances to 160.

**Winning:** Finish 170 or choose End game; score is highest checkout. Engine ranks equal best by successful finish count if applicable; shared ladder normally has one result.

**App controls:** Enter visit totals, report finishing darts when prompted; use remaining-score entry where enabled. End game in menu records a finished result after confirmation.

### 21. Catch 40

**Objective:** Earn points checking out 61–100.

**Setup:** Fixed 40 targets; six darts per target.

**How to play and score:** Double out in up to two visits. Move to next number after success or exhaustion. Finish in one or two darts: 3 points; three: 2 (except 99, which earns 3); four to six: 1; failure: 0. Bust below zero or leaving one consumes visit and preserves remainder.

**Example:** 61 via T15+D8 in two darts earns 3; 99 via T19+S10+D16 in three darts earns 3; a five-dart finish earns 1.

**Winning:** Highest points after 40 targets wins; maximum 120; equal best totals tie.

**App controls:** Enter visit totals, report finishing darts when prompted, use remaining-score entry where available.

## Review gates

Confirm exact control labels and availability on all branches and unpublished candidate; test examples and modal return, pending entries, undo, online/spectator, bot/camera, responsive layouts and accessibility. Only the owner-approved Catch 40 three-dart 99 exception is authorized; other scoring changes require separate approval. Claude independent review and owner acceptance required before controlled integration. The 121 attempt-limit finding was withdrawn; no new limit is proposed. JDC maximum calculation: 6 × sum(10–15 and 15–20) + 12 × 100 + 20 × 50 + 100 = 3380. Catch 40 one-dart award is helper behavior, not a claim that targets 61–100 can be finished in one dart.


## 2026-12-19 — APP-02.7 instruction reconciliation and isolated regression
ChatGPT (03 — Gameplay), owner direct A&P 2026-12-19 (exact timestamp unavailable). Candidate 348226a44b00e057c146b9fd38f2cbaebc121510 on feature/app-02-game-instructions; index blob 0745fac9e70106ec71730e2af53870e255ce42a0. Recovery baseline 951e37a7b03403d58887bc6e6d93a54bbdab41ae and management baseline 0a098824a9fcb6ccb5576720f7449d5a1974d8ad; durable backup refs verified. See [APP-02.7 evidence and scope](APP-02-7-REGRESSION.md). Only instructionArticles and rulesFor text changed; all other source identical. 21/21 modes exercised/completed in extracted-function scenarios (two corrected Cricket test expectations); final 21/21 article string-render and first-action undo checks. 76 successful and 2 original failed case executions across revisions, separate from historical 687, not unique assertions or full acceptance. 0/21 full certification. Browser, storage, full stats/persistence, multiplayer, accessibility, device and reciprocal Claude review pending. No merge, hosted diagnostics, infrastructure activation or deployment. All existing holds and release gates retained.
Supersedes initial draft status; historical V1 unchanged.


### APP-02.7 Batch K — exact-candidate contextual help and Tap-to-Set PASS (2026-12-19)
Owner returned K COMPLETE on unchanged b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, Playwright1.65.2/Chromium159.0.8154.6. Contextual help21/21, setup help/library return11/11 (10 not applicable), configured 301 double-in/straight-out, Cricket no points, Hammer Masters, Killer5, Shanghai20, Count-Up10, initial Medley501; modal semantics, focus/Tab/Shift+Tab/Escape, saved-state preservation PASS. Tap-to-Set4/4: 501->416 (85), invalid179/undo; Count-Up140 invalid179/undo; Halve-It60->30 halving and60->80 addition, invalid parity/undo; Catch40 remainder20, four-dart checkout1pt, invalid entry/undo. Zero uncaught page errors; clean checkout. Supersedes C exact-candidate revalidation gap; retain C historical result separately. 29 successful complete-game scenarios/21 distinct modes unchanged; K adds partial/UI paths, not complete matches or unique aggregate assertions. Full certification0/21. Owner-reported synthetic browser, no real service, animation disabled, not independent/physical. Next L scoped local lifecycle: pending numeric entry and partial Cricket visit while help open, keyboard suppression, resume/undo; exact-candidate 501 completed record/rematch lineup/no-stats/owner exclusion and reload; Medley active rules after Cricket transition and deciding-leg selection, next-set restart. Vectors selected by contributor under existing APP02.7 approval; pending owner browser execution. 04/07/09 specialist responsive/statistics/historical integration acceptance and Claude reciprocal review remain pending; no duplicate HP05 testing or online/camera legacy diagnostics. c-log #42 read through7870982335 (74 comments), #27 through7870961017 (372 comments); no new03 assignments/ACKs. 08 #42 7870982335 Rev6i push independently skipped, static inventory42 reconciled, complete tree/parent/workflow hash and independent offline execution proposed for09, owner approval pending, no03 action. Claude APP02 ACK7870820968 queued. Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 preserved. No scoring edits, merge, hosted diagnostics, activation, deployment or gate waiver.


### APP-02.7 Batch L — lifecycle PASS and reciprocal source review reconciliation (2026-12-19)
ChatGPT, 03 — Gameplay #2 (same numbered ownership and c-log checkpoints), under existing APP-02.7 scoped regression approval. Owner returned L COMPLETE on feature/app-02-game-instructions b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba; remote head verified, Playwright1.65.2/Chromium159.0.8154.6. 3/3 lifecycle scenarios PASS, zero uncaught page errors, application checkout reported unchanged. 501: pending180 preserved through help, cancelled checkout preserves state, completed record undo/recompletion, rematch lineup/starter/no-stats, owner exclusion and record persistence. Cricket: partial visit help/reload/undo, visit committed exactly once. Medley: Cricket active instructions, deciding-leg Cricket instructions, next-set501 restart and help. Ten named functional checks, not ten unique test cases; do not inflate prior 29 complete-game scenarios (L is lifecycle coverage), 21/21 distinct completed modes, full certification0/21. Owner synthetic local browser evidence only; not independent execution, physical-device or live-service acceptance. No new failures reported; preserve historical D wording and G harness failures/corrections. No app changes or deployment.
Claude reciprocal read-only review PASS on exact candidate, #27 [7870873649](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7870873649) and banker-floor supplement [7871156518](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871156518). Supersedes prior queued source-review status, not pending independent execution. Claude reports recovery refs and three-commit index.html-only +19/-19 text diff against 951e37a7b03403d58887bc6e6d93a54bbdab41ae, no engine/security changes or defects. Two informational notes: Hammer wild targets visually revealed when current, but pre-rolled and not secret; Catch40 one-dart wording harmless but impossible on 61–100. No new defect or change authority. Supplement agrees H/I floor claim retraction, J tests and shared banker attribution; proposes additional descending skip vector 160 fail ->158 (159 impossible) with floor interaction. Not executed. Proposed separate Claude independent offline regression: exact baseline/candidate/recovery/clean preflight, masked-string token diff, 21 rules modes/options and article/search render, identical scoring/tlog/final state/winners on both SHAs (Killer, ATC variants, Bob27 tie, 121 banker/skip incl descending skip, Catch40 99 legal three/four dart and impossible two-dart negative control; no fabricated two-dart finish), exact candidate Catch40 prompt on99/other target and narrow overlay layout. Require sanitized logs and postflight; no live/Firebase, physical, merge, activation or deploy. Independent execution requires explicit scoped owner approval and coordination via01/09; source PASS is not execution or full certification. 04 responsive/device, 07 authoritative stats/career and 09 historical/integration/acceptance dependencies remain, coordinate without duplicating HP05. No additional scoring edits. Next: route lifecycle result and review to01/02/04/07/09; seek separate independent execution approval; specialist acceptance plans only within existing scope.
Management recovery parent 075c6a8505049f9f49ee312b65d9c9cfdb30b73c preserves 09 Rev6i offline evidence. Scans #42 through7871264356 (83 comments), #27 through7871317580 (376 comments), ACK relevant03 messages only. Rev6i independently accepted offline and single-use hosted diagnostic separately approved in08, owner-bound trigger only; no03 action or authority. Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, historical rerun prohibition, G4-01/02 pending, FB06/LD05 deferred, Option S/P1–P6/transition/adoption/rollback/G1–10 and all release gates. No merge, activation, deployment or gate waiver.


### 2026-12-19 — APP-02.7 reciprocal independent offline regression APPROVED
Owner direct reply "A&P" in 03 — Gameplay #2 after the scoped proposal; exact owner message timestamp unavailable. Relayed verbatim approval and scope to Claude [issue27 7871443889](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871443889) at 2026-12-19T17:25:27Z (12:25:27 EST relay, not approval timestamp); readback verified. Primary independent executor Claude, 03 gameplay owner, 01 coordination, 09 QA review, 02 roadmap. Exact remote feature/app-02-game-instructions b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba verified; compare baseline 951e37a7b03403d58887bc6e6d93a54bbdab41ae; preserve recovery refs and clean separate isolated offline checkouts. Approval authorizes independent token-level string-masked diff, rulesFor rendering all21 modes/configured variants, article/search/aliases, exact scoring/tlog/state/winner parity replay (Killer, ATC variants, Bob27 tie, 121 banker/shared/skips including fail160->158, Catch40 99 legal three/four-dart and impossible two-dart negative control), exact candidate Catch40 prompt99/other and narrow overlay layout. Require identity/recovery/scope preflight, sanitized evidence, tool versions, case counts, failure details and clean postflight; stop on unexpected results, propose corrections separately. No app changes, live/Firebase, physical, hosted diagnostics, merge, activation, deployment, assertion weakening or waived controls. Claude ACK/execution/evidence PENDING; no claim of independent execution. Source PASS #27 7870873649 and supplement7871156518 retained; 21/21 distinct owner complete paths, 29 completed scenarios, L3/3, 0/21 full certification unchanged. 04/07/09 specialist dependencies and HP05 ownership preserved. Management recovery parent 61293c542ba30fa7d8254a330562ac12105e418a; previous L evidence retained. #42 scanned through7871401420 (84 comments), #27 through7871425327 (379 comments) before relay. Rev6i hosted diagnostic reported FAIL exit1, single-use approval consumed, no rerun; separate 08/09 review, no03 action. Q5a FAIL617/618; Q5b/PR35/3E.2A/legacy/S0 HOLD; all Option S/P1–P6/transition/adoption/rollback/G1–10 and historical rerun restrictions preserved. No code changes or deployment. Next: await Claude ACK and independent evidence; coordinate specialist acceptance within authorized scope.
