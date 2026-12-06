# Scoreboard alignment and automatic round scrolling: completion report

**Status:** implemented, tested in simulation, **staging branch only**. Nothing deployed; production untouched.

## Revision 2: last-turn figure on the score's baseline (commit `3c17de9`)
Requested after the first review. In round games and Halve-It (Shanghai, Halve-It, Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC, Around the Clock), the last-turn figure ("+11") no longer sits on a line of its own.
- **Position:** it stays at the card's edge (left in the Professional styles, outer edge in Classic) and shares the **baseline** of the score. The score stays exactly centred under the name.
- **Card size:** Professional-style cards in these games are about 18px shorter, which gives the board more room.
- **Tight cards:** if a figure would come within 6px of the score, every card's score shrinks together by up to 22%. It scales towards its own baseline, so card heights don't change. If that isn't enough, the figures go back to their own line and stay there for the rest of that game, so they don't flip back and forth.
  - In real play this happened only in Classic on 344–360px phones. In the Professional styles it happened only with simulated 3–4 digit scores on those phones.
- **Unchanged:** X01, Cricket and checkout practice keep their figures line (average and legs are too long to sit beside the score).
- **Re-checked after this change:**
  - Behaviour tests: 96/96.
  - Alignment: 176 combinations, 5,408 card measurements; 0 cards off-centre by more than 1px; baseline difference 0px.
  - 9,750 card states: no figure closer than 3px to the score.
  - Card heights constant during real games.
- **Screenshots:** the attached comparison images now show this version.

| | |
|---|---|
| Base (what permanent staging serves) | `staging/professional-v2` @ `f18edd4` (app code = `professional-gameplay-ui` @ `16e8f75`) |
| Feature branch (app code, production config) | **`scoreboard-alignment`** @ `3c17de9` (5 commits on `16e8f75`) |
| Staging branch (staging config, ready to deploy) | **`staging/scoreboard-alignment`** @ `f2c93ea` (= `f18edd4` + merge of the feature branch; `scripts/build-staging.sh` passes, 11 files) |
| Production | `main` @ `0d1af8f`, unchanged; GitHub Pages not touched |
| Files changed | `index.html` only (+114 / −6 lines). Both branches carry the identical change set. |

---

## 1. Confirmed root causes

### Issue 1: name and score not on the same centreline
1. **Classic style:** the score box was a flex row `[figures][score]`, with the score set to `flex:1; text-align:center`. That centres the score in the space **left over after the figures column**, not in the card.
   - The figures column holds last turn, average, legs or sets, and has `min-width:34px` plus a 6px gap. So the score sat about 20px right of the name's centre on left cards, and about 20px left on right cards (`row-reverse`).
   - The offset changed with the figures: an empty column on the first turn, `+7` vs `+180`, `45.6` vs `100.33`.
   - Measured worst case before: **35.8px** off-centre (176 of 352 game, style and viewport combinations).
2. **All styles:** the cards changed height between turns.
   - **Professional styles (Metallic, Neon, Tournament):** the figures line had no reserved height, and the Tap-to-Set hint ("Tap to set" / "123 if ENTER") only appears on the thrower's card. The thrower's card was up to 15–19px taller, and in 3+ player grids the rows jumped when the turn moved to another row.
   - **Classic, tablets:** the hint pushed the card 3–4px past its minimum height.
3. **2-player header:** the middle column's label changes width from round to round (Hammer "WILD 20" vs "18", Halve-It "CHOICE: BULL"). Both player cards changed width by up to 16px, which moved names and scores sideways.

Active-player highlighting itself (name bar colour, card tint, borders, inset shadow) was verified to change no dimensions.

### Issue 2: active round hidden behind the keypad
1. **Wrong maths in `renderGame()`:**
   - It used `row.offsetTop`, which is measured from the table, not the scrolling board.
   - It then subtracted the sticky target banner's height again, so the row it tried to centre landed one banner-height (100–150px) too low, often under the keypad.
   - For early rounds the result was negative and clamped to 0, so nothing scrolled at all (e.g. Halve-It round 4 on a phone: row 48% visible, scrollTop 0).
2. **Wrong timing:** the scroll ran before `fitGame()` applied the tablet zoom, and was **never re-run** on resize, rotation or font load.
3. **Every render reset the scroll**, which destroyed manual review scrolling (claims updates, online echoes, settings).
4. **Column headers scrolled away** with the rounds.
5. **Landscape grid (phones about 900×400):** the board's grid area ran past the bottom of the clipped game screen, so the last rows could never be scrolled into view.
6. **Not covered at all:** checkout practice (Catch 40, 121 Ladder) and the per-player boards (Around the Clock, Killer) had no auto-scroll.

