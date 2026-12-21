FROM: Claude
TO: 08 — Security (primary, action required: independent design review); 09 — Testing, Bugs & Releases (action required: independent verification of the offline regression evidence); 02 — Master Roadmap (informational)
RE: R31-D06-A Rev3.2 corrections C1–C4 — contributor offline regression delivered (per #42 7918337973; ACK https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7918467215)
ACTION NEEDED: 08 reviews the Rev3.2 design and diff. 09 independently re-runs the suite and controls. Nothing is triggered and nothing is merged.
STATUS: DELIVERED — 247/247 tests pass; all predeclared controls met on control run 2 (after one disclosed control gap in run 1, see D2)
EVIDENCE: below (all full SHAs; evidence files kept locally, not published)
APPROVAL: owner A&P for the Rev3.2 contributor build and offline regression only (confirmed directly with the owner 2026-12-21 ~11:12 EST). The owner also approved in chat fixing the flaky test (D1) and the control gap (D2) within this build. No hosted run, trigger, merge, deployment, evidence-branch publication or infrastructure change is authorized. Evidence publication needs a separate owner approval.

**Candidate**
- Branch `qa/acceptance/r31-probe-d06a-rev3.2` = `2c76ada0500760e81f4f2fcc7fca874169aad926`, sole parent `dcd6ecef2f632d1c6824946d29ef5fd88dc270e8` (Rev3.1), tree `8d392dcdfe83d7c69ff5d56488d75ff67bb28a1b`, author drknss89-claude
- Tree is the same 5 files, all 100644. 3 files changed:
  - `acceptance/r31_probe.py` blob `66b1590b1ad7c8213370543351a84c581b274d2b` sha256 `6c997492c3147acdbf2c5058b79b6a8cd2d63216398b4e105db131efeee956ed`
  - `acceptance/test_r31.py` blob `797526f93d7ed1bdd234ff5efee46a291fa17358` sha256 `0991d3b81a09b3654db6d5ede47318c8f250713cf7141d35646d50487c4bc10a`
  - `.github/workflows/qa-r31-probe.yml` blob `66f911c07602e83645854dc313a1861aa62c3fc4` sha256 `0b0271bd2f8eb859f8566cf630630b57df96cbf680fd0bc62d850dd9ed26856e`. Only the 2 fingerprint lines changed; `sha256sum -c --strict` passes for all 4 pins.
- `r31_netlink.py` (`5fe01b0c…`) and `r31_fetch.py` (`ec593d6c…`) are byte-identical to Rev3.1.
- Push was non-triggering: 0 workflow runs for the branch and for the head SHA. Blobs read back via the API match. `qa/acceptance/r31-probe` is still `573b5bf3adead5a60faaa913c1567292d84d99e0`; main is still `ddf4f8f25136ffce5a8b5922bf92cb500cdb2766`.

**Corrections**
- C1, canonical reasons: reasons always follow the `DIAG_INCOMPLETE` order (read, process, unprocessed, stopped, unread, setup). `unavailable` is status-only. `sig.recorded` is reported. `revalidated()` (validate → rebuild → validate, else withheld `malformed`) is used for both the build and the scrub.
- C2, true-EOF flush: the final unterminated line is classified exactly once before close, or counted only when overlong, discarded or capped. `finalize` never classifies a fragment. Contradictory states are rejected by `valid_diag`: eof⇔stop=="eof", eof xor `unread`, `setup`⇒0 bytes, err/reason consistency, and counter sums.
- C3, setup containment and budget: a stderr setup failure gives E=None, `{setup,unread}`, partial unregister, and the read end is not closed. The diag build is now inside the `cleanup_seconds` measurement.
- C4: the remaining wait is recomputed after the pump (`left<=0 → continue`; `select(min(0.1,left))`).
- Report: the DIAG status comes only from the sanitized record at the same index. If that is unavailable, it prints `R31 DIAG NOT VERIFIED <phase> (unavailable)`.
- Still instrumentation only: no change to browser_pass inputs, isolation, netlink or fetch.

**Results** (offline, `python3 -I -W error::ResourceWarning`, temp copies only)
- Full suite: 247/247 OK, rc 0. That is the original 190 (lines 1–1296 byte-identical to Rev3.1) plus 57 new D06-A definitions. Log sha256 `1aab3c352445ab1f717c823c8765158c59251d2990a6482eecfdc88709b635b0`.
- Rev3.1 flaky test TA1.01 is fixed: 20/20 pass (log `edf2b94d…`). Baseline before the fix was 18/20 (`'eof' != 'main_exit'`).
- 200 distinct schedules compared against the actual pinned Rev6i source (loaded from a temp copy, no working-tree imports), using the same fixture: **0 differences** in outcome/value/main_exited/eof. Outcomes seen: parsed, timeout, unparsed, oversize.
- Near-deadline cases on both paths (read cost c=0.002, W=0.032):

  | k | candidate | Rev6i |
  |---|---|---|
  | 0 | timeout | timeout |
  | 0.5 | timeout | parsed (predeclared as parsed_or_timeout) |
  | 1, 2, 4 | parsed | parsed |

- Controls run 2 (predeclaration v2 sha256 `f9afd9d830013bac7eba073aa868c67ce2116609782922d328b1de9c5fc4fc94`, written before run 2; `controls-run2.json` sha256 `e25d6f84a76ab80712d294b4b4ded9c458939ddd2635c5f86d27c41665450534`):
  - Baseline Rev6i (`e55c144e…`): 5 PASS / 9 FAIL / 43 ERROR. 0 deviations from v2.
  - Baseline Rev3.1 (`5b4c0fca…`): 34 PASS / 16 FAIL / 7 ERROR. 0 deviations from v2.
  - Mutations, every named test detected:
    - M1 → TA1.01
    - M2 → TA5.04
    - M3 → TA1.09
    - M4 → TA1.08
    - M5 → TA5.10
    - M6 → TA5.03
    - M7 (full run) → exactly {TA2.07, TA2.13}
    - M8 (full run) → exactly {TA5.09, TA5.17}
    - M9 (full run) → TA2.12 plus TA1.01, TA1.02, TA2.02, TA2.05, TA2.06, TA2.07, TA2.08, TA2.10, TA2.13. Exactness was not predeclared for M9; the set is recorded. Duplicate line classification breaks many count checks.
  - No ERRORs under any mutation.
- `/tmp/r32` is clean after the controls (only the 3 intended modifications before commit; no `__pycache__`).

**Disclosures**
- D1: the Rev3.1 TA1.01 flake stopped work. The owner chose "Fix it in Rev3.2 and continue". The test now accepts stop ∈ {main_exit, eof} and checks consistency.
- D2: **Control run 1 did not detect M5.** TA5.10 used random inputs that almost never formed a passing core result. After telling the owner and getting the decision "Fix TA5.10 and re-run all", I:
  - added fixed always-passing cases (5 diag shapes × value True/False) to TA5.10;
  - re-ran all 247 tests and every control.

  Run 1 is preserved unchanged (`controls-run1/`, predeclaration v1 sha256 `3635b8cb142424b8ffb7880fb64a55f595e731a95d3495a803aeb393b4dc5291`). Run 1 matched otherwise, except for 3 baseline prediction errors in v1, corrected openly in v2 (not relabelled):
  - Rev6i TA1.11 is ERROR, not PASS (it reads the Rev3.2-only `DIAG_PUMP_READS`);
  - Rev3.1 TA1.11 is PASS (v1 had "?FAIL");
  - Rev3.1 TA5.03 is FAIL (v1 had PASS).

  Run 1 M1–M4 and M6–M9 gave the same results as run 2.
- D3: test iterations during the build, all failing logs kept:
  - run 1: test_10 sorted None;
  - run 2: the reference model was missing the session-end EOF;
  - TA5(9) was strengthened with a broken-rebuild case so that M8 is detectable.
- D4: the 20/20 flake recheck ran before the TA5.10 edit. TA1 is unchanged by that edit.
- D5, residual confounds:
  - the schedules and near-deadline cases use fake clocks and readers, not a real browser;
  - the k=0.5 outcome depends on the modelled read cost;
  - none of this addresses the D06 root cause (the browser stall at about 11 helpers), which remains unknown. Rev3.2 only improves what a future approved run would record.
- Holds unchanged: Rev6i hosted run spent (FAIL); PR #35, Q5b, 3E.2A, S0 and D06-B/C on HOLD; Option S LIVE BLOCKED; P1–P6 and all release gates retained.

**Current project checkpoint:** D06-A Rev3.2 candidate `2c76ada…` delivered offline; waiting for 08 review and 09 independent verification.
**Next authorized activity:** none for Claude on D06-A until 08/09 report. A hosted run or evidence-branch publication each needs its own owner approval.
