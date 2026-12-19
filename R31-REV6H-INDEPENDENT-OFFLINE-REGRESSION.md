# R31 Rev6h — independent offline regression (2026-12-19)

SEC-01–05 / QA-01 / REL-03. Executor: ChatGPT, 09 — Testing, Bugs & Releases; source/evidence reviewer: 08 — Security; coordination 01; roadmap oversight 02. Repository drknss89/darts-scorer. Documentation recovery/parent 9614f83d0ffdb7eccff401fac7f89b6e6110cfae. Owner direct approval at 2026-12-19 11:17:45 EST (16:17:45 UTC), corroborated from original 08 conversation and verbatim [relay](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870417017). [09 receipt ACK](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870502069). [Claude contributor delivery](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7870281555) remains separate. [08 source/hash review](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870380932).

## Result — scoped independent offline PASS, not runner qualification

- Rev6h qa/acceptance/r31-probe 357e6901b2f22f133c85861ae7eb0c55a245f1f7, parent f6793be2625403399061a4c4add4fa5d649e9430, tree 23914942fdae7705223e9d0f817aa1a78c39c107. Rev6g parent ddd700a1ed9d58aeac219d499fe0438db261488e, tree 3d3939b724848f83b554a1b6aa897b30337ba27c. Remote backup/r31-probe-rev6g and backup/r31-probe-rev6f resolved to these exact commits before and after. GitHub recursive tree untruncated, exactly five regular 100644 files each, no RUN.txt, symlink or extra tracked file. Independently fetched exact base64 bytes, computed all ten SHA-256 fingerprints (five on each candidate), verified Git blob IDs and reconstructed exact signed commit and tree objects from GitHub Git data. Native detached **shallow** local checkouts, exact commit hashes verified, not full history clones. GitHub indicates commit signature unknown_key; signature authenticity not independently established; exact object identity verified. Candidate and recovery remote refs unchanged after execution.
- Preflight: user UID 1000, no effective capabilities, no_new_privs=1, distinct network and PID namespaces, only loopback, no IPv4 route or non-loopback IPv6 route, immutable candidate bind, no workspace/home/root/run/etc mount, clear environment, no credentials/cloud access, isolated temporary storage, Python 3.13.5. Separate bwrap PID/filesystem isolation inside unshare network namespace; only approved test entrypoint executed. A preliminary isolation command could not find awk (not accessible in restricted filesystem) and a subsequent preflight had an overly specific assumption that /proc/net/route would contain a header; examination showed it was empty with loopback only. These were **preflight tooling failures**, not candidate test attempts or regressions. Corrected only the independent preflight to accept empty or header-only/no entries and verify IPv6 loopback-only; final isolation PASS before executing either candidate. No assertion, code or timeout changes within either candidate. Complete outputs retained below.
- Rev6h: exact command python3 -I -W error::ResourceWarning acceptance/test_r31.py; 190 tests in 19.736 s, OK, exit 0, zero failures/errors/skips reported. 180 retained test definitions plus 10 new; historical contributor counts not summed. Start 16:26:29 UTC, finish 16:26:49 UTC.
- Negative control: exact unmodified Rev6h test file imported in the separate read-only Rev6g checkout; asserted raw SHA-256, imported probe/netlink paths and identity; only Rev6h_RV04A and Rev6h_RV04B classes selected (10 tests). 5 expected assertion failures (four RV04-A and one RV04-B) and 5 passes, zero errors/skips, expected unit-test exit 1, independent wrapper exit 0 confirming exact failing set. See complete tracebacks. This demonstrates targeted defect reproduction on baseline and correction on Rev6h, not an observed production false PASS.
- Postflight: both checkouts unchanged/clean, Git tree and exact fingerprints confirmed, no RUN.txt. No application/security/environment changes, privileged probe, hosted diagnostic, dispatch, retry, integration, merge, activation, Firebase or deployment.
- Limitations: offline synthetic regression only; not hosted runner verification, real browser/kernel probe, release acceptance, or authorization to dispatch/rerun. 08 evidence review pending, R31-R01 separate unresolved, fresh exact hosted diagnostic decision separately required. Preserve Q5a FAIL 617/618, Q5b/PR #35/3E.2A/legacy diagnostic holds, Option S, P1–P6, applicable transition/adoption/rollback, G.1–G.10, all security/integration/statistics/privacy/legal/device/release gates. Preserve earlier Rev6f/g/h contributor evidence and historical failures.

