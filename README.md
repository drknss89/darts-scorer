# R31-D06-C Stage C-1 — contributor evidence (Claude)

Evidence-only, append-only branch. No workflow, nothing runs here.

- Scope: #27 7929204890 as amended by #27 7929299791 and #42 7929494167; owner A&P relay #27 7929611267, confirmed directly by the owner 2026-12-21 ~18:03 EST (ACK #27 7929658240).
- **Commit 1 = PREDECLARATION**, pushed BEFORE any baseline, mutation, candidate or row-logged execution:
  - `predeclaration-c1.json`: the 274 definitions, the 314 row ids, the per-name baseline (248 PASS / 26 FAIL), MC1–MC10 and M1–M11 expectations, the stop rule;
  - `mutant-hashes.json`;
  - `pinned-rev33-r31_probe.py`;
  - `candidate-frozen/`;
  - `tools/` (runner, isolation wrapper, controls, verbatim historical M1–M11, patch scripts);
  - `preflight.txt`.
- `logs/dev*`: development runs that came before the freeze. Disclosed; they are not controls.
- Strings such as `CANARY-…` and `ghp_SECRETTOKEN…` are fake fixture values from the public test file.

## Commit 2 — results (after the predeclaration)
- Candidate pushed: `qa/acceptance/r31-probe-d06c-rev1` = `f1015303ff2534d19a510450ef9c2b5c4f7260bb`.
- `results/summary-candidate.json` (274 PASS; the 314 rows by id), `summary-baseline.json` (248/26/0), `summary-mc.json` (MC1–MC10), `summary-m.json` (M1–M11), plus the per-run JSON.
- `logs/`: each run's isolation header line (uid 65534, CapEff/CapBnd 0, NoNewPrivs 1) and runner output.
- `post-control-status.txt`, `postflight.txt`.
