# GAME-01 independent offline regression: Claude evidence (evidence only; orphan; never merge)

- Candidate `775528a6e8317486f6c8ce24eebdfe545f0fdc69` vs baseline/main `ddf4f8f25136ffce5a8b5922bf92cb500cdb2766`; chart oracle blob `ab9ec6bee78a59703e42fe114c2f34870d86a43a` (`evidence/chart-ab9ec6b.md`).
- Inventory (published before execution): https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7881691428 · Delivery: https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7881793045
- Independent executor: Claude, offline, 2026-12-20. Chrome for Testing 158.0.8127.88 (headless), Playwright 1.63.0, Python 3.13. Not physical-device, served/live, security-integration or owner acceptance.

## Files
- `evidence/analysis-run2.log`: the FINAL named check list (69 PASS, 2 FAIL), exit 1. `evidence/analysis-run1.log`: the preserved earlier analysis (64/70) of the run-2 data. The run-2 raw JSON was overwritten by run 3 and is NOT available.
- `evidence/harness-{base,cand}.json`: final raw results (G1 tables and solver outputs, G2 130+130 renders, G3 per-width hints with layout geometry, misc scenarios, served hashes, blocked URLs, page errors).
- `evidence/harness-run1.out` + `harness-run1-overlay-block.log`: preserved run-1 failure (an unanswered "darts at a double" prompt blocked a click). `harness-run2.out`/`harness-run3.out`: completion lines.
- `evidence/clip-measure.json`: supplementary per-route visible-text extent vs the hint box's padding box (clipping edge), every route 41–170, at 320/412 px, both versions (added after the strict check failed; the strict FAILs stand).
- `evidence/postflight-checkouts.txt`: post-run HEAD, 0 dirty files, index.html sha256. `evidence/srv-*.log`: the local 127.0.0.1 server request logs.
- `screenshots/`: 32 dock captures (`x01-<version>-<score>-w<width>.png`: 170/131/125/99 at 320/412/768/1280 × base/cand) plus `supp-cand-154-w412.png`.
- `tools/`: `harness.py` (runner), `analyze.py` (checks vs the chart oracle), `clip.py` (supplementary measurement), `shot154.py`, `dbg*.py` (debugging scripts used to diagnose the run-1/run-2 harness defects).

## Isolation
Each version served by `python3 -m http.server` bound to 127.0.0.1 from its own clean clone (8711 base, 8712 cand). Playwright: `service_workers="block"`; every request not to the version's own port aborted (only Google Fonts and the Firebase SDK were attempted). In-memory only: the `index.html` response gets `window.__qaEval = s => eval(s);` before its closure end; `served.original_sha256` = the checkout bytes. Identical deterministic init script on both versions. No disk writes to the checkouts.

## Redactions
None. No credentials, tokens or personal data.