## Complete sanitized logs

The SHA-256 values apply to the exact captured log contents (excluding Markdown fencing). Isolation investigation shows synthetic/local namespace metadata only, no secrets or account data.

### preflight.log

SHA-256: `6374ea6eaa813a84a72c3c11f63bff408d25948032bbc78718ac2bae61952d05`

```text
h SHA256 PASS d34f8f40f73e2bb6ebd058e8364d0bb099a10bba2235139b56f3c9e79c6a873b .github/workflows/qa-r31-probe.yml
h SHA256 PASS ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64 acceptance/r31_fetch.py
h SHA256 PASS 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef acceptance/r31_netlink.py
h SHA256 PASS e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0 acceptance/r31_probe.py
h SHA256 PASS c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0 acceptance/test_r31.py
h EXACT_COMMIT 357e6901b2f22f133c85861ae7eb0c55a245f1f7 PARENT f6793be2625403399061a4c4add4fa5d649e9430 TREE 23914942fdae7705223e9d0f817aa1a78c39c107 FIVE_REGULAR_FILES CLEAN_SHALLOW_CHECKOUT PASS
g SHA256 PASS c0603de58cc496332021e9c2f36d7a322951bf5143cdb5f912dd6d706b295c77 .github/workflows/qa-r31-probe.yml
g SHA256 PASS ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64 acceptance/r31_fetch.py
g SHA256 PASS 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef acceptance/r31_netlink.py
g SHA256 PASS a917e5c603c44858b4633e8c3e50ce729e9f566de7bad813343999c76cb8a4c5 acceptance/r31_probe.py
g SHA256 PASS 00dcfc8f3162b671f4e8696a3bc34097f7f0992c144b912845f1a4fca0c47d78 acceptance/test_r31.py
g EXACT_COMMIT f6793be2625403399061a4c4add4fa5d649e9430 PARENT ddd700a1ed9d58aeac219d499fe0438db261488e TREE 3d3939b724848f83b554a1b6aa897b30337ba27c FIVE_REGULAR_FILES CLEAN_SHALLOW_CHECKOUT PASS
```

### rev6h-regression.log

SHA-256: `e30924a0f822626836bddf0313e51ba4bad75c9dff635f007ac32f14c47a6692`

```text
REV6H candidate=357e6901b2f22f133c85861ae7eb0c55a245f1f7
UTC_START=2026-12-19T16:25:50Z
/bin/sh: 5: awk: not found
REGRESSION_EXIT=1
UTC_END=2026-12-19T16:25:50Z
```

### preflight-isolation.log

SHA-256: `371bb20b1490e0ebc6102f3b402b5563ba7c41c87a52de4cf64b67b6773b1f07`

```text
Traceback (most recent call last):
  File "/isolation_check.py", line 9, in <module>
    assert len(pathlib.Path("/proc/net/route").read_text().splitlines()) == 1
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
```

### isolation-investigation.log

SHA-256: `23e352e4dbc60d8f11a784f0c028ac9a0647fea95be8a23b6bc9bc89f8160491`

```text
uid 1000
route ''
dev 'Inter-|   Receive                                                |  Transmit\n face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n    lo:       0       0    0    0    0     0          0         0        0       0    0    0    0     0       0          0\n'
ipv6_route '00000000000000000000000000000000 00 00000000000000000000000000000000 00 00000000000000000000000000000000 ffffffff 00000001 00000000 00200200       lo\n00000000000000000000000000000000 00 00000000000000000000000000000000 00 00000000000000000000000000000000 ffffffff 00000001 00000000 00200200       lo\n'
namespace net:[4026532449]
root ['candidate', 'tmp', 'dev', 'proc', 'lib64', 'lib', 'bin', 'usr']
ro True
```

### preflight-isolation-corrected.log

SHA-256: `dbe30b175d379f7c4c0b311516762f0477006090b02a670748dc2c3242d534d1`

```text
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
```

### test-definitions.log

SHA-256: `f16f88e85ba3f7612f0fa30ab6ee443c34ff4280a3479ca7e419edc522339743`

