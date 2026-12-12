# Darts Scorer: notes for Claude

Ryan's darts scoring app. Live at https://drknss89.github.io/darts-scorer/ (GitHub Pages, `main` branch, root).
Also installed as an Android app (PWABuilder / Trusted Web Activity, package `io.github.drknss89.darts`),
which simply loads this site, so pushing to `main` updates the Android app too.

## Files
- `index.html`: the whole app (HTML, CSS and JS in one file). Edit this directly.
- `sw.js`: service worker. Bump `CACHE` (e.g. `darts-v2` → `darts-v3`) when icons or the manifest change.
- `manifest.webmanifest`, `icon-*.png`, `apple-touch-icon.png`: install/app icons (Ryan's dartboard picture).
- The sibling repo `drknss89.github.io` only holds `.nojekyll` and `.well-known/assetlinks.json` for the Android app. Don't touch it unless the app's signing key changes.

## Services wired into index.html (public client config, safe to keep in the file)
- **Firebase** project `darts-scorer-c9db4`: Realtime Database (online games, accounts) and Auth (email/password + Google).
  - `games/{CODE}`: online game state (`state.match` and `state.hist` as JSON strings), `claims`, `session` (games, ended, host, sent).
  - `users/{uid}`: `name`, `guests/{gid}`, `history/{sessionId}` (per-player stats; careers are computed from history).
  - Rules: games readable/writable by any signed-in user; users/{uid} only by that user.
- **Email**: a Google Apps Script web app (`MAILER` constant: url + shared key) sends the recap emails from Ryan's Gmail (~100/day).
  EmailJS is a fallback only (`EMAILJS` constant).

## How the app is organised (search these names in index.html)
- Settings/setup: `settings`, `renderSetup`, `CATS` (game categories), `NAMES`, `gameName`, `rulesFor`.
- Setup is three pages (`setupStep` 1 Game, 2 Options, 3 Players; `stepsBar`). Page 1: resume/join cards, `quickPicks()` (My default, Quick 501, Quick Cricket, Medley, Same as last time; `data-quick`) and the game list (tapping a game goes to page 2, or straight to 3 when `hasOptionsStep` is false). Page 2: `gameOptionsHtml` + format. Page 3: players, teams, throws first, Start/Host (and the online host's next-game card). Entering setup from another screen resets to page 1 (in `render()`).
- Screens: `render()` switches `screen` between `loading`, `auth`, `home`, `players`, `setup`, `game`.
- Match state: `match` (snapshotted into `hist` for undo via `snapshot()`), `startMatch`, `newLeg`, `endLeg`, `nextLeg`.
- Games:
  - X01: turn-total entry, `submitScore`, `finish`, darts-at-double prompt `ddAsk`. Typed-total keypads (X01/Medley, Count-Up, Halve-It Even/Odd, checkout practice) are DartConnect-style 4 rows: `calcRows` shows 100/180/140 when empty and × 0 + while typing; the top-right MISS becomes ENTER while typing; BACK deletes one character (no C key, no 5th row).
  - Cricket / Cut-Throat: `throwDart`.
  - Killer: `killerDart`, `pickNumber`.
  - Halve-It: `halveDart`, `halveTotal`.
  - Round games (Shanghai, Baseball, Golf, Around the Clock, Bob's 27, Count-Up, Hammer Cricket): `RG`, `rgDart`, `rgEndTurn`, `finishRG`.
  - Checkout practice (Practice tab), from Ryan's videos: `CO`/`isCO`, typed visits via `coVisit`, darts-used prompt `coAsk` → `coFinish`, `coAttemptEnd`, `coNext`; board `renderCOBoard`, keypad `renderCODock`; turn log `k:"co"`.
    - 121 Ladder (`c121`): start 121, 9 darts per attempt, double out. Finish = up one, miss = down one (skipping the bogey numbers 159/162/163/165/166/168/169), never below the banker (a number finished in ≤3 darts) or 121. No attempt limit: a player is done after checking out 170; the game ends when everyone is done or someone taps End game (`coEnd`, counts as finished). Score = highest number checked out. Not head-to-head: solo, or with 2+ players everyone forms one team (`members`, `match.teams`) sharing one ladder, one visit each in turn, starting with the chosen first thrower (no bull-off); partners get their own checkout stats via `memberStats`.
    - Catch 40 (`catch40`): 61→100, 6 darts each; finish in 2 darts = 3 pts, 3 = 2, 4–6 = 1. Max 120.
  - Medley (501/Cricket legs, bull-off decider): `match.base==="medley"` and `match.game` = the current leg's game, `medleyKind`, `corkWinner`, `corkGame`. On-screen averages use per-game running totals `players[i].cg[game]` (set in `endLeg`), so 501 legs show the 501 avg and Cricket legs the MPR.
- Turn log for stats and recaps: `tl({...})` → `match.tlog`. Stats: `playerStats`, `buildRecord`. Recap email/HTML: `reportHtml`.
- Online play: `hostOnline`, `lookupGame`, `confirmJoin`, `pushState`, `listen`, `isMyTurn`, `claims`.
- Accounts and sessions: `startAuth`, `people()`, `deliver()` (saves history + sends emails), `endSession`.

## Ryan's preferences (already implemented)
- Turns never end on their own after the 3rd dart. The player taps END TURN. A 4th dart is blocked. Exceptions: a winning dart, or a player knocked out mid-turn in Killer.
- Who throws first is chosen at setup and on Rematch (a player, a bull-off, or random).
- Who starts each leg after the first: `settings.legStart` / `match.opts.legStart` on setup page 2 (`LEG_START`): alt (take turns, default), loser (2 sides only, else alt), winner, bull (bull-off before every leg via `match.cork={stage:"who",start:true}`), same. Applied in `nextLeg()`; Medley's deciding-leg bull-off still wins.
- The app is used on a wall-mounted tablet next to the board, so key info must be readable from the oche: big target banner in round games, big cream cricket marks.
- Settings screen (`renderSettings`, gear button on the main screen) holds the colour scheme: `THEMES` presets or custom colours, saved per device in localStorage (`dartsScorer.theme`), applied by `applyTheme()` which derives every CSS variable from main/highlight/background. Device preferences live in `prefs` (`dartsScorer.prefs`, defaults in `PREF_DEF`): `wake` (Wake Lock), `caller` off/big/all plus `voice` (voiceURI), `rate`, `pitch` (speechSynthesis via `callerCheck()` diffing `match.tlog` on render, so online opponents hear calls too), `textSize` (`--ts` CSS multiplier), `hints`, `finAsk` (ask darts used on an X01 game shot; off = 3 darts), `ddAsk`, `sound`/`vibrate` (`tapFeedback`), `quick` (quick-score buttons `qs(i)`: left qs(0..3), right qs(5..8); qs(4)/qs(9) unused since the 4-row keypad), `startWith` + `defaults` (setup applied on launch). Add future settings there.
- Default colour scheme matches the app icon (CSS variables in `:root`): purple `--accent` (neon ring/darts) for UI, cream `--gold` (sisal) for highlights, board red/green for triples, doubles, MISS and busts.

## More practice games (2026-11-29)
- Doubles / Trebles Around the Clock: game ids `atcd`, `atct` share the ATC code (`isATC(g)`, `atcOk`, `atcLbl`). Only the double (D-Bull at the end) / treble (any bull) counts.
- JDC Challenge (`jdc`, a round game): `JDC_R` = Shanghai 10–15, then 7 doubles visits as arrays ([1,2,3] … [19,20,25], one dart each, 50 a hit, bull 100, `jdcWant`), then Shanghai 15–20. S+D+T in a Shanghai round = +100 (no instant win). Max 3,380.

## Records & leaderboards (2026-11-29)
- Players & stats → Records (`screen="records"`, `openRecords`, `recData`, `renderRecords`, `recView`). Loads `historyFor` for everyone in `people()` (you + guests only: other accounts' history is private).
- Period filter (all / this year / 30 days), house records (best match checkout/avg/leg/180s/MPR, career 180s and wins), leaderboard tabs `REC_TABS`, and top 3 per party/practice game (`lowerBetter` for Golf and ATC).

## Bot opponent (2026-11-29)
- Local X01 (301/501/601/101) and Cricket only (`botable`; not Medley, Cut-Throat, online or teams: `teamsOn()` is off while `botOn()`). Setup page 3: "Play vs a bot" + slider 20–110 (`settings.bot`, `settings.botLast`), ticks `BOT_LEVELS` Pub 40 / League 60 / County 75 / Pro 95. The bot is an extra side `{ name:"Bot (N)", bot:N }` (kept through Rematch via `keepOf`).
- Throw model: aim at a real spot and land with a Gaussian spread on true board geometry (`botLand`, `BOARD_ORD`); spread from `botSigma(avg)` using `BOT_CAL`, measured by simulating whole 501 legs (Cricket uses ×1.15). Aims: `botX01Aim` (uses `checkout()` routes, sets up doubles, double-in on D20), `botCrAim` (close highest open number; score on closed numbers when behind).
- Engine: `botCheck()` runs on every game render (key = match id + tlog length + cur + leg); `botStep` throws one dart every ~0.8 s. X01 simulates the visit then commits with `finish`/`submitScore`/its own bust path (darts at double filled in, no prompts); Cricket uses `throwDart` + `endCricketTurn`. `botLock()` dims the dock and blocks the board and shows the bot's darts. `undo()` skips back past bot turns to the last human turn.
- Stats: raws of a bot game carry `raw.bot`; `mergeCareer` puts them in `c.vsBot` (+ `botBeat` = toughest bot beaten), shown as 🤖 rows in `careerRows`; Records ignore bot games.

## Unfinished matches
- "End match" (resume card on home/setup, and the in-game menu) opens `dialog="abandon"`: save stats so far or discard. `abandonMatch(keep)` adds a partial `buildRecord` to the local session (title "(not finished)", `rec.unfinished`, raws `unfinished`, nobody wins) and clears the match. Ending a session with a match in progress offers include/discard (`endKeep`). Careers count unfinished darts/averages but not matches played/won or per-game played.

## Teams (local games only for now)
- Setup: `settings.teams` ("0", "2"-"4") and `settings.teamOf` (team per player); `teamsOn()`, `teamGroups()`. Not for Killer or Bob's 27 (`teamable`). Hosting online is disabled while teams are on.
- Engine: each side is one entry in `match.players` with `members` [{name,pid}]; `match.teams` true. Partners alternate A1, B1, A2, B2: `upIdx(side)` = (side's turns this leg `match.leg.tc` + legs played) % members; `nextPlayer()` bumps `tc`. `whoName()` = who is throwing. `tl()` tags turn entries with `w` (partner index).
- Stats: `buildRecord` keeps `players` = teams (team stats) and adds `members` = each partner's own stats (`memberStats`, from their own turns; team legs count for both). `deliver()` saves history/emails per member; careers count `teamGames`/`teamWins`. Recap shows teams, then each partner, and the thrower's first name on each turn (`turnName`).

## Ryan's house rules (already implemented)
- Killer:
  - Throw for numbers (1–20 or Bull). Hits build lives; going over the max = out.
  - Exactly max = killer. A killer hitting their own number = out. Below 0 = out.
  - No attacking players who haven't had their first turn.
  - Killer is a single game with no sets or legs.
- Halve-It: 20, Even, 19, Odd, 18, Triple, 17, Double, 16, Choice, 15, Bull. Halving rounds **up**. Even/Odd use total entry.
- Hammer Cricket: 20, 19, 18, Wild, 17, 16, 15, Wild. Darts score ×1/×2/×3 by throw order (final round ×1/×3/×5); a full miss costs 3× the number. Open or Masters.
- Medley: legs alternate 501 then Cricket; on the final leg the bull-off winner picks the game and throws first.

## Camera scoring (beta, built 2026-11-12)
- `camera.html`: standalone page for a phone on a stand pointed at the board. 4-tap calibration (middle of D20, D6, D3, D11) → homography;
  frame differencing finds each new dart, `findTip` picks the tip end (camera-side setting, or flight width), `scoreAt` scores it.
  Darts pulled out (pixels return to the empty-board frame) = turn over. Tap the picture to add/move a dart; tap a slot to fix it.
  Settings saved in localStorage `dartsScorer.camera`. Pure maths sits between `// CORE START` and `// CORE END`.
- Link: Settings → Camera scoring → Link a camera (`camLink`) makes `games/{CODE}/cam` (host). Phone writes live darts to `cam/visit`
  and each finished visit to `cam/turns` (push); tablet applies with `camApply(darts)` (handles every game type) and deletes it.
  Tablet writes who's up to `cam/info` (`camInfo`). Chip in the game bar: `camChip`. Saved link: localStorage `dartsScorer.cam`.
- Both devices must be logged in to the same Firebase project (same origin shares the login).
- Test log for debugging (Ryan sends it to Claude): every dart gets an ID `turn.dart` (e.g. `#14.2`, shown on the phone slots,
  overlay and the tablet chip as `#14`). With "Save pictures of every dart" on, each dart's before/after frames (JPEG, processing
  size W×H) + tip/flight-end/fix points are stored in IndexedDB `dartsCamera`/`log`. Fixing, moving, tapping in or removing a dart
  flags it automatically; "⚑ Report a problem with turn N" saves a turn report. Export = one self-contained HTML viewer; the raw data
  is the JSON in `<script id="data">` ({meta:{W,H,pts,thr,camPos}, entries:[{id,said,fixed,reason,note,tip,end,fix,before,after,...}]}),
  so detection can be re-run offline on the exact frames with the CORE functions.
- `sw.js` caches camera.html under its own key (navigations used to overwrite the cached index.html).

## Halve-It halving animation (live 2026-11-29)
- Ryan's design ("HalveIt V3", made in ChatGPT) lives in its own file `halveit-anim.js` (ES module, `animateHalveIt(scoreEl, originalScore, {stage, onCommit})`). Keep its look/timing as is; the only change from his source is scaling the start size by the tablet CSS zoom.
- Trigger: `halveCheck()` (beside `deathCheck`) watches `match.tlog` for new `k:"hv", halved` entries (they carry `before`) and plays it from `.side[data-si=i] .big`. Visual only: `endHalveTurn` already halved with `Math.ceil`. `queueHalve` runs animations one at a time and `halveBlock` puts a transparent tap blocker up (keyboard too via `halveBusy`). Skipped when the score was 0, on undo, or when Settings → Halve-It halving animation (`prefs.halveFx`) is off.
- `index.html` loads it with `import("./halveit-anim.js")`; `sw.js` (CACHE darts-v4) fetches same-origin `.js` fresh when online, so the file can be updated on its own.

## Achievement animations: Darts Animation Engine V1 (live 2026-11-30)
- Ryan's engine (made in ChatGPT) is its own module `animation-engine.js`, kept verbatim (`DartsAnimationEngine`, `effects` with priorities, `checkoutEffect`). To update it, replace the file. It imports `./halveit-anim.js` (our zoom-adjusted V3), so Halve-It now plays through the engine (`queueHalve` → `E.play("halve", {scoreElement, originalScore})`); never call V3 directly as well.
- `fxEngine()` lazy-loads one engine (stage = body) and syncs settings from prefs each time (`fxConf`). `fxCheck()` (beside `halveCheck`) diffs `match.tlog` like `callerCheck` (so online players see them; undo/resume/big jumps play nothing) and calls `E.playBest(candidates)` once per new visit: X01 180 → maximum, bust, checkout → `fxCheckout` (named/high/game) + `nine` (501 leg in 9 darts); with known darts (`e.ds`) also triple19 (T19×3), horse (3 different triples), hat (3 bulls); Cricket 9 marks → round9, horse, hat; Cricket/X01 leg end without a checkout entry → game; match end with 2+ sides (not Killer, not a tie) → winner.
- Named checkouts use the real darts: `tl()` attaches `ds` tokens (`fxTok`: T20/D20/S20/B/25/0) when known (bot `st.ds`, camera via `fxDarts`). Typed totals only get a named effect when every possible route for that score and darts used is the same combination (`fxWays`, order-insensitive `fxNamed`), e.g. 170 in 3, 167 in 3, 2 in 1; otherwise high (100+) or game. With `finAsk` off, 3-dart finishes only count when they can't be done in fewer darts.
- Settings → Animations: `anim` (master, also gates Killer deaths and Halve-It), `animSpeed` (0.75–2), `animSound`, `animReduced` (+ OS reduced motion; skips Halve-It and Killer deaths), `deaths`, per-effect toggles `animOff` (Halve-It keeps `halveFx`), and a ▶ preview for every effect (`fxPreview` ignores the on/off toggles; `FX_LIST` = names shown).
- `sw.js` CACHE darts-v6 pre-caches `animation-engine.js`.

## Killer death animations (live 2026-11-14)
- Killer status icon: `SKULL` is `<img class="skull" src="killer-skull.webp">`, Ryan's animated purple flaming skull (12-frame looping WebP, transparent). Cached by `sw.js` (darts-v5).
- `Reaper` module (its own `<script>` before the main one): 21 deaths, `Reaper.play(num, deathIndex, getRect)`. Since 2026-11-29 it is Ryan's **killer-deaths-v2** verbatim (metal-shaded numbers, per-death colour tint + rings/particles `atmosphere()`, "ELIMINATED" + death name title `finish()`, dimmed backdrop on `.rpov`, flash capped at .38). To update it again, replace that whole `<script>` block with his new file's module.
- Killer `tl({k:"out"})` entries carry `dth` (random death, picked by the scoring device, so online players see the same one). `deathCheck()` (beside `callerCheck`) plays it over `.kr[data-ki=i]`. Transparent overlay blocks taps until it ends or SKIP. Flashes only cover the player's row (`.rpflash`). The animation shrinks when there's little room above the row so the number stands on its own row. Pref `deaths` (Settings → Display) + "Preview a death".

## Planned next: Autodarts auto-scoring (steel-tip)
Build it as a separate "bridge" page that joins an online game by code and only sends darts (segment + multiplier)
into the existing engine, so every game and rule automatically works with auto-scoring.
The connection to Autodarts is unofficial (community tools read its throw data), so check how before building.

## Parked: live video in online matches (Ryan wants this later)
Plan agreed on 2026-11-10, not started:
1. WebRTC video between players in online games, signalling through the existing Firebase game node. Small video window above the scoreboard, plus a front/rear camera flip button. Also *try* opening both cameras at once, falling back to one if the phone refuses (most Android Chrome builds won't allow two cameras at the same time).
2. A "camera only" join mode so a second phone or tablet can stream the board.
3. If peers can't connect on mobile data, add a free TURN relay (for example Cloudflare). Start with STUN only.
Needs real two-phone testing, so wait until Ryan has time.

## Working with Ryan
He's on an Android phone (Samsung Fold). Keep steps phone-friendly and test changes before pushing.

## Interface redesign release (2026-11-30)
Merged ui-redesign into main at a7adb2e. Tested index.html matches bb0b60a exactly. Rollback branch: backup/pre-ui-redesign (0bcfa8c).
- Signed-in home dashboard: local play, online lobby, conditional resume/reconnect/session, clubhouse links.
- Settings: six categories, category history navigation, existing preferences retained.
- Setup: quick start and game cards, adaptive rules/format and player panels; stepper guard excludes data-d.
- Players & Stats: directory, career overview/X01/Cricket/Other/Sessions, date filters, weighted averages and chart, records podium and rankings. Filters do not reread history.
- Online multiplayer: dedicated signed-in lobby, host setup, join code, saved reconnect; existing online protocol and claims unchanged.
- Adaptive layouts use 850px breakpoint; selected segmented buttons and career tabs choose contrasting black/white text.
- Round 10 passed simulated multiplayer and UI regression. Real two-device Firebase, email, camera and Android back tests remain outstanding; owner approved merging before home testing. Security rules unchanged and not independently verified. Known minor issues: pasted room code with surrounding spaces, some light custom accent buttons, extra back press after settings reload.
- Preserve current scoring and Halve-It V3. Animation V2 branch remains separate; future professional animation work should branch from released main after smoke tests.

## Killer Danger Heart V2 release (2026-11-30)
Merged animation-danger-heart into main at 87afa92 (PR #2), owner approved. Production index.html verified identical to tested bd782d0. Rollback branch backup/pre-danger-heart at bf13200 preserves the interface redesign.
- dangerHeart(i) renders inline SVG metallic red heart with white ECG and 1.25s CSS double pulse; no external asset, sound, or scoring changes.
- renderKillerBoard shows heart only during play, before match end, for non-out player with internal lives===0, turns>0, and another non-out player at max lives (active Killer). Zero is final life; elimination below zero. Do not change scoring or trigger to lives===1.
- Static heart with master animations off or reduced motion (including OS preference). Existing flaming skull and Reaper artwork unchanged.
- Name span .knm truncates independently; icons remain visible, stable row height, 34px below 400px and 44px otherwise. Both skull and heart use the layout fix.
- Claude V2 report passed all trigger, undo, layout (7 sizes), 8 themes, scoring parity and simulated online checks; 25 DB operations on both versions. Real devices/Firebase still pending. Minor notes: medium names may truncate at 360px; accessible label says one life remaining while pips announce internal zero. No further production changes without approval.


## Keypad customization V4 — merged 2026-11-30
- User approved production merge PR #3, merge commit 1503d49; tested head 416672c. Rollback branch backup/pre-keypad-redesign at c2800bd. Merged index.html blob verified identical to tested V4.
- Settings > Appearance & display: Classic, Premium Metallic, Neon Arcade, Professional Tournament; inert live preview. Local prefs.keypadStyle, root data-keypad. Existing installs retain Classic; fresh installs default Metallic. Capture existing storage before device ID creation; persist initial choice and normalize invalid values to Classic. No shared-game writes.
- New finishes follow theme, with contrast-safe edges and target ink; preserve green/red actions. Cricket/Killer targets retain theme faces. Explicit disabled/pressed styles; Metallic dark labels only on enabled controls. Narrow quick-score min-width and <=380px padding fix also applies to Classic. Classic otherwise unchanged; existing light custom theme target contrast issue deferred.
- Claude V4 PASS 10/10 acceptance checks; 4164 button comparisons V3/V4, only disabled Metallic label changes; 21 games, 25/25 preferences, 38/38 simulated multiplayer, DB ops 16=16, existing animations pass. Real Fold/Tab S4 touch and live Firebase still pending. GitHub Pages deployment not independently verified. No further production changes without user approval.


## Beta Labels & Settings Polish V3 — merged 2026-11-30
- User-approved PR #4, merge cd2baab, tested head 82bde9d; rollback backup/pre-beta-labels-polish at 7cbda59. Merged index.html blob verified identical to tested V3.
- Play Online (Beta), Online Multiplayer (Beta), Camera Scoring (Beta), matching share hint; title case Settings categories, controls, custom colours and all 25 FX_LIST labels. Descriptions remain sentence case. Caller Voice Everything renamed All; internal caller value remains all.
- Settings-only .kp-preview responsive entry columns 1.3fr/1.6fr/1.3fr, button font clamp(15px,5vw,22px), narrow padding and responsive display. Gameplay keypad unchanged.
- Claude V3 PASS 7/7, 60/60 preview configurations, 5080 gameplay buttons identical to production; V2 135-screen layout checks, Settings 47/47 and Home 30/31 (known expected miss). No functional regressions reported. Real devices and live Firebase remain pending; GitHub Pages deployment not independently verified. Next planned phase professional scoring animations. No further production changes without user approval.

## Tap-to-Set Score V4 (2026-12-02)
- User explicitly approved production merge PR #5, merge 6201a56265eee6e219dd9db7c3ce52dd3ceb42d1; tested head d3ed7f156f9cd91651f39f27ff2f3e2356b97d04. Rollback branch backup/pre-tap-to-set at 7cc4a4c297c99ce7158366e22705d92443feb128.
- Enter remaining score and tap active score for X01; enter new total for Count-Up and Halve-It EVEN/ODD; tap bordered N left for Catch 40 / 121 Ladder. ENTER remains points hit. Valid checkout exposes 0 LEFT in place of 180; unchanged remaining is a miss, not a bust. Existing validation and scoring pipeline retained.
- V2–V4 preserve preview, fixed instruction space, scalable labels, and disabled checkout-practice button dimensions. Claude simulation PASS: 120/120 checkout stability, zero keypad movement, 260/260 text scaling, 10/10 scoring equivalence, 49/49 validation/permissions, 20/20 tap-driven scoring, DB operations 4=4 and 16=16. Main index blob verified identical to tested branch; three inline scripts syntax checked.
- Real-device/live Firebase testing of this feature still pending. Earlier real two-device Medley test passed on pre-feature production. GitHub Pages deployment not independently verified. Professional Gameplay Redesign remains separate; do not integrate or merge without user approval.

## Security Hardening V1 (branch security-hardening-v1, NOT merged; issue #10)
- Not live. Plan, device checklist, backup, rollback, 48-hour transition: `SECURITY-V1-RELEASE.md`. Rules: `rules/` (generated by `build_rules.py`; transitional first, final later; never published without approval). Staging overlay: `tools/make_staging.py` on a `staging/` branch only.
- Online v2: `games/$code` = `meta` (owner, create-once), members/claims/secret keys, `state{match,arc,rev,by,cur,phase}`, `arc/$mid/$i` turn-log blocks (40 entries, hash chain), `undo/1..20` diffs, `prompts`, `intents`/`results`. Only the host writes state (`runIntent` replays guest `gameEvent`s; guest prefs `fa`/`da` travel with each intent).
- Local save: game in `dartsScorer.v3` (+ IndexedDB blocks `saveLocal`/`localArc`), settings also in `dartsScorer.v2` with `match:null` so older versions never misread it; a v2 game (rollback) is taken over.
- Connection bar `netBar`: counts moves NOT saved online yet (`commitsOut` host / `gOut` guest). Timings in memory only: `window.dartsNetStats` {save, move} (shown by the staging banner). Room codes: `joinCodeClean`; a pasted invitation link in the code box joins via `acceptInvite`. `storageFull` / `storageLow`. Takeover rebuilds undo (`restoreScoreboard`).
- Player presence + forfeits (issue #33 B, PR #34): every seated player (owner too) writes `presence/p/{uid}/{dev}` `{st:"on"|"away"|"lost",t}` per device (`startMyPresence`/`stopMyPresence`; "on" is refreshed every `PRES_BEAT` 20 s and carries `hb:true` (rules: optional, only true; under older rules the write falls back to plain `{st,t}`; the fallback belongs to one attachment `myPresHb` and `presSet(ref,h)` writes nothing once that attachment ended); an "on" WITH hb older than `PRES_STALE` 80 s counts as lost (airplane mode keeps the socket open for minutes; 80 s allows hidden-tab timer throttling; coming back to the tab refreshes at once); an "on" without hb (older app, writes once) is never stale, and the ffclaim `disconnect` rule needs `lost`, or `on` with `hb` true, 2+ min old; onDisconnect `update({st:"lost"})` keeps t = last seen; `presWatch` re-checks every 4 s; "Leave match (resume later)" = away; a guest leaving the game removes it; the owner leaving keeps its seat and shows away). A seat's status is the presence of the device holding it (claims dev). `updateSeatWatch` tracks the other seats (away / lost / left; "left" only once seen online), `presBar`/`presInfo` show the notice. 2-side games: stepped away/left = countdown with "Take the win now"/"Keep waiting", automatic win at 0 (`PRES_WAIT` 2 min); lost connection = buttons only after the wait, never automatic. `takeWin` re-checks absence (`stillAbsent`) after the confirmation; the scoreboard calls `forfeitSide(i, why)`; a guest against the absent owner writes `ffclaim` {uid,side,mid,why,t} (rules: current match `state/arc/m`, phase play, 2 sides, owner holds the other seat, why matches the owner seat device's presence: away, or lost / silent "on" with t 2+ min old by server time; create-once), shows the result and saves its own stats (`saveClaimedWin`: account captured, retried, pending kept per account in `dartsScorer.ffPending`, never evicted (an item leaves only once saved; a storage failure is reported); `retryClaimedWins` once per sign-in). `deliver` is queued (`deliverQ`: a second save waits, never an empty success) and bound to the account signed in when it was called (`deliverNow` re-checks after every await, before history, sent flags, emails and success, and throws "account changed"; `onlineSessionEnded` checks the account before tearing down and before saving, replaces the screen only for its own room (another room in play is left alone), and removes the way-back marker `dartsScorer.online` {code, v, uid} only for its own room and account). State writes carry a commit epoch (`commitStart` returns it, `commitEnd(e, quiet, ep)` ignores another attachment's late completion, and its recovery re-checks the epoch after the 1.5 s wait; bumped when the counters reset). Every forfeited online match is stored in history under the canonical key `<code>-ff-<match id>` by `deliver(..., {code})` (claimed save and session save write the same place: idempotent, no read). The scoreboard applies the claim (`applyFfClaim`, also re-run from `render` while no write is in flight) and removes it in the same update as the state (`ffClearPending` = {code, mid, uid, gen}, only for that room/match/claim/attachment; restored after a failed write; failed clears back off 2 s → 60 s per attachment (`ffBack` {code, gen}); a late failure of an earlier attachment changes nothing; `applyFfClaim` never runs while a write is out or during the wait). Menu "Forfeit this match" = `forfeit` event (own side only). `match.over.forfeit` {p, why: forfeit/left/away/disconnect}; records carry `rec.forfeit`/`raw.forfeit`; `mergeCareer` keeps forfeits apart (`ffWins`/`ffLosses`, "Forfeits" row); Records ignore them. New listeners record errors (`noteListenErr`) without leaving the game (older rules). Tests: `npm run forfeit` (incl. old rules and the previous app). After an online match ends, a guest sees Play again + Leave game (no Rematch); Undo only shows when `canUndo()`. **Play again** (mutual rematch): `match.over.again` {side:1} per side that said yes (guest sends event `again`, validated: match over, once), `match.over.againFt` (host's who-throws-first) and `againNeed` (sides whose devices must answer, set when the host asks). A yes is `{u,d}` (account, device) and only counts while that account+device still hold the side (`againOf`; unclaimed sides = the scoreboard device `sbDev`); `againNeed` = [{i,u,d}] snapshot, a seat that changed hands is re-asked (`againCheck` also runs on claims changes). `capOf(claim)` = "hb" (can answer), "legacy" (presence without hb, or none `CAP_WAIT` 15 s after the seat was first seen: an app without presence) or "unknown" (first check-in not here yet: waited for). `againDevs()` = other devices holding seats that aren't legacy; a needed seat that turns out legacy counts as yes (older apps/rules can't answer, so the host starts as before); presWatch re-runs `againCheck` every 4 s while the host waits; `againCheck()` (after each intent and when the host asks) starts the rematch (`doRematch`) once every needed device said yes; a needed side nobody holds any more = "left the game, so the rematch can't start". Host: "X wants to play again", Play again, waiting text + `againCancel`. Guest: pop-up "X wants a rematch" (only when the host `hostCanAgain()`), else "Waiting for the host…". Home: a game left online shows one "Resume online match" card (`rejoin`); `resume` never continues a saved online game offline. The way back `dartsScorer.online` = {code, v, uid, mid} (`markOnline` keeps mid = current match id on render); `myOnline()` = marker for the signed-in account only (cards, rejoin, session-ended check); `isOnlineCopy(m)` = the saved game is that online game (any account; no mid = old marker = copy); `goOffline` no longer removes the marker: only leaving/forgetting/losing the game does, via `dropOnlineCopy(code)` (marker + its offline copy), used by leaveNow, Forget, lostAccess, rejoin finding the game gone / no access (not network errors), and session end; it drops only the exact marker given (`sameMarker`: code+uid+mid). `rejoinCode` is bound to its account, the exact attachment object in play (`online` identity, not just the code), `listenGen`/`commitEpoch` and the newest attempt (`rejoinGen`): a stale attempt stops quietly (no detach, no cleanup, no attach; `arcRefollow` gives the room in play its blocks back). Once it attaches (`att`), every later wait (seat transfer, `restoreScoreboard(code, ok)`, `restoreMyPrompts(code, ok)`) is checked by `mine()` before any change; if stale it detaches only `att`. `rejoinOnline` drops the tap if the account or marker changed during `fbInit`. A legacy marker without uid is dropped only when its game is gone. One way back per device: joining another room replaces it. Match report adds a red "Forfeit" row per forfeited game.
- Contrast: `applyTheme` derives `--on-accent`, `--accent-on-light/dark`, `--muted`, `--on-accent-ib` with `inkOn`/`toward` (WCAG AA); overrides at the end of the main `<style>`.
- Tests (emulator only): `cd tests && npm install && npm run rules|compat|phase2|…|phase6|audits|staging-tool`. Cleanup tool is dry-run only. Staging backup/rules helper: `tools/staging-rules.sh` (copied to scripts/ on the staging branch; tests in `tests/staging`).
