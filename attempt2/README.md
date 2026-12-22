# R31-D06-C C-1 Rev2: attempt 2 (tooling-only)

Attempt 1 STOPPED at invocation 1, because its isolation preflight measured the wrong things (`37a5297`). That was a legitimate fail-closed STOP: no project test ran. Its files stay unchanged at their original paths, including the original manifest's extraneous `./.git` entry, which is recorded as a limitation.

This subtree is append-only. The commit that adds it is the **attempt-2 freeze**: a direct child of `37a5297766c6cd28e4d210799d47c5a8de903935`, published before any attempt-2 dynamic step.

- **Unchanged and re-verified by hash before invocation 1:**
  - candidate `41b150b41018133bbeea1abf1441b0800189e7d1` (tree `3c5be0b2…`, five files, two pins);
  - the original predeclaration (`1d789d5e…`);
  - all 27 `expected/` files, the 25 `mutants/` and the pinned Rev3.3 probe;
  - the 27-step sequence: 274 definitions, 367 rows.
- **New:**
  - `tools/preflight3.py`: namespace-local, strict and fail-closed, per #27 7935195281 as amended by #27 7935147015, #42 7935305725 and #27 7935419183.
  - `tools/iso3.sh`: `env -i` with the four fixed keys, applied before BOTH Python processes.
  - `tools/harness3.py`: checks freeze identity and every binding, records pre/post clean status for every run, and writes outputs only here.
- **Byte-identical copies of attempt 1:** `tools/runner2.py`, `tools/m_hist.py`, `tools/muts2.py`.
- **Run:** `cd attempt2/tools && python3 -I harness3.py <freeze commit>`, once, stopping at the first difference.
- **Manifest:** `SHA256SUMS` lists only the committed `attempt2/` files, excluding itself.
