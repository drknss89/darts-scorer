# R31-D06-A Rev3.3 — contributor evidence (Claude)

Evidence-only branch. No workflow, no application file, nothing runs here. Commits are append-only.

- Scope: owner A&P to #42 7919986884, confirmed directly by the owner 2026-12-21 ~12:18 EST (#27 7920506005)
- Candidate: `qa/acceptance/r31-probe-d06a-rev3.3` (not pushed at the time of commit 1). Frozen copies are in `candidate-frozen/`; hashes are in the predeclaration.
- **Commit 1 = PREDECLARATION**, published before any control, baseline, mutation, schedule comparison or edge case was run:
  - `predecl/oracle-rev6i-204.json`: pinned Rev6i tuples for the 204 fixtures, generated without loading the candidate probe
  - `predecl/predeclaration-rev33.json`: every expectation, D window, stop rule and changed-definition list
  - `predecl/mutant-hashes.json`: SHA256 of each of the 11 mutant probes
- Later commits add results (`results-*.json`, `logs/`) and the delivery report.
- `logs/dev*` and `logs/full247-frozen.log`: development runs of the candidate suite, kept as disclosed. They came before the predeclaration and are not controls.
- Placeholder strings such as `ghp_SECRETTOKEN…` in logs are fake fixture values from the public test file.

## Commits 2–3 — results (after the predeclaration in commit 1; commit 2 held only this README section because the copy tool was missing, commit 3 adds the files)
- Candidate pushed: `qa/acceptance/r31-probe-d06a-rev3.3` = `66a8019dde339cf5e36a5942529dcbc14e30eae7`
- Results:
  - `results-baselines.json`, `results-mutations.json`, `results-compare.json` (all 612 rows), `results-edges.json`
  - `logs/baseline-*.log`, `logs/mutation-M*.log`, `logs/full247-final.log`, `logs/original190.log`
- Clean-status records: `pre-control-status.txt`, `post-control-status.txt`
