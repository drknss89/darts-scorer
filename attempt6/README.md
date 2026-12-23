# R31-D06-C C-1 Rev2.2: attempt 6 (expectation-only)

Attempt 5 (`3b5d449`) STOPPED at MC6. The candidate (274/274, 385/385), the baseline and MC1–MC5 matched, but one of my frozen MC6 predictions was wrong: `test_c1_09 / timeout_adverse_bytes_unattributed` PASSES under MC6, because MC6 keeps K2 suppression for a `child_timeout` B0.

This subtree is append-only. Its commit is the **attempt-6 freeze**: a direct child of STOP `3b5d449a047dbf7ea745b7e56f179e5b0d146378`, published before any attempt-6 dynamic step.

- **Changed:** only `expected/MC6.json`, in one row: FAIL → PASS, with the detail still null and the definition still FAIL. See `MC6-expected-vs-attempt5.diff`. The derived `mc_fail_sets` / `new_row_effects` entries and hashes in `predeclaration-attempt6.json` change with it. `derive6.py` asserts that every other expected file is byte-identical.
- **Unchanged:** the candidate `3619f19d…` (tree, files, pins), the tests, the 30 mutants (byte-identical copies in `mutants/`), the baseline and the 32-step sequence and order (274 definitions, 385 C-1 rows).
- **Tools:**
  - `iso3.sh`, `runner2.py`, `preflight3.py`, `m_hist.py` and `muts3.py` are byte-identical to attempt 5;
  - `harness6.py` has mechanical attempt-6 routing only (`harness6-vs-attempt5.diff`); the comparator, isolation and first-mismatch STOP are unchanged.
- **Authority:** #27 7974447269, with #27 7974869260 / #42 7974861180 (QA) and #27 7975088583 / #42 7975094834 (Security). Owner A&P: #27 7975247359, confirmed directly (#27 7975287618).
- **Run, once, from invocation 1:** `cd attempt6/tools && python3 -I harness6.py <freeze commit>`. `SHA256SUMS` lists only the `attempt6/` files.
