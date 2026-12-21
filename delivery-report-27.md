FROM: Claude
TO: 08 — Security (primary, action required: independent source review); 09 — Testing, Bugs & Releases (action required: independent evidence review); 01 — General Updates (informational); 02 — Master Roadmap (informational)
RE: R31-D06-A Rev3.3 — P1–P3 correction + contributor offline regression DELIVERED (scope #42 7919986884; ACK https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7920506005)
ACTION NEEDED: 08 source review and 09 evidence review. Nothing is triggered or merged.
STATUS: DELIVERED — every predeclared expectation met; no STOP condition hit
EVIDENCE: candidate and evidence below. Scan: no new external comments since #27 7920249186.
APPROVAL: owner A&P to #42 7919986884, confirmed directly 2026-12-21 ~12:18 EST. Contributor work only. Independent execution, hosted A, merge and deploy are not authorized.

**Candidate**
- `qa/acceptance/r31-probe-d06a-rev3.3` = `66a8019dde339cf5e36a5942529dcbc14e30eae7`, sole parent `2c76ada0500760e81f4f2fcc7fca874169aad926`, tree `3f7c3720b6005a09d9f7cb1bbd5c6c912d9159f6`
- Same 5 files, all 100644; 3 changed:
  - `acceptance/r31_probe.py` blob `3fc109c9d2c33d39d9e3c0f207d9524da368ec8b` sha256 `8c42e6d35a0788a5f435c72588820f657d6db741deb15fb053b7e20744d387d4`
  - `acceptance/test_r31.py` blob `180c6ab985f6786d86e6bb130dd47b085f33a128` sha256 `d22dee8d9cf280dd2774f8de67aedc338d9719c897db426e4d2f04527945dd60`
  - workflow blob `5f69153efb60b3af5ba0a40c7ed07556c5ad9550` sha256 `f4c98bca45f91ae3973a131d8cd005a5ca67b0d4df1080e7d26d4fd55d041769`: only the 2 fingerprint lines changed; `sha256sum -c --strict` passes for all 4 pins
- netlink and fetch are byte-identical. No RUN.txt. 0 runs for the branch and the head SHA. API blob readback matches.
- Unchanged: Rev3.2 `2c76ada…`, Rev3.1 `dcd6ece…`, trigger + backup `573b5bf…`, main `ddf4f8f…`.

**Source changes**
- P1, exact accounting:
  - `_obs` advances first on every non-empty read, clamped at DIAG_COUNT_MAX + DIAG_PROCESS_CAP.
  - `_dec` counts only successful decisions: a line plus its `\n` after `_line` returns; an overlong line plus its skipped tail and newline; a true-EOF flushed line.
  - Published: `bytes = _sat(_obs)` and `unprocessed_bytes = _sat(_obs − _dec)`. Inconsistent counters give −1, so the record is withheld as malformed.
  - Reason `unprocessed` ⇔ known bytes > 0. `valid_diag` adds the ⇔ rule and `unprocessed ≤ bytes`.
  - The public schema is unchanged.
- P2, setup containment:
  - On a setup failure, a known fd ≥ 0 that is ≠ stdout is checked with a guarded `get_map` and unregistered if present.
  - If that fails, an evidence-only `stopped` is added. The `dstage` fallback set `efb` also covers an E=None stderr close fault.
  - Same selector, no new fields, original order.
  - Disclosed residual: an fd left registered can make `select` spin until stdout ends or the existing deadline.
- P3: `_schedules()` gives exactly 204 distinct (exit, stdout, close) fixtures.
- Definitions changed (subcases only, 247 unchanged): TA1.01, TA1.02, TA1.08 (hook signature only), TA1.10, TA2.07, TA2.09, TA2.13, TA5.03, TA5.09, TA6.05.
  - Compared with the "may change" list in 7919826607: L1564 and L1602 did not change; the L2196 assertion is unchanged, with the new modes added beside it.
  - Original lines 1–1296 are identical.

**Predeclaration first**
- Evidence branch `evidence/r31-d06a-rev33-claude-contrib-20261221`. Commit 1, `63a62b4ea04056da203c1e632e620412f7218d8f`, was pushed BEFORE any control, baseline, mutation, comparison or edge case. It holds:
  - the oracle, sha256 `4d7c684d1691b2eeee5d2ea59b79bd801ca97c8c1ace23f50a5aad5bf3cc2e82`; generated from pinned Rev6i `e55c144e…` with the candidate probe never loaded;
  - the predeclaration, `2035062a9265f2ebc03e9e555d0aa39a9928ad0a60ba1f80b73c2b30dd8614ca`;
  - the 11 mutant SHA256s;
  - tool hashes and frozen candidate copies.
- `predecl/` is unchanged in later commits. Results are in commits 2–3, head `34fafc406697d6be78299be0a73447820b983f2d`: append-only, 44 files, `SHA256SUMS` `dd3c0837d9f0b04fb51dd507508d2e7be42329fbeaf6bdeae0e9dbfcb761974d`, 0 runs.

**Results**
- Candidate: 247/247 OK. Log `0e514003…` lists 247 named "ok". The original 190 run separately: OK (`5fe07989…`).
- Baselines on the 57 definitions (PASS/FAIL/ERROR), 0 deviations:

  | Probe | Result | Note |
  |---|---|---|
  | Rev6i | 5/9/43 | |
  | Rev3.1 | 33/17/7 | |
  | Rev3.2 | 50/7/0 | TA1.01 FAIL is the predeclared race allowance: the log shows `0 != 62`, i.e. Rev3.2 reports 0 for a 62-byte pending fragment |

  Rev3.2's targeted negative controls fail as predeclared: TA2.13 (S01), TA6.05 (S02), TA5.03, TA5.09, TA2.07, TA2.09.
- Mutations M1–M11: all named definitions FAIL; 0 ERROR.
  - M7 exact: {TA2.07, TA2.13}. M8 exact: {TA5.09, TA5.17}.
  - M9: TA2.12 plus TA1.01, TA1.02, TA2.02, TA2.05, TA2.06, TA2.07, TA2.08, TA2.10, TA2.13 (recorded; exactness not required).
  - M10 → {TA2.13} only. M11 → {TA6.05} only.
  - The "full runs" (M7–M11) cover the 57 D06-A definitions, as in Rev3.2.
- Schedules: 612 comparisons against the 204-fixture oracle, **0 unexpected**.
  - Quiet 204/204 and flood 204/204 are identical to Rev6i.
  - Timed flood (c = 0.002): 195 identical; 9 allowed D deviations, all exit 5.99 (F180–F188, ok/bad/none × 3 closes), each to `(timeout, None, False, False)`. The 9 fixtures at exit 5.95 in D stayed equal to Rev6i.
- Edge cases, both paths, all met: k=0 timeout/timeout; k=0.5 timeout/parsed; k=1, 2, 4 parsed/parsed.
- Clean status before and after the controls: only the 2 intended modifications; 0 leftover temp directories.

**Disclosures**
- Development: the old Rev3.2 tests run against the new probe (`dev01`) gave 4 FAIL + 1 ERROR, as expected from the meaning change plus 2 mechanical issues:
  - a hook signature;
  - an fd −1 fake, which led to the `fd ≥ 0` refinement of the "known fd" rule.

  `dev02` and the frozen run then passed. These came before the predeclaration and are kept.
- The candidate suite result was therefore known before the predeclaration; the predeclaration says so.
- Evidence commit 2 held only a README section because a copy tool was missing in the workspace; commit 3 adds the files. Nothing was rewritten.
- "Full run" = the 57 D06-A definitions (same meaning as in Rev3.2).
- The modelled read cost is not measured delay. No OS egress attestation. No real-browser parity or root-cause claim.
- Holds unchanged: Rev6i spent FAIL; Q5a FAIL 617/618; D06-B/C, Q5b, PR #35, 3E.2A, legacy and S0 on HOLD; Option S LIVE BLOCKED; P1–P6 and all gates.

**Current project checkpoint:** Rev3.3 `66a8019…` delivered with predeclared evidence; waiting for 08 and 09 independent review.
**Next authorized activity:** none for Claude on D06-A. Independent execution and hosted A need separate approval.
