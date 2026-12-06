# Darts Scorer: Scoreboard Alignment & Auto-Scroll, handoff report (Claude → ChatGPT)

**Date:** 2026-12-05 (Sat), about 23:15 ET.
**Status:** implemented and **live on permanent staging (Darts STG)**. Production untouched. Ryan has not yet confirmed it on a real device; awaiting his review.

## 1. Where things stand
| Item | Value |
|---|---|
| Feature branch (app code, production config) | `scoreboard-alignment` @ `1309899` (6 commits on `professional-gameplay-ui` @ `16e8f75`) |
| Staging branch (staging config) | `staging/scoreboard-alignment` @ `bc8be69` (= `staging/professional-v2` @ `f18edd4` + merges of the feature branch) |
| Live on permanent staging | **Yes.** Ryan deployed from Cloud Shell (`firebase deploy --only hosting --project darts-scorer-staging`), last at 23:13 ET. I checked that the served `index.html` is byte-identical to the `bc8be69` build. |
| Production | `main` @ `0d1af8f`, unchanged; nothing merged, no PR opened |
| Security Hardening V1 (issue #10) | Unaffected; separate branches. This change does not apply cleanly onto `main` or `security-hardening-v1` (it sits on the Professional Gameplay V2 code) and would need a small manual port later, with approval. |
| Files changed | `index.html` only. No scoring, rules, stats, online, auth, database or security-rule changes. |

**Process note:** Claude cannot deploy (this session has no Firebase credentials). Ryan runs the deploy commands in Cloud Shell. After a deploy, the installed Darts STG app must be **fully closed (swiped away) and reopened**; otherwise Android keeps showing the old page. That is what happened at Ryan's first check.

## 2. What Ryan asked for (summary)
1. **Player name and primary score on the same centreline.** The previous-turn figure must not move the score, active highlighting must not change sizes, and headers/values must be centred. Audit every mode, player count, screen and orientation.
2. **Shanghai, Halve-It and other scrolling scoreboards:** the current round must always be fully visible above the keypad, plus the next round when it fits.
   - Scroll minimally, keep earlier rounds above, keep headers stationary.
   - Keep manual scrolling.
   - Restore visibility on round advance, undo, resume, keypad change and rotation.
   - No page scroll, no oscillation, no movement between players in the same round.
3. **Follow-up after review:** Ryan preferred the Metallic look, and asked for the last-turn figure ("+11") to stay at the edge but sit **on the score's baseline** instead of a line below. He then asked for the same in X01 (AVG / LEGS).

## 3. Root causes found
- **Alignment (Classic):** the score box was a flex row [figures | score], so the score was centred in the space *after* the figures column. It was off the name's centre by up to 36px, and the offset changed with the figure's width.
- **Card sizes:**
  - The Tap-to-Set hint ("Tap to set") appears only on the thrower's card, so in the Professional styles that card was up to 19px taller. This is the misalignment visible in Ryan's X01 screenshot.
  - In the 2-player header, the middle label (Hammer "WILD 20", Halve-It "CHOICE: BULL") changed width each round, which resized both player cards.
- **Scrolling:**
  - The old code used `row.offsetTop` relative to the table rather than the scrolling board, and subtracted the sticky banner height a second time. Rows landed one banner-height too low, behind the keypad, or `scrollTop` clamped to 0.
  - It ran before `fitGame()` applied the tablet zoom and never re-ran on resize.
  - It reset any manual scrolling on every render.
  - Column headers scrolled away.
  - In landscape on phones the board was clipped below the visible game area.
  - Checkout practice, Around the Clock and Killer had no auto-scroll at all.

## 4. What was implemented
**Scrolling** (`syncBoard()` / `boardReveal()`, run after `fitGame()`):
- Keeps the current round, plus the next one when it fits, inside the real unobstructed board area: below the sticky target banner and column headers, above the keypad, within the visual viewport and the clipped game edge.
- **Minimal movement:** it acts only when a row is actually clipped, then scrolls the least amount. Current + next go to the bottom edge, so earlier rounds stay above.
- **Manual scrolling** is kept on renders that don't change the game state. The next score brings the current round back.
- **Re-runs** on resize, rotation, visual-viewport changes, font load and entering the game screen.
- **Stable layout:**
  - Column headers are sticky under the banner.
  - The current round keeps one height while players fill it in, so nothing moves between players.
  - The banner scrolls away only when banner + headers + one round can't fit.
- **Coverage:** Shanghai, Halve-It, Baseball, Golf, Bob's 27, Count-Up, Hammer, JDC, Catch 40, 121 Ladder, Around the Clock and Killer (thrower's row, and the eliminated player's row before the death animation). X01 history still keeps the latest round at the bottom.

**Alignment:**
- **Classic:** the score box is a symmetric grid (`1fr auto 1fr`), so the score sits exactly under the name.
- **Narrow Classic cards (<260px)** keep the old score size and put X01 figures on their own centred line.
- **Every card of Tap-to-Set games** reserves the hint line, so the thrower's card is never taller. The 2-player middle column is sized for every label of the game.

**Baseline layout (Ryan's follow-up):**
- **Round games and Halve-It** (all styles): the "+N" figure is at the card edge on the score's baseline, with the score still centred. In the Professional styles the cards are about 18px shorter.
- **X01 / Cricket** (Professional styles): AVG (or MPR) at the left edge and LEGS at the right edge, on the score's baseline. Sets go under LEGS.
- **Space safeguard:** if a figure would come within 6px of the score, all scores scale down together by up to 22%, towards their baseline, so card height is unchanged. If that is still not enough, the figures go back to their own line and stay there for that game, so they don't flip back and forth.
  - This happens on 2-player X01 on phones (about 170px cards: average + 3-digit score + legs don't fit), and in Classic round games on 344–360px phones.
  - It does not happen on the Fold inner screen or the Tab S4.

## 5. Testing (simulation: Playwright + Chrome, real fonts, Firebase blocked)
Screens: phones 412×915, 360×640 and 344×882 (Fold cover) and their landscapes; Fold inner 884×1104; Tab S4 712×1138 / 1138×712; 600×960. Styles: Classic, Metallic, Neon Arcade, Tournament. Player counts 1–6; turn-by-turn play plus injected 1- to 4-digit scores.

| Check | Before | After |
|---|---|---|
| Current round hidden although it fit (11,556 scoring states) | 4,804 (41.6%) | **0** |
| Next round hidden although room | 987 | **0** |
| Headers scrolled out of view | 4,910 | **0** |
| Name vs score centre offset > 1px | up to 35.8px | **0** (max 0.02px) |
| Card height or width changing between turns or rounds in real play | 129 / 11 combos | **0** |
| Figure vs score baseline difference | n/a | **0px**; no figure closer than 3px to the score |
| Behaviour suite: 20 Shanghai rounds, 12 Halve-It targets with keypad changes, undo ×6, resume, reload, rotation, manual scroll, no oscillation, no page scroll, no mid-round movement | 45/240 checks pass | **96/96** |

- No JavaScript errors.
- Staging build check (`scripts/build-staging.sh`) passes: staging config, no production project id.

## 6. Known limitations / open items
1. **Very short screens** (Fold cover in landscape 882×344; 360×640 with checkout practice; 4–6 players in Halve-It / ATC on small phones): less than one row of board is left after the header, banner and keypad. The row is top-aligned but can be partly cut. Fixing this would need a compact header or banner (a layout change; not done).
2. **2-player X01 on phones:** AVG/LEGS stay on their own line under the score, because there isn't room beside it.
3. **Classic Tap-to-Set games on phones** are a few px taller (hint line reserved on every card).
4. **Not yet verified on real devices:** Fold, Tab S4 and live online play.
5. **Porting to production / the security branch:** needs a manual merge and Ryan's explicit approval.

## 7. Next steps (need Ryan's go-ahead)
- Ryan checks Darts STG on the Fold and Tab S4 (close and reopen the app first) and reports any issues.
- If approved, plan the port to production (via a PR from a branch off `main`, re-tested), separately from Security Hardening V1.