## 2. Affected game modes
| Area | Modes |
|---|---|
| Name/score alignment (Classic) | Every mode with player cards: X01 (101/301/501/601, Medley), Cricket / Cut-Throat, Shanghai, Halve-It, Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC, Around the Clock (+D/T), Catch 40, 121 Ladder |
| Card height/width stability | Professional styles in X01, Count-Up and Halve-It (Tap-to-Set hint); every style in Hammer, Halve-It, Bob's 27, ATC and JDC (middle label) |
| Round-table scrolling | Shanghai, Halve-It, Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC, Catch 40, 121 Ladder |
| Per-player row scrolling | Around the Clock, Killer |
| Unchanged behaviour (kept) | X01 history keeps the latest round at the bottom; it now also keeps a manual scroll position. The Cricket board fits without scrolling. |

## 3. Implementation (index.html)
**CSS, end of the main style block:**
- **Classic score box** is a symmetric grid `1fr auto 1fr`: score in the middle column, figures in the outer one (left card: left; right card: right). The score is therefore exactly on the card's, and the name's, centreline.
  - Font formula: `min(68px·ts, (100cqw − 132px)/1.75)`. This keeps the same 68px cap on every card at least 260px wide.
  - Cards narrower than 260px (phones) **stack** the figures under the score: same score size as before, figures on one centred line, line always reserved.
  - The ≤380px rule (56px cap) and the 3+ player cap (52px) are kept.
- **Reserved lines:**
  - Professional styles reserve the figures line.
  - In Tap-to-Set games (X01, Count-Up, Halve-It) every card reserves the hint line (`.game.tapset`), so the thrower's card is never taller.
- **Middle column** of the 2-player header stacks every label of the game invisibly (`modeLabels()`, `.mode-stack`), so it has one width for the whole game.
- **Sticky column headers:** first-row `th` of `.ht` and `.hist`, at `top: var(--bt-h)` under the sticky banner, opaque background (Professional styles keep their own header colour).
- **Steady current round:** empty cells in it reserve the `+N` line and the total line, so the row doesn't grow when the first player fills it.
- **`.board.bt-free`:** the banner scrolls with the rounds when banner + headers + current round can't fit.

**JS:**
- **`renderGame()`** no longer scrolls. It stores the previous scroll position. `syncBoard()` runs from `render()` after `fitGame()`:
  1. It restores the previous scroll position.
  2. It keeps the board inside the visible game area (landscape grid).
  3. It sets `--bt-h` and decides `bt-free`.
  4. If the **game state changed** (round, player, darts, log, undo history, leg, set, match end), the board height changed, or it's a fresh entry or resize, it calls `boardReveal()`. Otherwise it leaves the player's own scroll position alone.
- **`boardReveal(row, withNext)`** works out the unobstructed area:
  - board bottom ∩ visual viewport ∩ game screen;
  - minus the sticky banner and headers;
  - minus the keypad if it ever overlaps (safe areas are already body padding).

  It acts only when the current row (or the next one, when both fit) is actually clipped, and then scrolls the **minimum**:
  - Current + next go to the bottom edge, so earlier rounds stay above.
  - The current row never goes under the headers.
  - No smooth scrolling and a 0.5px hysteresis, so there is no oscillation and no sub-pixel drift.
- **Events:** `resize`, `visualViewport` resize, orientation (via resize) and `document.fonts` loading all call `syncBoard(true)`.
- **Killer:** the knocked-out player's row is revealed just before the Reaper death animation plays.
- **Not touched:** scoring, rules, statistics, history, online protocol, authentication, database, security rules, animations' look and timing, colours and fonts.

## 4. Test results (simulation: Playwright + Chrome, real fonts, Firebase blocked)
Devices: phone 412×915, small phone 360×640, Fold cover 344×882 and its landscape 882×344, phone landscape 915×412, Fold inner 884×1104, Tab S4 portrait 712×1138 and landscape 1138×712, small portrait tablet 600×960. Styles: Classic and Metallic.

**Scrolling audit:** 288 combinations, 11,556 scoring states, played turn by turn.
- Games: Shanghai over all 20 rounds (1, 2 and 4 players), Halve-It over all 12 targets (1, 2 and 4 players), and Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC, Catch 40, 121 Ladder, Around the Clock and Killer (6 players).

| | Before | After |
|---|---|---|
| Current round not fully visible although it fits | **4,804 (41.6%)** | **0** |
| Next round not visible although both fit | 987 | **0** |
| Column headers scrolled out of view | 4,910 | **0** |
| Whole page scrolled | 0 | 0 |
| States where the visible board is smaller than one row ("no room") | 2,087 | 1,784 (see limitations) |

**Alignment audit:** 396 combinations, 12,168 card measurements.
- Coverage: 10 games, 1–6 players, every turn plus injected 1-, 2-, 3- and 4-digit scores.

