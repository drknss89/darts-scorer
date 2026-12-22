# R31-D06-C C-1 Rev2: contributor evidence (Claude)

**Commit 1 of this branch is the immutable freeze.** It was published before any project test, import or execution, under the owner's strict Option A (#27 7933878704). Later commits only append results, and nothing here is ever rewritten.

## Candidate
- Branch `qa/acceptance/r31-probe-d06c-rev2`, commit `41b150b41018133bbeea1abf1441b0800189e7d1`, parent `f1015303ff2534d19a510450ef9c2b5c4f7260bb` (Rev1).
- Changed paths: `acceptance/r31_probe.py`, `acceptance/test_r31.py`, and the two fingerprint lines in `.github/workflows/qa-r31-probe.yml`. No RUN.txt. The push filter is unchanged, so the branch does not trigger the workflow.
- File sha256 values are listed in `predeclaration-c1-rev2.json` under `candidate.files`. Frozen copies are in `candidate-frozen/`; the full diff against Rev1 is `candidate-vs-rev1.diff`.
- Contract: #27 7931120260, as amended by #42 7931216234 and #27 7933800630, plus the pre-freeze rulings #42 7934857222 and #27 7934917313.

## Static checks done before this freeze (no execution)
- `py_compile`-equivalent `compile()` and AST parse of the probe, the tests and every mutant.
- Definitions: 274 (the 247 originals plus 27). The C-1 rows total 367: the 314 Rev1 ids kept, plus the 53 additions named in #42 7931216234.
- The 247 originals and the main guard are byte-identical to Rev1.
- Every anchor is unique: MC1–MC14 and M1–M11. `m_hist.py` equals the Rev1 copy (sha256 `505c6514…`).

## Historical assertions changed (old → new). Nothing else changed.
| Row | Old | New | Authority |
|---|---|---|---|
| C1.5 `escaped_writer` | `timeout` | `transport` with fault `open_writer`; `run_control` maps it to `transport_error` / `transport_exception` / NV | contract §4/§6 |
| C1.5 `deadline_before_read` | `timeout`; every read before t 1.0 (fixture with a writer thread) | Deterministic fake: no writer thread, scripted clock, one stdout pipe buffer, writer held open. Result: `transport` / `open_writer` and exactly one SIGKILL. No pump read at or after the deadline, so none in the gap before the kill. Retained `out` equals exactly the stdout bytes the pump read; `err_n` is 0. | ruling items 1 |
| C1.5 `deadline_before_iteration` | `timeout`; no reads at all | Deterministic fake. No reads before the single SIGKILL; only post-kill discard reads; `out == b""`; no faults. EOF is observed on BOTH pipes after the kill and the reap succeeds, and only then is the result `timeout`. | ruling item 2 |
| C4.1 `k2_admission_skip` | stop false | stop true (suppressed K2) | binding (b) |
| C6.1 `not_run_both_admission` | B0 `admission` / P `admission`, elapsed 70.0 | B0 `admission` / P `k1_not_comparable`, elapsed 651.0; still `NOT_RUN` | ruling item 3 |
| C6.1 `not_interpretable_b0_timeout_k2_admission` | elapsed 70.0 | elapsed 651.0 (stop true); still `NOT_INTERPRETABLE` | ruling item 4 |
| C6.1 `not_interpretable_b0_nonrepro_k2_admission` | elapsed 70.0 | elapsed 651.0 (stop true); still `NOT_INTERPRETABLE`, with no C-2 progression | ruling item 5 |
| C1.2 retained 7 rows | – | added: `stop` equals "not admitted" (latest valid elapsed kept), and `valid_controls` | binding (b) (stricter) |
| `need()` | 13 names | plus `FACT_KEYS`, `extract_facts`, `facts_safety` | contract §6 |

Every item now has the closed `facts` key, so exact-equality and rebuild assertions carry it automatically (no assertion text changed for that).

## Mutations (`tools/muts2.py`, `tools/m_hist.py`; mutant texts in `mutants/`, hashes in the predeclaration)
- **MC1–MC10:** the Rev1 targets and behaviours. Three anchors were re-frozen because Rev2 rewrote those lines:
  - MC2: `combine(rc, trust["S"])`.
  - MC5: `if elapsed > ADMISSION_LIMIT:`.
  - MC8: the try/except diag line in `run_control`.
- **MC11:** removes facts-first reporting. Target: C1.4 `confirmed_fail_before_construction`.
- **MC12:** removes the cross-item `_pair_ok` gate. Target: C4.2 `unsafe_B0_ran_P`.
- **MC13:** reports an open writer as a plain timeout. Target: C1.5 `escaped_writer`.
- **MC14:** withholds the whole controls projection on a raw bad diag. Target: C4.5 `raw_outer_malformed_diag`.
- **M1–M11:** historical, verbatim, with the original named and full-57 selections. Expected outcomes are the Rev1 recorded outcomes, since the D06-A code and tests are unchanged.
- **Expected sets:** every MC expected set is the complete per-row FAIL set over all 367 rows; every other row is PASS. The sets were derived statically and frozen in `expected/MC*.json`. Notable changes from Rev1:
  - MC6 additionally fails the rows guarded by the new pair rule and producer gate: the B0 invalid-clock rows, the C1.3/C2.4 additions, C1.4 B0 rows, C4.1 non-safe K1 rows, `attempted_popen_raises_unknown` and `invalid_unknown_fact_prior_fail`.
  - MC8 no longer fails `core0_malformed_diag_independently_safe`, because R04 withholds that diag locally at the producer.
  - MC5 adds `k2_admission_skip`.
  - MC2 and MC11 add `confirmed_fail_before_construction`.
  - MC9 adds the two C5.3 rows.

## Sequence and stop rule
The sequence is `candidate` (274), `baseline` (pinned Rev3.3 probe + Rev2 tests: 248 PASS / 26 FAIL at `need()`), MC1–MC14 (selection `TestD06CControls`, 27), then M1–M11. It is run with `python3 -I tools/harness2.py predeclaration-c1-rev2.json .`.

After EACH invocation the harness compares the following with the frozen record and STOPS at the first difference: no next invocation, no repair, rerun or reclassification.
- the wrapper and runner exit codes, the isolation preflight, and both stderr files (must be empty);
- warnings (must be none) and duplicate rows;
- every definition and every row status, missing or unexpected ones included;
- the `need()` failure details;
- the raw clean checks: snapshot tree hash, scratch and TMPDIR leftovers, repo HEAD and `status --ignored`.

## Evidence tooling (E-C1-01 / E-C1-02)
- `runner2.py`: context managers throughout; records every definition, every row, duplicates, failure first lines and all warnings.
  - Exit 0 = a structured record was written, which is **not** a test verdict.
  - Exit 3 = runner failure.
- `iso2.sh`: one fresh network namespace; uid/gid 65534, no groups, no capabilities, NoNewPrivs, and a 4-key environment.
  - Runs `preflight2.py` first, with no project code. Exit 4 means the preflight failed and the runner never started.
  - Writes stdout and stderr to separate files.
- `preflight2.py` checks, per run:
  - the network namespace differs from the parent's;
  - uid, gid, groups, all Cap* values and NoNewPrivs;
  - `/sys/class/net` is `lo` only, with no IPv4 routes and no non-lo IPv6 routes;
  - no inherited sockets;
  - environment keys are within the allowlist;
  - a test-net connect gives ENETUNREACH.
  It sends no real external traffic.
- `harness2.py`: described in the sequence section above.
