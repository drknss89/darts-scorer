# APP-02 — Game Instructions Library (content draft)

2026-12-16 | APP-02.4 | Under review, not implemented or released.

Source: main index.html blob 9f8e73b254f9189fc253ccc98015c98c30bca51a; scoped cross-branch audit in ROADMAP.md. This describes current application rules, not universal tournament rules. All examples are manually derived; runtime verification pending. Shared controls: existing setup How to Play and gameplay menu How to Play remain; proposed home library and direct header access are not implemented. Back/Undo availability depends on match state and permissions. Online players must not bypass turn or ownership controls. Options shown in active help must reflect actual match configuration. No new dependencies or permissions.

## X01

### 1. 601

**Objective:** Reduce your starting score of 601 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 601 this leaves 516. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 2. 501

**Objective:** Reduce your starting score of 501 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 501 this leaves 416. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 3. 301

**Objective:** Reduce your starting score of 301 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 301 this leaves 216. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 4. 101

**Objective:** Reduce your starting score of 101 to exactly zero.

**Setup:** Straight or double in; straight or double out; configured legs, sets and starting order.

**How to play and score:** Throw up to three darts per visit. Straight in counts every dart; double in counts only the opening double and subsequent darts. Subtract the visit total. Double out requires a final double (inner bull counts); straight out allows any finishing segment. Going below zero busts; double out also busts on leaving one or reaching zero without a double. A bust restores the visit's starting remainder.

**Example:** T20 + S20 + S5 = 85; from 101 this leaves 16. With 40 left, D20 finishes a double-out leg.

**Winning:** First to zero wins the leg; a majority of configured legs wins a set, and a majority of sets wins the match.

**App controls:** Enter the counted visit total and submit. Report finishing darts and double attempts when prompted. With Tap-to-Set enabled, enter the remaining score instead where available. Aggregate entry cannot independently verify the physical opening or finishing segment; report accurately. Impossible totals or impossible exact double-out finishes may be rejected rather than recorded as a bust.

### 5. Medley

**Objective:** Win a match combining 501 and Cricket.

**Setup:** Configured legs/sets, 501 in/out modes and Cricket points mode.

**How to play and score:** Alternate 501 on odd legs and Cricket on even legs. On the deciding leg of a set, throw for bull; the closest player chooses 501 or Cricket and starts. Follow the chosen game's rules.

**Example:** In a best-of-three set, win 501, lose Cricket, then play the bull-selected deciding game.

**Winning:** Majority of legs wins the set; majority of sets wins the match.

**App controls:** Record the bull-off winner and game choice when prompted. Use the active game's scoring controls; consult the 501 or Cricket article for scoring.

## Cricket

### 6. Cricket

**Objective:** Close 15–20 and bull while meeting the points requirement.

**Setup:** With points or no points; configured match format.

**How to play and score:** Single = one mark, double = two, treble = three; outer bull one, inner bull two. Three marks close a target. With points, surplus marks score face value while any opponent remains open. No-points mode ignores surplus marks.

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

**How to play and score:** Targets: 20,19,18,Wild,17,16,15,Wild. Wild selects 12–20 or bull. Open counts all target segments; Masters only trebles or inner bull on bull rounds. Dart position multipliers are 1,2,3; final round 1,3,5. No scoring hit deducts three times target face value (bull 75).

**Example:** On 20, S20 + D20 + T20 scores 20+80+180=280. Three misses deduct 60.

**Winning:** Highest total after eight rounds; equal best totals tie.

**App controls:** Use target-specific buttons in actual dart order; record misses and end turn.

## Party

### 9. Killer

**Objective:** Be the last player alive.

**Setup:** Choose 3 or 5 lives; select unique numbers 1–20 or bull.

**How to play and score:** Build lives on your own number: single 1, double 2, treble 3. Reach exactly the chosen limit to become a killer; exceed it and you are out. Killers subtract marks from opponents who have had a turn. Hitting your own number as a killer eliminates you. Below the limit you lose killer status; below zero you are eliminated. Zero lives is still alive.

**Example:** With a 3-life limit, S7 then D7 makes a player assigned 7 a killer. A victim on 2 lives hit by D of their number reaches zero; another single eliminates them.

**Winning:** Last surviving player wins the leg; configured match format applies.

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

**How to play and score:** Aim at the round number, starting at 1. Only that number scores face value times multiplier. Single, double and treble of the same target in one visit wins immediately.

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

**App controls:** Use Double, Triple, Single or Miss for the actual dart; End Turn keeps the last result.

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

**App controls:** Enter visit total and submit; impossible three-dart totals are rejected.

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

**Example:** Finish 158 and advance to 160. A three-dart 121 finish locks 121. A failed attempt above a banker cannot drop below it.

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
