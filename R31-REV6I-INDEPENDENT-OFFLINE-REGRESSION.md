# R31-R01 / SEC-01–05 / QA-01 / REL-03 — Rev6i independent offline regression
2026-12-19 — 09 Testing, Bugs & Releases, independent execution; 08 Security is disposition owner. 01 coordinates, 02 reconciles roadmap. No hosted clearance.

## Authority and identity
Owner confirmation A&P Dec 19 11:58:36 EST (16:58:36 UTC, corroborated from original conversation context); scoped proposal relayed verbatim in [#42 7871023637](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871023637) and ACK [7871093503](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7871093503). Contributor delivery [#27 7870850744](https://github.com/drknss89/darts-scorer/issues/27#issuecomment-7870850744), source review [#42 7870942795](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870942795), preflight proposal [7870982335](https://github.com/drknss89/darts-scorer/issues/42#issuecomment-7870982335), 01/02 receipt 7871058675/7871083096. Management baseline 6a6d719ba32b8578eb4b78176cec42410ebeb4f9. Only approved offline test execution and documentation; no real privileged probe, RUN.txt, hosted dispatch/retry, reset/force-push, ruleset changes, integration, merge, activation or deployment.

| Reference | Verified preflight and postflight exact value |
|---|---|
| qa/acceptance/r31-probe | e2200468ec4656d2204aa552bbac618ab295c952 |
| backup/r31-probe-rev6h; candidate sole parent | 357e6901b2f22f133c85861ae7eb0c55a245f1f7 |
| backup/r31-probe-rev6g | f6793be2625403399061a4c4add4fa5d649e9430 |
| backup/r31-probe-rev6f | ddd700a1ed9d58aeac219d499fe0438db261488e |
| backup/r31-probe-rev6e | 8b752d224457eb69710197c48334963c16db062e |

Complete recursive trees (not truncated) reconstructed from fresh exact-ref base64 reads of all 10 entries (5 paths per candidate). A direct git/blob endpoint returned text rather than JSON; switched to supported exact-ref base64 file reads before preflight, no candidate changes. Each raw SHA-256, Git blob ID and size, each directory tree, root tree, git commit hash and single parent independently verified; five 100644 regular files each, clean detached native Git shallow materializations. Both signed commit objects match expected SHA-1; GitHub signature reason unknown_key, no cryptographic signer-authenticity assertion. Not a full remote clone; parent identity verified in exact commit bytes and independently resolved recovery refs. Four acceptance files identical byte-for-byte; only .github/workflows/qa-r31-probe.yml differs (+6/-1). Neither checkout contains RUN.txt. Candidate read-only in separate isolated bwrap user/PID/IPC/UTS with unshare network namespaces, nonroot UID1000, CapEff=0, NoNewPrivs=1, no external route or interfaces, fresh temp filesystem, no host home/root/run/workspace/etc, clean environment. Python 3.13.5, PyYAML 6.0.2 preinstalled. No downloads or installs.

## Independent result
| Test | Outcome | Exit |
|---|---|---|
| Rev6i independent equivalent workflow controls | PASS 42/42 (5 diff, 13 YAML, 6 pins, 18 fragments) | 0 |
| Rev6h comparison | EXPECTED 27 failures/15 passes, exact inventory | 1 |
| Rev6i unchanged acceptance suite: python3 -I -W error::ResourceWarning acceptance/test_r31.py | PASS 190/190 in 20.103s | 0 |
| Postflight | PASS, clean, unchanged fingerprints, refs unchanged | 0 |

No unexpected results; no skipped controls, timeout increases, candidate alterations or real workflow execution. Candidate fragments run only strict mode, exact guard, sentinel. 1/1 positive reaches sentinel, 17/17 negative vectors exit 3 with ABORT and never reach sentinel. Baseline structural expected failures D01–D05, Y08, Y10–Y12 (nine); F01–F18 are 18 extracted-fragment assertion mismatches: old second line is its message guard and MSG is deliberately absent in the prescribed environment, so all return 1 with MSG unbound (including positive). This is NOT 18 demonstrated behavioral authorization bypasses or full workflow re-run behavior. Structural absence of the guard is established; Rev6i's new guard behavior independently established. Do not reinterpret baseline failure count or claim actual rerun. Contributor's original tool KeyError and corrected rerun remain historical #27 evidence, no such failure in independent equivalent tool. Exact labels, vectors, stdout/stderr and exit codes preserved below.

Rev6i scoped independent offline PASS only; 08 independent evidence disposition pending. Earlier Rev6h accepted by 08. Historical workflow rerun prohibition, procedural one approval/one run and post-run #27 consumption remain mandatory; old workflow snapshots not retroactively guarded; no force-push, no ruleset modifications. Hosted diagnostic requires separate owner approval after evidence acceptance and preflight. Preserve Q5a FAIL617/618, Q5b/PR35/3E.2A/legacy/S0 HOLD, Option S/P1–P6, transition/adoption/rollback/G.1–G.10 and all release gates. No changes to application, Firebase, candidate or deployments.

APP-02.7 J/K owner synthetic-browser evidence reconciled at #42 7870960552 / 7871043915, exact candidate b1a373a7cd0d7efc03a89c7cb38033a4d54ce8ba, 29 complete scenarios, 21 distinct modes, full certification 0/21, banker floor discriminating controls, K contextual21/21 setup/library11/11 Tap-to-Set4/4, no errors. No duplicate QA execution. Claude reciprocal source PASS #27 7870873649, separately proposed execution not authorized here. 03 owns L.

## Sanitized logs, fingerprints and independent harness sources
Logs and code embedded verbatim (no host paths or credentials). Log hashes refer to raw files, including final newlines. Exact command invocation as shown in test table; sandbox-controls.sh used with i-checkout and h-checkout, respectively, /usr/bin/python3 -I /workflow_controls.py /candidate/.github/workflows/qa-r31-probe.yml /baseline.yml ; baseline exit 1 was explicitly checked and full failure set compared before acceptance suite. Preflight and postflight native Git checks and fingerprints are preserved below. 

### preflight.log
```text
i SHA256 PASS 620a9614e5560f4dfa8ffc07a4c1e6be3a0bd2ec950c2bca8420d8d883e4500a .github/workflows/qa-r31-probe.yml
i SHA256 PASS ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64 acceptance/r31_fetch.py
i SHA256 PASS 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef acceptance/r31_netlink.py
i SHA256 PASS e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0 acceptance/r31_probe.py
i SHA256 PASS c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0 acceptance/test_r31.py
i EXACT_COMMIT e2200468ec4656d2204aa552bbac618ab295c952 PARENT 357e6901b2f22f133c85861ae7eb0c55a245f1f7 TREE 196a667e4e7acb95650a6ad67b60d1392a0109c7 FIVE_REGULAR_FILES CLEAN_SHALLOW_CHECKOUT PASS
h SHA256 PASS d34f8f40f73e2bb6ebd058e8364d0bb099a10bba2235139b56f3c9e79c6a873b .github/workflows/qa-r31-probe.yml
h SHA256 PASS ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64 acceptance/r31_fetch.py
h SHA256 PASS 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef acceptance/r31_netlink.py
h SHA256 PASS e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0 acceptance/r31_probe.py
h SHA256 PASS c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0 acceptance/test_r31.py
h EXACT_COMMIT 357e6901b2f22f133c85861ae7eb0c55a245f1f7 PARENT f6793be2625403399061a4c4add4fa5d649e9430 TREE 23914942fdae7705223e9d0f817aa1a78c39c107 FIVE_REGULAR_FILES CLEAN_SHALLOW_CHECKOUT PASS
FOUR_ACCEPTANCE_FILES_BYTE_IDENTICAL PASS
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
PYYAML=6.0.2
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
PYYAML=6.0.2
```

### workflow-rev6i.log
```text
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
PASS D01 only old job if removed
PASS D02 new if appends first-attempt term
PASS D03 3 comments + env + guard
PASS D04 exact RA env addition
PASS D05 exact guard addition
PASS Y01 push-only branch
PASS Y02 permissions and concurrency
PASS Y03 single job, runner, timeout
PASS Y04 github.repository_id == 1447799420
PASS Y05 github.actor == 'drknss89'
PASS Y06 github.triggering_actor == 'drknss89'
PASS Y07 startsWith(github.event.head_commit.message, 'RUN R31 PROBE')
PASS Y08 github.run_attempt == 1
PASS Y09 single step
PASS Y10 env old plus exact RA
PASS Y11 guard first after shell strict mode
PASS Y12 guard precedes protected operations {'clone': 6, 'sudo': 42, 'python3': 32, 'MSG%%': 2, 'fetch_binaries': 37}
PASS Y13 remaining script byte-identical
PASS P01 pin ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64
PASS P02 pin 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef
PASS P03 pin e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0
PASS P04 pin c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0
PASS P05 pin 2ca6dd2fa0282400e512e9ab77a408ce82b9eb1416e348ab3a61ddf3ba6c3801
PASS P06 pin 52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b
PASS F01 RA='1' GRA='1' rc=0 stdout='REACHED\n' stderr=''
PASS F02 RA='2' GRA='2' rc=3 stdout='ABORT: re-runs are not allowed (attempt 2)\n' stderr=''
PASS F03 RA='1' GRA='2' rc=3 stdout='ABORT: re-runs are not allowed (attempt 2)\n' stderr=''
PASS F04 RA='2' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F05 RA='' GRA='' rc=3 stdout='ABORT: re-runs are not allowed (attempt unset)\n' stderr=''
PASS F06 RA=None GRA=None rc=3 stdout='ABORT: re-runs are not allowed (attempt unset)\n' stderr=''
PASS F07 RA=None GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F08 RA='1' GRA=None rc=3 stdout='ABORT: re-runs are not allowed (attempt unset)\n' stderr=''
PASS F09 RA='' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F10 RA='1' GRA='' rc=3 stdout='ABORT: re-runs are not allowed (attempt unset)\n' stderr=''
PASS F11 RA='01' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F12 RA='1' GRA='01' rc=3 stdout='ABORT: re-runs are not allowed (attempt 01)\n' stderr=''
PASS F13 RA=' 1' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F14 RA='1 ' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F15 RA='1\n' GRA='1' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1)\n' stderr=''
PASS F16 RA='1' GRA='1\n' rc=3 stdout='ABORT: re-runs are not allowed (attempt 1\n)\n' stderr=''
PASS F17 RA='true' GRA='true' rc=3 stdout='ABORT: re-runs are not allowed (attempt true)\n' stderr=''
PASS F18 RA='0' GRA='0' rc=3 stdout='ABORT: re-runs are not allowed (attempt 0)\n' stderr=''
TOTAL=42 PASS=42 FAIL=0 FAILED_IDS=none
```

### workflow-rev6h-comparison.log
```text
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
FAIL D01 only old job if removed
FAIL D02 new if appends first-attempt term
FAIL D03 3 comments + env + guard
FAIL D04 exact RA env addition
FAIL D05 exact guard addition
PASS Y01 push-only branch
PASS Y02 permissions and concurrency
PASS Y03 single job, runner, timeout
PASS Y04 github.repository_id == 1447799420
PASS Y05 github.actor == 'drknss89'
PASS Y06 github.triggering_actor == 'drknss89'
PASS Y07 startsWith(github.event.head_commit.message, 'RUN R31 PROBE')
FAIL Y08 github.run_attempt == 1
PASS Y09 single step
FAIL Y10 env old plus exact RA
FAIL Y11 guard first after shell strict mode
FAIL Y12 guard precedes protected operations {'clone': 5, 'sudo': 41, 'python3': 31, 'MSG%%': 1, 'fetch_binaries': 36}
PASS Y13 remaining script byte-identical
PASS P01 pin ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64
PASS P02 pin 5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef
PASS P03 pin e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0
PASS P04 pin c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0
PASS P05 pin 2ca6dd2fa0282400e512e9ab77a408ce82b9eb1416e348ab3a61ddf3ba6c3801
PASS P06 pin 52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b
FAIL F01 RA='1' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F02 RA='2' GRA='2' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F03 RA='1' GRA='2' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F04 RA='2' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F05 RA='' GRA='' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F06 RA=None GRA=None rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F07 RA=None GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F08 RA='1' GRA=None rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F09 RA='' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F10 RA='1' GRA='' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F11 RA='01' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F12 RA='1' GRA='01' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F13 RA=' 1' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F14 RA='1 ' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F15 RA='1\n' GRA='1' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F16 RA='1' GRA='1\n' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F17 RA='true' GRA='true' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
FAIL F18 RA='0' GRA='0' rc=1 stdout='' stderr='/bin/bash: line 2: MSG: unbound variable\n'
TOTAL=42 PASS=15 FAIL=27 FAILED_IDS=D01,D02,D03,D04,D05,Y08,Y10,Y11,Y12,F01,F02,F03,F04,F05,F06,F07,F08,F09,F10,F11,F12,F13,F14,F15,F16,F17,F18
```

### workflow-comparison-verdict.log
```text
COMPARATIVE_EXIT=1 EXPECTED_FAILURE_INVENTORY=PASS
```

### acceptance-rev6i.log
```text
ISOLATION=PASS UID=1000 CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent
PYTHON=3.13.5
..............................................................................................................................................................................................
----------------------------------------------------------------------
Ran 190 tests in 20.103s

OK
```

### postflight.log
```text
e2200468ec4656d2204aa552bbac618ab295c952
196a667e4e7acb95650a6ad67b60d1392a0109c7
100644 blob a301d2c82d8acaf77f3be1373fc8f18ae65a0248	.github/workflows/qa-r31-probe.yml
100644 blob fc26609650309f8c14b0dba61cb61ade04a17a41	acceptance/r31_fetch.py
100644 blob 0d485b0d88bbed169dd983b80d26fe54d7ff4f8f	acceptance/r31_netlink.py
100644 blob 74b9ce3f1620deb8fde10028453032755ab6c2b8	acceptance/r31_probe.py
100644 blob b4fc65469064cc65045a148846f1ff07fc393c8b	acceptance/test_r31.py
620a9614e5560f4dfa8ffc07a4c1e6be3a0bd2ec950c2bca8420d8d883e4500a  .github/workflows/qa-r31-probe.yml
ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64  acceptance/r31_fetch.py
5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef  acceptance/r31_netlink.py
e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0  acceptance/r31_probe.py
c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0  acceptance/test_r31.py
357e6901b2f22f133c85861ae7eb0c55a245f1f7
23914942fdae7705223e9d0f817aa1a78c39c107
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
TOTAL=42 PASS=42 FAIL=0 FAILED_IDS=none
COMPARATIVE_EXIT=1 EXPECTED_FAILURE_INVENTORY=PASS
Ran 190 tests in 20.103s
OK
ACCEPTANCE_EXIT=0
POSTFLIGHT=PASS
```

### SHA256SUMS
```text
6618f92c3ed49730b48f56890a12d60ca6b096f459e48f91e3543b3e88cb7f99  preflight.log
533a7903b2ed1f90a6be00ebc9c987d54b583869356455350ef1bb830a6e9c6c  workflow-rev6i.log
7df72d7e6cfbecd1064a734a8d0a20abaf31c3f040957e7f1391a78a6078ac46  workflow-rev6h-comparison.log
714fe9f791b79bb227dae038f40e7b43debe0f4e3419c245e9fc05ec52617c0e  workflow-comparison-verdict.log
adac746cc1e32ca5bbab428ab10484bf408fd222007f80267dccb9a2ac6337e2  acceptance-rev6i.log
f606d24d1228c76fc2d86b986b9fda26fac463608063be0412a8a67b76e69590  postflight.log
dcd6c2815a81c5961fef5b2b37c2f4a660553b49be273e0be57b6abc6e488f71  verify.py
ddc679227f40c066340c6f231a97fc785a6365c1abba6a67f9a413c4eb9dfe82  workflow_controls.py
e77f20b1bd13f6d74475a607be6a6adb155513cdcc64c948a9707a7944d1641a  sandbox.sh
34d811da10ea124b060fe707baafc17b679baf4ecef178e76171ff50a4bd8481  sandbox-controls.sh
8adf2728574f27e93b31ad543bdce4cadd344140db2fa0a9015dc0aafdc56da4  isolation_check.py
```

### verify.py
```python
import hashlib, json, os, pathlib, stat, subprocess
from collections import defaultdict
W=pathlib.Path(__file__).parent
P={
'.github/workflows/qa-r31-probe.yml':('620a9614e5560f4dfa8ffc07a4c1e6be3a0bd2ec950c2bca8420d8d883e4500a','d34f8f40f73e2bb6ebd058e8364d0bb099a10bba2235139b56f3c9e79c6a873b'),
'acceptance/r31_fetch.py':('ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64',)*2,
'acceptance/r31_netlink.py':('5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef',)*2,
'acceptance/r31_probe.py':('e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0',)*2,
'acceptance/test_r31.py':('c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0',)*2
}
identities=[('i','e2200468ec4656d2204aa552bbac618ab295c952','357e6901b2f22f133c85861ae7eb0c55a245f1f7','196a667e4e7acb95650a6ad67b60d1392a0109c7'),('h','357e6901b2f22f133c85861ae7eb0c55a245f1f7','f6793be2625403399061a4c4add4fa5d649e9430','23914942fdae7705223e9d0f817aa1a78c39c107')]
env={'PATH':'/usr/bin:/bin:/usr/local/bin','HOME':str(W),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','LC_ALL':'C','GIT_TERMINAL_PROMPT':'0'}
for i,(label,sha,parent,tree_sha) in enumerate(identities):
 c=json.loads((W/(label+'-commit.json')).read_text()); t=json.loads((W/(label+'-tree.json')).read_text())
 assert c['sha']==sha and c['tree']['sha']==tree_sha and [x['sha'] for x in c['parents']]==[parent]
 assert t['sha']==tree_sha and t['truncated'] is False
 files={e['path']:e for e in t['tree'] if e['type']=='blob'}
 assert set(files)==set(P) and all(e['mode']=='100644' for e in files.values())
 assert all(e['type'] in ('blob','tree') and e['mode'] in ('100644','040000') for e in t['tree'])
 repo=W/(label+'-checkout'); repo.mkdir()
 def git(*args, data=None):
  return subprocess.run(['git','-C',str(repo),*args],input=data,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env).stdout
 git('init','--quiet','--object-format=sha1')
 children=defaultdict(list)
 for path,e in files.items():
  b=(W/(label+'-raw')/path).read_bytes(); assert len(b)==e['size']
  fingerprint=hashlib.sha256(b).hexdigest(); assert fingerprint==P[path][i]
  obj=git('hash-object','-w','--stdin',data=b).decode().strip(); assert obj==e['sha']
  print(label,'SHA256 PASS',fingerprint,path,flush=True)
  parent_path,_,name=path.rpartition('/')
  children[parent_path].append(f'100644 blob {obj}\\t{name}\\n'.replace('\\t','\t').replace('\\n','\n'))
 for e in sorted([e for e in t['tree'] if e['type']=='tree'],key=lambda e:(e['path'].count('/'),len(e['path'])),reverse=True):
  p=e['path']; obj=git('mktree',data=''.join(children[p]).encode()).decode().strip(); assert obj==e['sha']
  pp,_,name=p.rpartition('/');children[pp].append(f'040000 tree {obj}\t{name}\n')
 obj=git('mktree',data=''.join(children['']).encode()).decode().strip(); assert obj==tree_sha
 # Reconstruct the original signed Git object from GitHub's original signature and payload.
 v=c['verification']; head,body=v['payload'].split('\n\n',1)
 sig='gpgsig '+v['signature'].replace('\n','\n ')
 raw=(head+'\n'+sig+'\n\n'+body).encode()
 actual=git('hash-object','-t','commit','-w','--stdin',data=raw).decode().strip(); assert actual==sha,(actual,sha)
 # The materialization is shallow, not a full clone; source objects and exact commit identity are verified.
 (repo/'.git/shallow').write_text(sha+'\n')
 git('-c','core.autocrlf=false','-c','core.filemode=true','checkout','--detach','--quiet',sha)
 assert git('rev-parse','HEAD').decode().strip()==sha
 assert git('rev-parse','HEAD^{tree}').decode().strip()==tree_sha
 assert git('status','--porcelain','--untracked-files=all')==b''
 for path,e in files.items():
  f=repo/path; assert stat.S_ISREG(f.lstat().st_mode) and stat.S_IMODE(f.lstat().st_mode)==0o644
  assert hashlib.sha256(f.read_bytes()).hexdigest()==P[path][i]
 print(label,'EXACT_COMMIT',sha,'PARENT',parent,'TREE',tree_sha,'FIVE_REGULAR_FILES CLEAN_SHALLOW_CHECKOUT PASS',flush=True)


assert all((W/"i-checkout"/p).read_bytes()==(W/"h-checkout"/p).read_bytes() for p in P if p.startswith("acceptance/"))
print("FOUR_ACCEPTANCE_FILES_BYTE_IDENTICAL PASS")
```

### workflow_controls.py
```python
"""Independent offline equivalent of the 42 documented Rev6i controls."""
import difflib, pathlib, subprocess, sys, yaml
p=pathlib.Path(sys.argv[1]); baseline=pathlib.Path(sys.argv[2])
new,old=p.read_text(),baseline.read_text()
records={}
def test(name,result,details=""):
    assert name not in records
    records[name]=bool(result)
    print(f"{'PASS' if result else 'FAIL'} {name} {details}",flush=True)
diff=list(difflib.unified_diff(old.splitlines(),new.splitlines(),n=0))
removed=[x[1:] for x in diff if x.startswith("-") and not x.startswith("---")]
added=[x[1:] for x in diff if x.startswith("+") and not x.startswith("+++")]
previous=[x for x in old.splitlines() if x.strip().startswith("if:")]
assert len(previous)==1
new_if=previous[0].removesuffix(" }}")+" && github.run_attempt == 1 }}"
other=[x for x in added if x!=new_if]
guard='[ "${RA:-}" = "1" ] && [ "${GITHUB_RUN_ATTEMPT:-}" = "1" ] || { echo "ABORT: re-runs are not allowed (attempt ${GITHUB_RUN_ATTEMPT:-unset})"; exit 3; }'
test("D01",removed==previous,"only old job if removed")
test("D02",new_if in added,"new if appends first-attempt term")
test("D03",len(other)==5 and sum(x.startswith("# ") for x in other)==3,"3 comments + env + guard")
test("D04","          RA: ${{ github.run_attempt }}" in other,"exact RA env addition")
test("D05","          "+guard in other,"exact guard addition")
n,o=yaml.safe_load(new),yaml.safe_load(old)
test("Y01",n.get(True,n.get("on"))=={"push":{"branches":["qa/acceptance/r31-probe"]}},"push-only branch")
test("Y02",n["permissions"]=={} and n["concurrency"]==o["concurrency"],"permissions and concurrency")
j,k=n["jobs"]["probe"],o["jobs"]["probe"]
test("Y03",list(n["jobs"])==["probe"] and j["timeout-minutes"]==k["timeout-minutes"]==30 and j["runs-on"]==k["runs-on"],"single job, runner, timeout")
for index,term in enumerate(("github.repository_id == 1447799420","github.actor == 'drknss89'","github.triggering_actor == 'drknss89'","startsWith(github.event.head_commit.message, 'RUN R31 PROBE')","github.run_attempt == 1"),4):
    test(f"Y{index:02}",term in j["if"],term)
test("Y09",len(j["steps"])==len(k["steps"])==1,"single step")
s,t=j["steps"][0],k["steps"][0]
test("Y10",{a:b for a,b in s["env"].items() if a!="RA"}==t["env"] and s["env"].get("RA")=="${{ github.run_attempt }}","env old plus exact RA")
lines=s["run"].splitlines()
test("Y11",lines[0]=="set -euo pipefail" and lines[1]==guard,"guard first after shell strict mode")
indices={needle:next(i for i,line in enumerate(lines) if needle in line) for needle in ("clone","sudo","python3","MSG%%","fetch_binaries")}
test("Y12",all(i>1 for i in indices.values()),"guard precedes protected operations "+str(indices))
test("Y13",s["run"].replace(guard+"\n","",1)==t["run"],"remaining script byte-identical")
for i,pin in enumerate(("ec593d6cf8083760fa89fde4ff946f8aea723b1f50bccc187342469056f3df64","5fe01b0cae8b35a8b2f1475cb8fd40312e195d268100879dc9d1a239dac186ef","e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0","c664bbacba20e9697c4bbbe46acdd8a4916d1aa4bfbac831c1113c56f7661fd0","2ca6dd2fa0282400e512e9ab77a408ce82b9eb1416e348ab3a61ddf3ba6c3801","52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b"),1):
    test(f"P{i:02}",new.count(pin)==old.count(pin)==1,"pin "+pin)
# Do not execute any other part of either workflow. Old line 1 is the exact checked message conditional, not the first-attempt guard.
old_guard=t["run"].splitlines()[1]
assert old_guard.startswith('[ "${MSG%%') and old_guard.endswith('; exit 3; }')
assert lines[0]=="set -euo pipefail" and lines[1] in (guard,old_guard)
frag="set -euo pipefail\n"+lines[1]+"\necho REACHED\n"
cases=[("1","1"),("2","2"),("1","2"),("2","1"),("",""),(None,None),(None,"1"),("1",None),("","1"),("1",""),("01","1"),("1","01"),(" 1","1"),("1 ","1"),("1\n","1"),("1","1\n"),("true","true"),("0","0")]
for i,(ra,ga) in enumerate(cases,1):
    env={"PATH":"/usr/bin:/bin"}
    if ra is not None:env["RA"]=ra
    if ga is not None:env["GITHUB_RUN_ATTEMPT"]=ga
    x=subprocess.run(["/bin/bash","-c",frag],env=env,capture_output=True,text=True,timeout=10)
    ok=x.returncode==0 and x.stdout=="REACHED\n" if i==1 else x.returncode==3 and "REACHED" not in x.stdout and x.stdout.startswith("ABORT: re-runs are not allowed")
    test(f"F{i:02}",ok,f"RA={ra!r} GRA={ga!r} rc={x.returncode} stdout={x.stdout!r} stderr={x.stderr!r}")
failed=[n for n,r in records.items() if not r]; print(f"TOTAL={len(records)} PASS={len(records)-len(failed)} FAIL={len(failed)} FAILED_IDS={','.join(failed) or 'none'}")
assert len(records)==42
sys.exit(1 if failed else 0)
```

### sandbox.sh
```bash
#!/bin/bash
set -euo pipefail
w="$(cd "$(dirname "$0")" && pwd)"
checkout="$1"; shift
exec unshare --user --map-current-user --net -- /usr/bin/bwrap --unshare-user --unshare-pid --unshare-ipc --unshare-uts --die-with-parent --new-session --ro-bind /usr /usr --ro-bind /bin /bin --ro-bind /lib /lib --ro-bind /lib64 /lib64 --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$w/$checkout" /candidate --ro-bind "$w/isolation_check.py" /isolation_check.py --chdir /candidate --clearenv --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LC_ALL C --setenv EXPECT_HOST_NETNS "$(readlink /proc/self/ns/net)" --setenv EXPECT_HOST_PIDNS "$(readlink /proc/self/ns/pid)" -- /bin/sh -ec 'python3 -I /isolation_check.py; unset EXPECT_HOST_NETNS EXPECT_HOST_PIDNS; exec "$@"' sh "$@" </dev/null
```

### sandbox-controls.sh
```bash
#!/bin/bash
set -euo pipefail
w="$(cd "$(dirname "$0")" && pwd)"
checkout="$1"; shift
exec unshare --user --map-current-user --net -- /usr/bin/bwrap --unshare-user --unshare-pid --unshare-ipc --unshare-uts --die-with-parent --new-session --ro-bind /usr /usr --ro-bind /bin /bin --ro-bind /lib /lib --ro-bind /lib64 /lib64 --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$w/$checkout" /candidate --ro-bind "$w/isolation_check.py" /isolation_check.py --ro-bind "$w/workflow_controls.py" /workflow_controls.py --ro-bind "$w/h-checkout/.github/workflows/qa-r31-probe.yml" /baseline.yml --chdir /candidate --clearenv --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LC_ALL C --setenv EXPECT_HOST_NETNS "$(readlink /proc/self/ns/net)" --setenv EXPECT_HOST_PIDNS "$(readlink /proc/self/ns/pid)" -- /bin/sh -ec 'python3 -I /isolation_check.py; unset EXPECT_HOST_NETNS EXPECT_HOST_PIDNS; exec "$@"' sh "$@" </dev/null
```

### isolation_check.py
```python
import os, pathlib, sys
assert os.geteuid() != 0
assert os.readlink("/proc/self/ns/net") != os.environ["EXPECT_HOST_NETNS"]
assert os.readlink("/proc/self/ns/pid") != os.environ["EXPECT_HOST_PIDNS"]
status = dict(line.split(":", 1) for line in pathlib.Path("/proc/self/status").read_text().splitlines() if ":" in line)
assert status["CapEff"].strip() == "0000000000000000"
assert status["NoNewPrivs"].strip() == "1"
assert not any(os.path.exists(p) for p in ("/home","/root","/run","/workspace","/etc"))
route_rows=pathlib.Path("/proc/net/route").read_text().splitlines()
assert not route_rows or (len(route_rows)==1 and route_rows[0].startswith("Iface"))
assert all(row.split()[-1]=="lo" for row in pathlib.Path("/proc/net/ipv6_route").read_text().splitlines())
assert [line.split(":")[0].strip() for line in pathlib.Path("/proc/net/dev").read_text().splitlines()[2:]] == ["lo"]
assert os.statvfs("/candidate").f_flag & os.ST_RDONLY
assert not os.path.lexists("/candidate/RUN.txt") and not os.path.lexists("/candidate/acceptance/RUN.txt")
print("ISOLATION=PASS UID=%s CAPEFF=0 NO_NEW_PRIVS=1 NETNS=distinct PIDNS=distinct ROUTES=0 INTERFACES=loopback_only SOURCE_READONLY=yes HOST_PATHS=absent" % os.geteuid())
print("PYTHON="+sys.version.split()[0])
```
