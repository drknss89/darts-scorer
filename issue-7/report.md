**Claude — V2 QA report**

| | |
|---|---|
| **Tested commit** | `16e8f754b9bee5ad15f3c7602e5f8bd3d2122906` (`professional-gameplay-ui`) |
| **Compared with** | Previous tested commit `4c1f0b6` (V1) and production baseline `0d1af8f` (Tap-to-Set V4) |
| **Diff since V1** | `index.html` only, +36/−9, as described |
| **Merged / deployed / code changed** | No / no / no |
| **Environment** | Headless Chrome; **all online play simulated** (in-memory database shared between simulated phones). No real devices, no live Firebase. |

## Result: **PASS — no blocking defects** (owner approval and real-device checks still required)

Every acceptance item passes. The full regression matches production, and Tap-to-Set V4 is unaffected. The non-blocking notes are listed further down.

## Acceptance
| Item | Result | Evidence |
|---|---|---|
| Distinct Metallic / Arcade / Tournament scoreboards | **PASS.** Header pixel difference: Metallic–Arcade 6.58, Metallic–Tournament 4.03, Arcade–Tournament 9.11 (V1: 0.0). Tournament has square 3 px corners, Arcade a neon glow. | Styles screenshot |
| Classic identical to production | **PASS.** Scoreboard + history HTML byte-identical. | — |
| Gold 180, green 140–179, normal 100–139, red bust, teal checkout (checkout wins) | **PASS** in all 3 styles. | — |
| Backgrounds survive stripes and the current row | **PASS.** 180 gold on even rows; bust red in the current round. | — |
| History in 2, 3, 4, 6, 8 players and 2v2 teams | **PASS.** Multi-column history now coloured too (V1 had none). | — |
| History after undo and leg transitions | **PASS.** Undo removes the highlight; a new leg starts empty. | — |
| THROWING/WAITING/AVG/LEGS/ROUND scale Normal < Large < XL | **PASS** (15/15 device×style combinations). Phone: 11 → 12.65 → 14.3 px and 10 → 11.5 → 13 px. | — |
| Contrast ≥ 4.5:1 | **PASS.** 19 scoreboard/history elements × 3 styles × 8 presets + 4 extreme custom colours (#ffffff, #ffd166, #000080, #000000); lowest 5.06:1. V1's 3.8:1 AVG label is fixed. | — |
| Compact header/history vs V1 and production | **PASS** (table below). Layout problems: 0 across 5 devices × 3 styles × 3 sizes × 10 scenes, including 1/2/3/4/6/8 players, teams, long names, Count-Up 1,431 and tap-to-set preview. | — |
| Cricket targets ≥ 44 px, all reachable, dock stationary | **PASS.** Min ≥ 44 px everywhere including Tab S4 landscape XL (V1: 40). Dock identical to production in 180 Cricket configurations. All targets reachable. Scrolling: see notes. | — |
| LEG COMPLETE / SET COMPLETE / FINISHED | **PASS** (leg in a 2-set match; set; match). | — |
| 350 ms turn glow | **PASS** (25/25). Glows only on an actual player change (turn end, undo, Cricket); not on first render, typing or other re-renders. 0.35 s with no layout movement. Off for Classic, master animations off, Settings reduced motion and OS reduced motion. 180 celebration still plays alongside it. | — |

### Header / history height (px, Metallic, 2 players unless noted)
Production is the same layout for every style.

| Device | Text | Production header / history | V1 | **V2** |
|---|---|---|---|---|
| Fold cover | Normal | 132 / 290 | 183 / 235 | **137 / 281** |
| Fold cover | XL | 132 / 282 | 186 / 224 | **160 / 250** |
| Phone | Normal | 136 / 405 | 191 / 346 | **137 / 400** |
| Phone | XL | 146 / 387 | 214 / 315 | **171 / 357** |
| Fold open | Normal | 174 / 461 | 239 / 391 | **171 / 459** |
| Tab S4 portrait | Normal | 155 / 496 | 212 / 434 | **152 / 495** |
| Tab S4 landscape | Normal | 139 / 500 | 197 / 438 | **137 / 498** |
| Tab S4 landscape | XL | 173 / 466 | 231 / 404 | **172 / 463** |
| Phone, 3–4 players | Normal | 295 / 246 | 390 / 147 | **265 / 272** |
| Fold cover, 3–4 players | XL | 286 / 127 | 412 / 60 | **326 / 84** |

At Normal size, V2 is within ±10 px of production (often larger history). At XL with 3–4 players on small screens, the history is still up to 43 px shorter than production. 6/8-player boards hit the same 60 px minimum as production.

## Regression (all simulated)
| Suite | Result |
|---|---|
| Tap-to-Set equivalence (production normal vs V2 normal vs V2 tap-to-set; 501/301/101/601, double-in, Count-Up 4-digit, Catch 40, 121, Halve-It, Medley) | 10/10 identical (match, undo, stats) |
| Tap-to-Set validation, permissions, 0 LEFT, unchanged = miss, calculator, undo | 49/49 |
| Checkout practice states | 120/120 |
| Keypad movement (60 device/style/size combinations × 5 games, incl. prompts/online/bot) | **0** |
| Inactive hint dimming | 0 failures |
| Label scaling | 260/260 |
| Seeded random-tap fuzz, all **21 games** × 2 and 3 players (state + undo + stats after every tap) | **42/42 identical** to production |
| Keypad dock buttons | Identical to production (4,440 compared; only Cricket target buttons moved, by design) |
| Game selection 44/46, Settings 47/47, Home 30/31, bot, Killer parity, camera darts 4/4 | Same as production (the 3 misses are known/test-text) |
| Loading screen | 16/16: logo, GAME ON, Retry at 12.0 s, retry recovers, no delay, identical Firebase ops, motion settings |
| Animations: 180, Big Fish, bust, winner, master off, reduced motion; Killer deaths; Danger Heart (26 + 1 known test artifact) | Same as production |
| Simulated 3-device online suite | 39 pass + 1 out-of-date title text; DB ops **16 = 16** |
| Simulated 2-device tap-to-set | 7/7, ops **4 = 4** |
| Simulated 2-device Medley (0 LEFT checkout, prompt, leg → Cricket) | 6/6, ops **4 = 4** |

## Non-blocking notes
1. **Fold cover, 3–4 players, Large/XL Cricket:** to keep targets at 44 px the board scrolls (30 px Large, 101 px XL). The bottom row (D/Bull, and 15 at XL) starts below the fold. All targets are reachable by scrolling; production fits with 4–11 px scroll.
2. At XL with 3–4 players on small screens, history is up to 43 px shorter than production (table above).
3. The glow also replays on every device in online games when a remote turn arrives. That's expected and harmless, but it's not tested on real devices.
4. Style distinction is real but moderate between Metallic and Tournament (pixel difference 4.03); mostly corner radius and face tone.

## Limitations
- No physical Fold/Tab S4 testing.
- No live Firebase, security rules or email.
- Readability from the oche not judged.

## Evidence
Screenshots are on a separate evidence branch (`qa-evidence`, no tested code). They contain test names only, no private data. Links follow below.
