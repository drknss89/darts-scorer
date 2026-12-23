# R31-D06-C C-1 Rev2.2: attempt 5

This subtree is append-only. Its commit is the **attempt-5 freeze**: a direct child of the attempt-4 result `63e21bea4cff4dbe168a7d9d43aa22d2ceb12c9c`, published before any attempt-5 dynamic step. All earlier evidence is untouched: the original root, `attempt2/` to `attempt4/`, and every freeze and STOP.

- **Contract:** #27 7937750904, with #27 7939334195 (QA), #27 7958072069 (MC17 companion) and #27 7963532239. Owner A&P: #27 7974098879, confirmed directly in chat (#27 7974164037).
- **Candidate** `qa/acceptance/r31-probe-d06c-rev2.2` = `3619f19d1cea107d7562ef092e190f2d02153118`, a direct child of `a05d5df3…`. It changes only `acceptance/r31_probe.py`, `acceptance/test_r31.py` and the two workflow pins. See `candidate-rev2.2-vs-rev2.1.diff`.
  - **A1:** `_provenance` requires the exact raw shape (`{"0","1","2"}` → `[str, str]`) before any conversion; anything else is unavailable.
  - **A2:** with transport ok and a nonzero exit, a complete attributable report can only add an irreversible FAIL; otherwise the result is NV. `item_safety` returns safe only for `ran`.
  - **A3:** K2 also requires B0's finalized trusted code to be 0. The producer withholds a `safe`/`none` projection whenever trusted S ≠ 0.
  - **A4:** the r4 `fair_pump` test now has a single protected lifetime from the first `os.pipe()` through `run_capped`; the trace and its 16 assertion statements are identical.
- **Rows:** 18 new (`test_c1_09` +14, `test_c1_24` +4). Totals: 385 C-1 rows, 274 definitions; the 367 earlier ids and outcomes are kept.
- **Mutants:** 30 (`tools/muts3.py`, `tools/m_hist.py`; texts in `mutants/`).
  - MC1–MC14 keep their Rev2 intent; MC6 now also bypasses the trusted K2 gate.
  - New targets: MC15 → `fds_alias_collision_unavailable`, MC16 → `rc_nonzero_entry_fail`, MC17 → `rc_nonzero_safe_looking` (via its companion), MC18 → `producer_safe_item_after_trusted_fail_withheld`, MC19 → `producer_valid_safe_envelope_trusted_fail_withheld`.
  - M1–M11 are historical.
- **Expected records:** `expected/` holds 32 files, every per-row status derived statically. The 367 existing rows keep their frozen outcomes. The effects on new rows (`new_row_effects` in the predeclaration) are:
  - MC2: the two trusted-FAIL producer rows;
  - MC6: all 14 new C2.4 rows and both item-producer rows;
  - MC9: `rc_nonzero_safe_looking` and all 4 producer rows (core and exit through `final()`);
  - MC11: `rc_nonzero_safe_looking` (without facts-first reporting, the companion's trusted S becomes 2 instead of 0);
  - MC15–MC19 as listed above.
- **Static proof:** `static_check5.py` writes `static-check.json`.
- **Tools:**
  - `iso3.sh`, `runner2.py`, `preflight3.py` and `m_hist.py` are byte-identical to attempt 4;
  - `harness5.py` has mechanical attempt-5 routing plus attempt-local sequence, expected data and mutants (see `harness5-vs-attempt4.diff`);
  - `build_predecl5.py` writes the predeclaration.
- **Run, once:** `cd attempt5/tools && python3 -I harness5.py <freeze commit>`. `SHA256SUMS` lists only the `attempt5/` files.
