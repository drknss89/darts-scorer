# APP-02.5 — Game Instructions interface design
2026-12-16 — Proposed for owner acceptance; no implementation authorization implied.

Source: main index.html blob 9f8e73b254f9189fc253ccc98015c98c30bca51a; APP-02-GAME-INSTRUCTIONS.md and ROADMAP.md. Existing home has Your clubhouse tiles Players & Stats and Settings; preserve both and append Game Instructions. Existing setup and gameplay menu help remain. Killer uses a separate roundline instead of renderHeader; explicitly cover it.

## Screen wireframes (conceptual, not screenshots)
Phone (320–599 CSS px): single column, existing home hero and online tile unchanged; clubhouse tiles include book icon / Game Instructions / Learn the rules for every game / chevron. Library: Back, title, search, category chips wrapping, game rows, article full-width scrollable sheet. Gameplay: existing header/roundline plus compact book control in available header space, accessible name How to Play; no extra permanent row unless measured layout permits. Article overlay covers gameplay without resizing board or keypad.
Tablet (600–1023 CSS px): existing home layout retained; library two-column category/game list or responsive cards; article centered with readable width. Gameplay help centered sheet, scroll body, persistent close.
Desktop (1024+ CSS px): existing home layout retained; library left category/game navigation and right article pane, bounded reading width around 70 characters. Gameplay help centered modal, not a route away from match.
Breakpoints are proposed and must be reconciled with existing CSS and actual available width/text scaling; collapse to single column whenever needed.

## Library behavior
All 21 entries, four existing categories X01, Cricket, Party, Practice. Search case-insensitive by title and aliases (01, x01, cut throat, ATC, doubles, trebles, JDC, Bob's 27, 121, Catch 40); category All default; filter combines category and search; empty state Clear filters. No network, new permissions, or account requirement for reading where existing app permits access. Home entry under clubhouse; existing setup help remains accessible to local users. No game start action in article. Article sections objective, setup, play/scoring, example, winning, app controls. General library describes options; setup reflects selected settings; gameplay reflects active match game/options including Medley leg, with Medley overview link proposed. No external content or data collection.

## Navigation and state
Home -> library -> article -> library (retain filter/search/scroll) -> home. Desktop inline article selection. Setup -> rules -> same setup step. Gameplay menu -> rules -> menu. Direct gameplay -> rules -> gameplay. Origin is local UI state, not persisted/synced match state. Never modify score, turn, pending entry, history, ownership, online permissions, session or board scroll. Do not replace mandatory checkout, confirmation or session overlays; defer help while blocking modal active. Incoming online updates must continue normally; active game change updates help context without stale scoring instructions. Do not pause other players or bots; verify animation/camera interactions. Spectator help expansion is not authorized; preserve existing read-only boundaries.

## Visual and accessibility
Use existing theme tokens, typography and icon style; no fixed purple or new theme. Respect text-size settings, contrast, 44 CSS px minimum interactive targets, visible focus, semantic headings and accessible labels. Dialog focus containment, Escape and close, restore focus to opener, no background scoring clicks, scrollable body and reachable close at large text. Reduced-motion preference. No new animation. Keep score, current target, keypad and online indicators visible when help closed. No clipping in landscape, safe-area and zoom tests.

## Acceptance matrix
Phone 320x568, 390x844; tablet 768x1024 and landscape; desktop 1280x800 and 1920x1080; default and largest supported text size; all existing themes including custom contrast. Verify home with/without resume, local setup, all 21 articles, search aliases/no results, X01 partial entry, Cricket partial turn, Killer separate header, round games current/next target, Medley transitions, online opponent turn, undo ownership, bot/camera, animation, modal precedence, offline and spectator restrictions. Compare baseline and candidate layout; no score or network mutation caused by help actions. Automated and real-device evidence distinct. Claude independent review and owner approval before controlled integration.

## Scope and decisions
Proposed responsive breakpoints, aliases, desktop split pane, compact header control and origin-aware navigation require owner acceptance. No application code or deployment changes. Exact header fit, theme tokens, control labels and unpublished graphical candidate compatibility remain unverified. APP-02.5 design prepared, awaiting owner acceptance; APP-02.6 not started.
