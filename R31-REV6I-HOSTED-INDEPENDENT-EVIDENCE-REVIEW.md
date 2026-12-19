# R31-R01 / SEC-01–05 / QA-01 / REL-03 — Rev6i hosted diagnostic independent evidence review
Date 2026-12-19; owner 08 Security (disposition), reviewer 09 Testing, Bugs & Releases; 01 coordination; 02 oversight. Review of already executed owner-triggered hosted diagnostic, not independent execution. Management recovery baseline b6980a5a376f2739a870d201b2de04eb041da766. No additional diagnostic execution, candidate/application changes, branch resets, retry, merge or activation.

## Authority, consumption and identity
Owner approval (original conversation timestamp corroborated 2026-12-19 17:13:00 UTC / 12:13:00 EST): “A&P — Approve the previously proposed single-use Rev6i hosted diagnostic, subject to all documented preflight requirements, restrictions and acceptance criteria.” Relay [#27 7871262150](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871262150) / [#42 7871264356](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871264356); original relay lacked exact timestamp. Claude reported direct confirmation around 12:15 EST and fresh preflight HD-P01–12 [#27 7871317580](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871317580). Prior independent offline evidence accepted by 08 [#42 7871195121](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871195121). Owner submitted trigger; approval spent at submission [#27 7871394748](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871394748). Claude result [#27 7871425327](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7871425327); 08 independently accepted failure as failure [#42 7871448776](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871448776); 09 receipt ACK 7871475219.

| Evidence | Independent read-only verification |
|---|---|
| Repository | drknss89/darts-scorer |
| Reviewed parent | e2200468ec4656d2204aa552bbac618ab295c952 |
| Owner trigger | 573b5bf3adead5a60faaa913c1567292d84d99e0; only added acceptance/RUN.txt, exact parent SHA + LF, sole parent verified from REST |
| Tree | 07baf880fc0dc6f92a72e2a02f6690f8b2f248c8, six regular 100644 blobs; original five unchanged blob IDs vs complete reviewed parent tree 196a667e4e7acb95650a6ad67b60d1392a0109c7 |
| Actor | REST commit author, workflow actor and triggering_actor drknss89; event push; exact message RUN R31 PROBE ddf4f8f; RA1 log |
| Job | run 50516734285, workflow 455291346, job 155872809699, attempt 1, ubuntu-24.04, created 17:21:55Z, job completed 17:23:23Z, run updated 17:23:25Z; completed failure |
| Current head | trigger unchanged; latest run still attempt 1 failure on repeat read; no retry seen in latest ten branch runs |
| Recovery refs | rev6h 357e6901b2f22f133c85861ae7eb0c55a245f1f7; rev6g f6793be2625403399061a4c4add4fa5d649e9430; rev6f ddd700a1ed9d58aeac219d499fe0438db261488e; rev6e 8b752d224457eb69710197c48334963c16db062e, independently read |
| Job log | independently fetched via job logs endpoint, decoded UTF-8 including BOM/LF 34,870 bytes; SHA-256 efa839b3e9636609a500a17896bd264bdedc189fbff87585d887be3becbb7a35 matches contributor |
| Record | one begin/end pair and one SHA header; single JSON record exact bytes 21,232, SHA-256 036e564e6e99dc1a765b2ee1fd4a82cb8a1ec6f5e58383257beaac72f31def9a independently recomputed and matches printed header and contributor |
| Log/record source | [run/job](https://github.com/drknss89/darts-scorer/actions/runs/50516734285/job/155872809699) — raw public log retained at source, not republished; sanitized findings below |

Exact-ref raw SHA-256 and Git blob hashes independently recomputed from fresh base64 reads of all five trigger-tree files and two reviewed main (ddf4f8f25136ffce5a8b5922bf92cb500cdb2766) input pins:
```text
PASS 573b5bf3adead5a60faaa913c1567292d84d99e0 .github/workflows/qa-r31-probe.yml 620a9614e5560f4dfa8ffc07a4c1e6be3a0bd2ec950c2bca8420d8d883e4500a
PASS 573b5bf3adead5a60faaa913c1567292d84d99e0 acceptance/r31_fetch.py ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64
PASS 573b5bf3adead5a60faaa913c1567292d84d99e0 acceptance/r31_netlink.py 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef
PASS 573b5bf3adead5a60faaa913c1567292d84d99e0 acceptance/r31_probe.py e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0
PASS 573b5bf3adead5a60faaa913c1567292d84d99e0 acceptance/test_r31.py c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0
PASS ddf4f8f25136ffce5a8b5922bf92cb500cdb2766 .github/ci/fetch_binaries.py 2ca6dd2fa0282400e512e9ab77a408ce82b9eb1416e348ab3a61ddf3ba6c3801
PASS ddf4f8f25136ffce5a8b5922bf92cb500cdb2766 .github/ci-tests/targets.json 52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b
```
Initial read-only list endpoint rejected the workflow-runs query variant, recovered via supported repository runs endpoint. Combined command to transfer base64 payload exceeded shell argument limit before execution; recovered using separate chunks, verified all 7/7. Neither affected candidate or hosted evidence. No raw log secrets copied to management records; sanitized results and fingerprints below. This is evidence review, not witnessed fresh hosted setup or independent execution; full preflight was contributor-reported, with the listed identity/pins and subsequent run independently corroborated.

## Hosted result — FAIL (exit 1), evidence independently corroborated
| Observed checks | Result |
|---|---|
| Trigger gates, accepted parent/trigger, acceptance file verification | PASS reported and log verified |
| Hosted acceptance suite | 190/190 PASS, 19.800 s, printed OK |
| Reviewed download verification | PASS, recorded archive 04883e331b31448d6255fa058f0e1c7e8657c004da1f8a1c04eb28855a37ec6c; binary fingerprint recorded 696170a79640ec5b50c7518140ace06c69a49cfb295bf527d4a85e26a12b89a7; reviewed from log, binary itself not acquired/rehashed |
| Initial isolation I0 | 4/4 PASS |
| Dummy interface / I10/I10r | 6/6 PASS; created, IPv6 disabled |
| Before interface I16/I11 | 6/6 PASS |
| After interface I16/I11 | 7/7 PASS |
| Before/after browser assertions | 0/2 PASS: both FAIL |
| Outer namespace teardown | 1/1 PASS; no processes left |
| Total printed probe verdicts | 24 PASS / 2 FAIL / 0 UNVERIFIED (includes outer, not 190 acceptance tests) |
| Overall | R31 PROBE FAIL, probe exit=1, Actions step exit code 1, run conclusion failure; consistent |

## Browser record comparison
| Field | Before (loopback only, expected false) | After (dummy interface, expected true) |
|---|---|---|
| outcome | timeout | timeout |
| value | null | null |
| output bytes | 0 | 0 |
| main_exited (before execution deadline) | false | false |
| eof | false | false |
| final return code after cleanup | 0 | 0 |
| survivors/escaped | 0/0 | 0/0 |
| zombies observed before outer teardown | 11 | 22 |
| profile_removed | true | true |
| cleanup_seconds (exact) | 0.1348778500000094 | 0.13808668799998713 |
| cleanup_errors | [] | [] |
| teardown_seconds | absent | absent |

Source at exact unchanged trigger blob r31_probe.py lines 37, 67–71, 245–290, 291–327, 772–805. The 30s absolute execution budget expired before accepted main-process exit, both phases; final return code is collected after cleanup/reap (L308), not proof of timely browser completion. Browser-pass predicate requires parsed exact output, matching Boolean, timely main exit, EOF, teardown and cleanup timing; not met. Cleanup succeeded within recorded budgets; outer namespace teardown zero and no live survivors does not mean zombies were absent during execution. No browser online-state measurement, no runner qualification, no allowlist acceptance. Stderr is discarded at L252; root cause not established. Temporary HOME is already set to the fresh profile at L248 and argv sets user-data-dir; writable environment/other XDG paths, startup and namespace interactions remain hypotheses, not findings. No suggestion to relax sandbox, timings, or controls.

Prior Rev5 direct run 49704976996 job 153111259191 independently retrieved: both browser checks likewise recorded outcome timeout/value null/final exit0/no survivors/profiles removed/zombies11 and22, kernel 7.0.0-1018-aws vs current 7.0.0-1020-azure; earlier record lacks the newer bytes/main_exited/EOF fields. Same high-level symptom, not demonstrated identical underlying mechanism. Rev6i's robust reporting supplies the additional evidence. No repeat run permitted on either snapshot.

## Disposition and next activity
09 independent evidence review agrees with 08 failure disposition; no execution by09, no retry, no qualification. Owner's authorization SPENT regardless of result. 08 to propose separately scoped source-only cause assessment / bounded sanitized diagnostics design if warranted; no implementation or hosted attempt until new exact owner approval. Keep historical rerun prohibition and single-use consumption. Q5a remains FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD; Option S, P1–P6, transition/adoption/rollback/G.1–G.10 all gates unchanged. No integration, merge, activation, Firebase, application, deployment changes.

APP-02.7: Batch L owner synthetic lifecycle3/3 PASS, 10 named functional checks, no page errors/checkout changes; 29 complete-game scenarios/21 distinct modes and 0/21 full certification remain. Claude reciprocal offline exact comparison now approved #27 7871443889 / #42 7871461410: b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba vs 951e37a7b03403d58887bc6e6d93a54bbdab41ae. Claude primary executor; 09 awaits evidence for review, no duplicate execution. Retain specialist UI/statistics/QA dependencies, HP05 and all release gates. Readiness not certified; no live, physical or hosted testing authority here.
