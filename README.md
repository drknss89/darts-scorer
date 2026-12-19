# APP-02.7 independent offline regression: Claude contributor evidence

- Candidate `b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba` (feature/app-02-game-instructions); baseline `951e37a7b03403d58887bc6e6d93a54bbdab41ae`.
- Report: https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871727791
- This branch is evidence only: an orphan commit with no application files and no workflows, never to be merged.
- Contributor-executed (Claude), offline, on 2026-12-19. Not live, production, Firebase or physical-device testing, and not a certification.

## Layout
- `evidence/item1-strmask.log`: item 1 final (PASS). `item1-strmask-run1-toolbug.log`: preserved run-1 lexer defect. `item1-negative-control.log`: a one-token code mutation detected (FAIL as expected).
- `evidence/items2-5-analysis.log`: the named 75-check inventory, PASS/FAIL per check, exit code 0. `evidence/run1/items2-5-analysis-run1-checkbug.log`: preserved run-1 check defect (74/75). `evidence/run1/items2-5-analysis.log`: run-1 analysis of the run-1 data.
- `evidence/harness-{base,cand}.json`: final raw results per version, including the served pre-injection sha256, blocked requests, browser version, all `rulesFor` renders, articles, search, the 12 parity scenario states/tlogs, and per-case prompt layout and occlusion results with screenshot sha256.
- `evidence/run1/harness-*.json`: run-1 raw results (prompt layout in the same page; invalid, see below).
- `evidence/srv-*.log`: request logs of the two local `127.0.0.1` servers (8701 base, 8702 candidate).
- `evidence/postflight-checkouts.txt`: post-run HEAD, dirty-file count and index.html sha256 of both clones.
- `screenshots/fresh-page/`: 16 final prompt screenshots (targets 61/99 × widths 320/360/412/768 × base/cand).
- `screenshots/run1-invalid/`: 16 run-1 screenshots. INVALID for visual checks: a leftover Killer animation from earlier scenarios covered the prompt.
- `tools/`: `strmask.py` (item 1), `harness.py` (items 2–5 runner), `lib.js` (driver evaluated in the page), `analyze.py` (checks), `probe.py` (initial global probe).

## Isolation and injection trace (see tools/harness.py)
- Each version is served by `python3 -m http.server` bound to `127.0.0.1` from its own clean clone (8701 / 8702).
- Playwright context: `service_workers="block"`. A route handler aborts every request not to the version's own `127.0.0.1` port; the aborted URLs are listed in `blocked` in each JSON (Google Fonts CSS and the Firebase app SDK only).
- In-memory injection only: the response for `index.html` is fetched, asserted to contain the anchor `else render();\n})();\n</script>` exactly once, and the line `window.__qaEval = s => eval(s);` is inserted before the closure end. `served.original_sha256` (bytes before injection) equals the on-disk checkout hash, and `served.injected_sha256` is recorded. Files on disk were never written; `postflight-checkouts.txt` shows 0 dirty files.
- Deterministic init script, identical for both versions: an LCG `Math.random` (seed 20261219) and `Date.now` starting 1766160000000, +1000 ms per call.
- Environment: Python 3.13.18, Playwright 1.63.0, Google Chrome for Testing 158.0.8127.88 (headless), Node 22.23.5 (not used for tests).

## Disclosed defects (all in Claude's tools; the candidate and its assertions are unchanged)
1. Item 1 run 1: the lexer dropped the `}` closing `${…}`, so its own lossless self-check failed. Fixed; rerun PASS.
2. Items 2–5 run 1: a check expected `checkout()` to return booleans; it returns null or a route. Corrected to the same meaning; rerun 75/75.
3. Items 2–5 run 1 prompts: same-page screenshots occluded by a leftover animation. Redone in fresh pages, with an animation-settled wait and an `elementFromPoint` occlusion test per title, hint and button.