```text
TEST_DEFINITIONS Rev6g=180 Rev6h=190 RETAINED=180 NEW=10
Rev6h_RV04A.test_check_output_rejects_overflow
Rev6h_RV04A.test_finite_values_still_accepted
Rev6h_RV04A.test_overflowed_timing_cannot_pass
Rev6h_RV04A.test_record_rejects_overflow
Rev6h_RV04A.test_strict_json_rejects_overflow_top_and_nested
Rev6h_RV04B.test_fail_precedence_kept_with_unverified_counter
Rev6h_RV04B.test_out_of_contract_values_are_unverified
Rev6h_RV04B.test_positive_counts_fail
Rev6h_RV04B.test_production_counter_contract
Rev6h_RV04B.test_zero_passes
```

### rev6h-regression-execution.log

SHA-256: `1a49c5050c0a14214d0357f31ca299656b55a6f986488b21905fd0cd4d2421d4`

```text
REV6H candidate=357e6901b2f22f133c85861ae7eb0c55a245f1f7
UTC_START=2026-12-19T16:26:29Z
COMMAND=python3 -I -W error::ResourceWarning acceptance/test_r31.py
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
..............................................................................................................................................................................................
----------------------------------------------------------------------
Ran 190 tests in 19.736s

OK
REGRESSION_EXIT=0
UTC_END=2026-12-19T16:26:49Z
```

### rev6g-negative-controls.log

SHA-256: `8546090178d038e4997afd84ba9f1891d334c18be34ea708b33e04d41144d1f2`

```text
REV6G candidate=f6793be2625403399061a4c4add4fa5d649e9430 REV6H controls=357e6901b2f22f133c85861ae7eb0c55a245f1f7
UTC_START=2026-12-19T16:27:19Z
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
REV6H_CONTROLS exact unmodified file; REV6G_PROBE exact unmodified file; count=10
test_check_output_rejects_overflow (rev6h_controls.Rev6h_RV04A.test_check_output_rejects_overflow) ... FAIL
test_finite_values_still_accepted (rev6h_controls.Rev6h_RV04A.test_finite_values_still_accepted) ... ok
test_overflowed_timing_cannot_pass (rev6h_controls.Rev6h_RV04A.test_overflowed_timing_cannot_pass) ... FAIL
test_record_rejects_overflow (rev6h_controls.Rev6h_RV04A.test_record_rejects_overflow) ... FAIL
test_strict_json_rejects_overflow_top_and_nested (rev6h_controls.Rev6h_RV04A.test_strict_json_rejects_overflow_top_and_nested) ... FAIL
test_fail_precedence_kept_with_unverified_counter (rev6h_controls.Rev6h_RV04B.test_fail_precedence_kept_with_unverified_counter) ... ok
test_out_of_contract_values_are_unverified (rev6h_controls.Rev6h_RV04B.test_out_of_contract_values_are_unverified) ... FAIL
test_positive_counts_fail (rev6h_controls.Rev6h_RV04B.test_positive_counts_fail) ... ok
test_production_counter_contract (rev6h_controls.Rev6h_RV04B.test_production_counter_contract) ... ok
test_zero_passes (rev6h_controls.Rev6h_RV04B.test_zero_passes) ... ok

======================================================================
FAIL: test_check_output_rejects_overflow (rev6h_controls.Rev6h_RV04A.test_check_output_rejects_overflow)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/controls/test_r31.py", line 1243, in test_check_output_rejects_overflow
    self.assertIsNone(obj); self.assertTrue(why and why.startswith("stdout violates strict JSON"), (lit, why))
    ~~~~~~~~~~~~~~~~~^^^^^
AssertionError: {'phase': 'before', 't': inf} is not None

======================================================================
FAIL: test_overflowed_timing_cannot_pass (rev6h_controls.Rev6h_RV04A.test_overflowed_timing_cannot_pass)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/controls/test_r31.py", line 1258, in test_overflowed_timing_cannot_pass
    self.assertIsNone(v)
    ~~~~~~~~~~~~~~~~~^^^
AssertionError: inf is not None

======================================================================
FAIL: test_record_rejects_overflow (rev6h_controls.Rev6h_RV04A.test_record_rejects_overflow)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/controls/test_r31.py", line 1237, in test_record_rejects_overflow
    self.assertIsNone(rec); self.assertTrue(why and why.startswith("record violates strict JSON"), (lit, why))
    ~~~~~~~~~~~~~~~~~^^^^^
AssertionError: {'x': inf} is not None

======================================================================
FAIL: test_strict_json_rejects_overflow_top_and_nested (rev6h_controls.Rev6h_RV04A.test_strict_json_rejects_overflow_top_and_nested)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/controls/test_r31.py", line 1230, in test_strict_json_rejects_overflow_top_and_nested
    with self.assertRaises(P.StrictJSONError, msg=doc % lit): P.strict_json(doc % lit)
         ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: StrictJSONError not raised : {"a":1e400}

======================================================================
FAIL: test_out_of_contract_values_are_unverified (rev6h_controls.Rev6h_RV04B.test_out_of_contract_values_are_unverified)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/controls/test_r31.py", line 1281, in test_out_of_contract_values_are_unverified
    rc, line = self.run_td(v); self.assertEqual(rc, 2, repr(v)); self.assertTrue(line.startswith("R31 UNVERIFIED outer"), repr(v))
                               ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^
AssertionError: 0 != 2 : False

----------------------------------------------------------------------
Ran 10 tests in 0.003s

FAILED (failures=5)
CONTROLS_RUN=10 PASS=5 FAIL=5 ERROR=0 SKIP=0
EXPECTED_OUTCOME_MATCH=PASS
NEGATIVE_CONTROL_EXIT=1 EXPECTED=1
UTC_END=2026-12-19T16:27:19Z
```