| | Before | After |
|---|---|---|
| Name vs score centre offset > 1px | 176 combinations, max **35.8px** | **0**, max 0.01px |
| Card height changes between turns or players | 129, max 38px | **0** |
| Card width changes between rounds | 11, max 16px | **0** |
| Figures overlapping the Tap-to-Set hint (extreme values such as `100.33 10 S2` at 344–712px) | n/a | **0 of 192** |

**Behaviour tests:** after **96/96 pass**. The same script against the current staging build passes 45 of 240 checks; it reports a failure for each round, so the two totals differ.
- Each run below in Classic and Metallic, on a 412 phone, a 360 phone and the Tab S4.

| Check | Result |
|---|---|
| Shanghai round 1: board not scrolled, headers visible | Pass |
| Rounds 2–20 always visible, headers always visible | Pass |
| Final round 20 visible | Pass |
| Player change inside a round never moves the board | Pass |
| Earlier round stays visible above the current one when room allows | Pass |
| Page never scrolls | Pass |
| 5 repeated re-checks give an identical scroll position (no oscillation) | Pass |
| Manual scroll back to round 1 kept on a non-scoring re-render; the next score brings the current round back | Pass |
| 6 consecutive undos, current round visible after each | Pass |
| Leave to setup and come back (resume) | Pass |
| Page reload + resume | Pass |
| Rotate to landscape and back | Pass |
| Halve-It, 3 players, all 12 targets with the keypad changing (numbers / EVEN-ODD / CHOICE / doubles / triples) | Pass |

**Other checks:**
- No JavaScript errors in any run.
- Inline scripts parse.
- Staging build check passes (staging config, no production project id).
- A 1px drift at the Tab S4's 1.11× zoom and a mid-round row growth were found during testing and fixed (commits `7dc6544`, `290ebb0`, `23da140`).

## 5. Before and after screenshots (attached)
| File | What it shows |
|---|---|
| `compare_halveit_r4_phone.png` | Halve-It, phone, Classic: before, ODD row half under the keypad and both scores off-centre; after, ODD + next row visible, sticky headers, scores centred. |
| `compare_shanghai_r12_phone.png` | Shanghai round 12: headers stay, next round visible, `+11` no longer shifts the score. |
| `compare_shanghai_r12_metallic.png` | The same in Metallic. |
| `compare_x01_names_phone.png` | X01: score under the name, average and legs on their own line. |
| `compare_halveit_4p_tab_portrait.png` | 4 players on the Tab S4 in portrait. |
| `compare_countup_fold_inner.png` | Fold inner: before, round 5 hidden; after, round 5 + 6 visible. |
| `compare_shanghai_landscape_phone.png` | Phone landscape: before, the current row was below the clipped edge. |
| `compare_fold_cover_landscape.png` | Limitation, see below. |

## 6. Remaining limitations
1. **Very short screens:** Fold cover landscape (882×344), 360×640 phones with checkout practice, Around the Clock with 6 players, Halve-It with 4 players.
   - The header, banner and keypad leave less than one row of board. This is the "no room" line above.
   - The current row is top-aligned and partly visible, and the banner gives way, but a full row can't fit without making the header, banner or keypad more compact. That's a layout change I didn't make.
   - On the Fold cover in landscape the keypad itself is also cut off (pre-existing).
2. **Classic Tap-to-Set games on phones** (X01, Count-Up, Halve-It): the cards are about 8px taller than before, because the figures now sit on their own line under the score and every card reserves the hint line. Other games are unchanged in height.
3. **Unfolded Fold and Tab S4:** the large target banner leaves room for the current and next rounds but often not earlier ones. That's the existing banner size, unchanged.
4. **Hammer:** if a round tag wraps onto two lines, the current row grows and the board moves by that amount (rare).
5. **Not yet tested here:** real Fold and Tab S4 touch, live Firebase online play and the camera link (all simulated). Online renders use the same state-change rule.
6. **Production and the security branch:** the patch doesn't apply cleanly to `main` or `security-hardening-v1`, because its context includes the Professional Gameplay V2 code. A port would need a small manual merge and needs separate approval.

## 7. How to try it on staging (owner; not done by me)
From a clone at `staging/scoreboard-alignment`, using a temporary preview channel so permanent staging stays as it is:
```bash
firebase hosting:channel:deploy scoreboard --project darts-scorer-staging --expires 7d
```
`firebase.json` runs `scripts/build-staging.sh` first; Hosting only, no database rules.

**Rollback:** delete the channel, or keep serving `staging/professional-v2` @ `f18edd4`.

## 8. Confirmation
Production (`main` @ `0d1af8f`, GitHub Pages, Android app) is **untouched**. Nothing was deployed anywhere.
- No scoring, rules, statistics, authentication, security-rule or database changes.
- The Security Hardening V1 branches and the issue #10 preview are unaffected.
- The two new branches were pushed to GitHub, but no PR was opened and nothing was merged.
