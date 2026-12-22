# R31-D06-C C-1 Rev2.1: attempt 4 (deterministic `fair_pump` fixture)

Attempt 3 (`d5d4d1c`) matched the frozen record for the candidate (274/274, 367/367), the baseline and MC1–MC5. It STOPPED at MC6 on one extra FAIL in `fair_pump`, whose fixture used real writer threads. This subtree is append-only; its commit is the **attempt-4 freeze**, a direct child of STOP3, published before any attempt-4 dynamic step. All earlier evidence is untouched.

## Candidate Rev2.1
- Branch `qa/acceptance/r31-probe-d06c-rev2.1`, a direct child of `41b150b4…`. Its commit and tree are in the predeclaration.
- Changed: only the r4 (`fair_pump`) block inside `test_c1_05_capped_fair_transport`, and the workflow's `test_r31.py` SHA pin. The full diff is `candidate-rev2.1-vs-rev2.diff`.
- Unchanged: the probe, netlink and fetch bytes, the 247 originals and the main guard, every other row, all 274 definitions and 367 row ids, the 25 mutant texts, all 27 expected files and the sequence.

## New r4 trace rationale (static; nothing has run)
- **Setup:** the real `run_capped`, with dummy `os.pipe()` fds (no writers, no threads, no wall time); a scripted selector that reports both registered fds ready (bounded at 8 selects); and a scripted `os.read` that serves finite streams and never returns more than requested.
  - stdout: 48 chunks of 2,048 bytes;
  - stderr: 100 chunks of 1,000 bytes.
- **Expected trace:**
  - iterations 1 and 2: stdout gets 16 reads × 2,048 bytes and stderr 16 reads × 1,000 bytes, which fills exactly 65,536 bytes of stdout;
  - iteration 3: the first stdout read exceeds the cap, giving `cap`, then exactly one SIGKILL and no drain.
- **Assertions, each with its own message, all on the actual recorded trace:**
  - state `cap`;
  - retained stdout equals exactly the first 65,536 bytes read;
  - one SIGKILL;
  - every request is ≤ 4,096 bytes, and the fake never returns more than requested;
  - ≤ 16 reads per fd per iteration;
  - some pre-cap iteration served BOTH fds with nonempty data;
  - stdout beyond the cap was read (overflow);
  - `err_n` equals the stderr bytes actually read;
  - stderr never enters retained stdout;
  - no faults.
- **Non-vacuous:** an unbounded per-fd read loop, oversized reads, or starving stderr would each fail a distinct assertion.
- **Mocks** (`os.read`) are restored, and all fds closed, in `finally`.
- **Expected sets unchanged:** MC4's extra `reason` key is not asserted here, by design, so MC4's frozen set (`stderr_flood`, `stderr_saturating`) is unchanged. No MC touches the pump otherwise.

## Tools
- `iso3.sh`, `runner2.py`, `m_hist.py`, `muts2.py` and `preflight3.py` are byte-identical to attempt 3.
- `harness3.py`: mechanical attempt-4 routing, and the candidate binding (commit and five files) is read from `predeclaration-attempt4.json`. See `tools-vs-attempt3.diff`.
- Static proof: `static_check4.py` writes `static-check.json`.
- Run once, from the start: `cd attempt4/tools && python3 -I harness3.py <freeze commit>`. `SHA256SUMS` lists only the `attempt4/` files.