### postflight.log

SHA-256: `beaa11bfa473b5d98fa4c05733ecf1e2fd1045ea96036fa6a1caf84900fa3adb`

```text
h FINAL_HEAD=357e6901b2f22f133c85861ae7eb0c55a245f1f7
h FINAL_TREE=23914942fdae7705223e9d0f817aa1a78c39c107
h FINAL_CLEAN=PASS
100644 blob 5d7f204ff6e3182c94637b14f029c33039247961	.github/workflows/qa-r31-probe.yml
100644 blob fc26609650309f8c14b0dba61cb61ade04a17a41	acceptance/r31_fetch.py
100644 blob 0d485b0d88bbed169dd983b80d26fe54d7ff4f8f	acceptance/r31_netlink.py
100644 blob 74b9ce3f1620deb8fde10028453032755ab6c2b8	acceptance/r31_probe.py
100644 blob b4fc65469064cc65045a148846f1ff07fc393c8b	acceptance/test_r31.py
d34f8f40f73e2bb6ebd058e8364d0bb099a10bba2235139b56f3c9e79c6a873b  .github/workflows/qa-r31-probe.yml
ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64  acceptance/r31_fetch.py
5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef  acceptance/r31_netlink.py
e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0  acceptance/r31_probe.py
c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0  acceptance/test_r31.py
g FINAL_HEAD=f6793be2625403399061a4c4add4fa5d649e9430
g FINAL_TREE=3d3939b724848f83b554a1b6aa897b30337ba27c
g FINAL_CLEAN=PASS
100644 blob 464bd19b6f55e6e1ec508705d1003e5f5e6ef21c	.github/workflows/qa-r31-probe.yml
100644 blob fc26609650309f8c14b0dba61cb61ade04a17a41	acceptance/r31_fetch.py
100644 blob 0d485b0d88bbed169dd983b80d26fe54d7ff4f8f	acceptance/r31_netlink.py
100644 blob 718d41d608fbe44344a2e7d66e19ed0648de361a	acceptance/r31_probe.py
100644 blob 1cc155096b30ca97d8cf5fb580dada06a4975fc5	acceptance/test_r31.py
c0603de58cc496332021e9c2f36d7a322951bf5143cdb5f912dd6d706b295c77  .github/workflows/qa-r31-probe.yml
ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64  acceptance/r31_fetch.py
5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef  acceptance/r31_netlink.py
a917e5c603c44858b4633e8c3e50ce729e9f566de7bad813343999c76cb8a4c5  acceptance/r31_probe.py
00dcfc8f3162b671f4e8696a3bc34097f7f0992c144b912845f1a4fca0c47d78  acceptance/test_r31.py
POSTFLIGHT=PASS
```
