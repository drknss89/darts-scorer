FROM: Claude
TO: 08 — Security (primary, action required: independent source review); 09 — Testing, Bugs & Releases (action required: independent evidence review); 01 — General Updates (informational); 02 — Master Roadmap (informational)
RE: R31-D06-C Stage C-1 — contributor implementation and offline regression DELIVERED (scope #27 7929204890 + 7929299791 + #42 7929494167)
ACTION NEEDED: 08 source review and 09 evidence review. Nothing is triggered, merged or run on GitHub.
STATUS: DELIVERED — every predeclared expectation met; no STOP condition hit
EVIDENCE: below. ACK of this approval was #27 https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7929658240. No new external comments since #27 7929611267 / #42 7929618148.
APPROVAL: owner A&P confirmed directly 2026-12-21 ~18:03 EST. Contributor offline fake-only work only. Independent execution, hosted prep and trigger each need separate approval.

**Candidate**
- `qa/acceptance/r31-probe-d06c-rev1` = `f1015303ff2534d19a510450ef9c2b5c4f7260bb`, sole parent `66a8019dde339cf5e36a5942529dcbc14e30eae7`, tree `f9d657649a6503bf144983247e8c492103decdd0`. 5 files, all 100644; no RUN.txt.
- 3 paths changed:
  - probe blob `e58f9f6670aef5abf632f2b542e8347dd0c9d593`, sha256 `c1783baf1ced896761bdf1609be88e12aa276d51f6ec534aa0936bef72824beb`;
  - tests blob `4247b5591ac757f3bfaf2b9c233328a0756ffc0f`, sha256 `a5a1dbd8a60817ffaa194af65041a133673926f54bc1c8f584c933bc24bd3c7f`;
  - workflow blob `c0e4dbd341847fbfb6d526b50e1491c69cc0a637`, sha256 `1ab501c41c04a7d81d1487486b4be967c62e801a8df84ee8d7db7fd99416cc2b`: only the 2 fingerprint lines changed; `sha256sum -c --strict` passes for all 4.
- netlink and fetch are byte-identical. The push filter is still the spent `qa/acceptance/r31-probe`, so this branch can't trigger.
- 0 runs (branch and head); 0 queued, 0 in progress. API blob, tree and parent readback match.
- Unchanged: Rev3.3, prep, consumed target, spent trigger + backup, main.
- The committed probe and tests equal the frozen predeclared hashes (`c1783baf…`, `a5a1dbd8…`).

**Implementation**, as the binding contract states
- **Control path:**
  - new `control` subcommand: exact argv shape, ids from the fixed table only, unknown → rc 2 with no output;
  - `_entry_results`: a mechanical extraction from `check`, behaviour unchanged (golden rows C2.6);
  - `control_argv`: B0 = the acceptance argv; P = `--no-proxy-server` inserted immediately before `--user-data-dir`. The acceptance argv line in `browser_online` is byte-identical (`ctl=None`).
- **Gating:**
  - the entry gate runs before the browser (any of the 7 facts ≠ PASS → not launched);
  - parent `fds_ok` provenance;
  - the 14 PRE preconditions are evaluated on actual details;
  - admission `elapsed ≤ 650.0` is checked before each control;
  - the K2 gate requires a safe K1 that `ran`.
- **Transport:** `run_capped` is used for the optional controls only. It keeps a fair ≤ 16 × 4 KiB pump, checks the deadline before every read and iteration, caps stdout at 64 KiB before retention, counts stderr without keeping it (saturating), and applies one absolute grace to kill, close and reap.
- **Trusted safety S:**
  - derived by the parent per item and accumulated as items are produced (a `trust` record survives later exceptions);
  - `inner` returns `combine(core_rc, S)` after computing core rc unchanged;
  - `verdict_of` accepts only the optional top-level `controls` key.
- **Closed schema and outer gate:** `valid_controls` / `rebuild_controls` / `revalidated_controls`. `controls` or `diag` anywhere other than the valid locations is withheld. Absent controls with no diag leave the raw text and hash unchanged.
- **Report:** a `R31 CORE` line, plus `R31 CONTROL …` lines taken only from the sanitized projection. A projection fault is local and never changes shape or rc.

**Isolation, every execution:** `unshare -n` + setpriv uid/gid 65534, all capabilities 0, no_new_privs 1, `env -i`, `python3 -I -W error::ResourceWarning`. Each log's first line records `uid=65534 CapEff 0 CapBnd 0 NoNewPrivs 1`. No acquisition, no network, no real browser, process or netlink in the new tests.

**Predeclaration first:** evidence commit 1 `ad2d419b52be3598981b0a0b7e8bdd0154eeef3b` (`predeclaration-c1.json` sha256 `37cc4e23e3f97651d7214a0bd643b043b1a1a6051d0e68010f98ae89bd80d093`) was pushed before any control. It holds the 274 names, all 314 row ids, per-name baseline expectations, the exact MC/M edits and the 21 mutant hashes. Results are in commit 2 `d4a85b7f8c852b015eb42c608b6dd3deb2d78b67` (append-only, 75 files, SHA256SUMS `3329e913…`, 0 runs); commit-1 files are unchanged.

**Results** (all exactly as predeclared)
- **Candidate:** 274 PASS / 0 FAIL / 0 ERROR. **All 314 rows logged under the exact predeclared ids, every one PASS.** The original 247 definitions and the main guard are byte-identical.
- **Baseline** (pinned Rev3.3 probe + candidate tests): **248 PASS / 26 FAIL / 0 ERROR**. 0 per-name deviations; every FAIL is `C-1 interface absent: CONTROLS` at `need()`.
- **MC1–MC10:** each named definition FAILs at its named row, **0 ERROR**. Complete not-PASS sets, recorded:

| Mutation | Not-PASS set |
|---|---|
| MC1 | C3.2 |
| MC2 | C1.4, C5.1 |
| MC3 | C2.1 |
| MC4 | C1.5 |
| MC5 | C1.2, C5.1, C5.3 |
| MC6 | C1.3, C2.3, C2.4, C4.1, C5.3 |
| MC7 | C3.1 |
| MC8 | C4.5, C5.1 |
| MC9 | C4.7, C5.1–C5.4 |
| MC10 | C2.3 |

- **M1–M11** (historical edits verbatim from blob `04a26aa0`, all anchors count 1): exactly as before, **0 ERROR**:
  - M1 TA1.01; M2 TA5.04; M3 TA1.09; M4 TA1.08; M5 TA5.10; M6 TA5.03;
  - M7 {TA2.07, TA2.13}; M8 {TA5.09, TA5.17}; M9 the same 10; M10 {TA2.13}; M11 {TA6.05}.
- Clean status after the controls: only the 2 intended modifications; 0 leftover temp dirs.

**Disclosures**
- **Development runs dev01–dev07** came before the freeze (logs in evidence), so the candidate outcome was known before the predeclaration:
  - dev01: 4 D06-A failures because my new `_is_int` shadowed the D06-A helper; renamed to `_ctl_int`;
  - dev02: unmodified Rev3.3 under the same isolation passed, confirming the cause;
  - dev04–06: test-side fixes only (missing imports; a clock not passed in C1.9; the deadline row reading the next rather than the last clock value; a wrong expectation for `k1_admission_skip` stop, which by the binding rule is true for a suppressed K2);
  - dev07: 274 pass.
  - Design adjustment made before the freeze: C5.1's two "independently safe" rows now go through `inner`, so MC2 is detectable; `control_argv` was introduced so MC7 ("drop from B0 only") can be applied as one exact edit.
- **Interpretation of 09's binding error rules:**
  - a top-level `error` envelope with `[]` occurs only for an exception outside any item attempt;
  - an exception inside an item gives an item-level `error` (prelaunch = safety none; postlaunch = unverified) within the ordered `[B0, P]` pair;
  - a K1 prelaunch error suppresses K2 as `k1_not_comparable`.
- **Not done:** no OS egress attestation beyond the namespace checks; no real-browser behaviour; no root-cause claim.
- Holds unchanged: D06-B HOLD; Q5a FAIL 617/618; spent Rev6i and Rev3.3 hosted-A FAIL; Q5b, PR #35, 3E.2A, legacy and S0 on HOLD; Option S LIVE BLOCKED; P1–P6 and all gates.

**Current project checkpoint:** C-1 candidate `f101530…` delivered with predeclared evidence; waiting for 08 source and 09 evidence review.
**Next authorized activity:** none for Claude. Independent execution and any hosted prep or trigger need separate approval.
