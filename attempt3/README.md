# R31-D06-C C-1 Rev2: attempt 3 (one-line preflight aggregate)

Attempt 2 STOPPED at invocation 1 (`19366a4`). All eight isolation checks were recorded true, but the aggregate required `len(c) == 9`. That was a legitimate fail-closed STOP: no project test ran.

This subtree is append-only. Its commit is the **attempt-3 freeze**: a direct child of STOP2 `19366a4af8fd95fbcac46cbb62ad49971312958b`, published before any attempt-3 dynamic step. Everything earlier stays untouched: the original root, `attempt2/`, both freezes and both STOPs.

- **`tools/preflight3.py`:** only line 148 changes, to `set(c) == {8 literal names} and all(v is True for v in c.values())`. No check predicate changed.
- **`tools/harness3.py`:** mechanical attempt-3 routing only (paths, ordinal, predeclaration name, freeze parent, clean filter); the compare and stop logic is unchanged.
- **Byte-identical to attempt 2:** `iso3.sh`, `runner2.py`, `m_hist.py`, `muts2.py`.
- **Static proof (AST parse only, run before this freeze):** `static_check3.py` writes `static-check.json`. It confirms:
  - the only changed line is 148;
  - the 8 check assignments, with `ipv6` assigned in three mutually exclusive if/elif/else branches;
  - the exact aggregate expression and its literal set equal those keys;
  - no other semantic change;
  - only mechanical harness changes.
  The diff is `tools-vs-attempt2.diff`.
- **Unchanged and re-verified by hash before invocation 1:** candidate `41b150b4…`, the original predeclaration, the 27 expected files, the 25 mutants, the pinned probe and the 27-step sequence (274 definitions, 367 rows).
- **Run, once:** `cd attempt3/tools && python3 -I harness3.py <freeze commit>`.
- **Manifest:** `SHA256SUMS` lists only the committed `attempt3/` files, excluding itself.
