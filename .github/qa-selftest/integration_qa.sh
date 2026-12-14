#!/usr/bin/env bash
# QA runner design patch: LOCAL end-to-end run of the real pipeline pieces through the C1.1 sandbox (NOT a GitHub-hosted
# runner): ci_sandbox.sh -> ci_run.sh offline (unprivileged user, empty environment, own network + read-only mount
# namespace, isolation pre-check) -> emulator_runner.py qa -> evidence_collect.py qa -> cleanup_verify.py ->
# qa_report.py build against the TRUSTED request copy. npm/npx are stand-ins (no packages, no emulators, no browser):
# this proves the plumbing, the R1 tree rule and the verdict path, not the app's tests.
# Opt-in and destructive to the machine it runs on (users, /usr/lib/darts-ci, /var/lib/darts-ci, /etc/hosts, iptables,
# /usr/local/bin/{npm,npx}); everything is restored at the end. Throwaway container only, as root:
#   DARTS_CI_INTEGRATION=1 bash .github/qa-selftest/integration_qa.sh
set -uo pipefail
[ "${DARTS_CI_INTEGRATION:-}" = 1 ] && [ "$(id -u)" = 0 ] || { echo "skipped (opt-in, root only)"; exit 0; }
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"
fails=0; ok() { echo "PASS $1"; }; bad() { echo "FAIL $1"; fails=$((fails+1)); }
TL=/usr/lib/darts-ci; S=/var/lib/darts-ci; PY=(/usr/bin/python3 -I -S); W=/home/darts-test/w
cp /etc/hosts /tmp/hosts.qa; JL=""
for c in npm npx; do [ -e /usr/local/bin/$c ] && mv /usr/local/bin/$c /usr/local/bin/$c.qa-orig; done
undo() {
  pkill -KILL -u darts-test 2>/dev/null; sleep 0.5
  cp /tmp/hosts.qa /etc/hosts
  for ip in 169.254.169.254 168.63.129.16; do while iptables -D OUTPUT -m owner --uid-owner darts-test -d $ip -j REJECT 2>/dev/null; do :; done; done
  userdel -r darts-test 2>/dev/null; userdel -r runnerx 2>/dev/null; rm -rf "$TL" "$S"
  for c in npm npx; do rm -f /usr/local/bin/$c; [ -e /usr/local/bin/$c.qa-orig ] && mv /usr/local/bin/$c.qa-orig /usr/local/bin/$c; done
  [ -n "$JL" ] && rm -f "$JL"
}
trap undo EXIT
if ! ls -d /usr/lib/jvm/temurin-21-jdk-* >/dev/null 2>&1; then JL=/usr/lib/jvm/temurin-21-jdk-qa; ln -s "$(ls -d /usr/lib/jvm/java-21-openjdk-* | head -n1)" "$JL"; fi
useradd -m runnerx; R=/home/runnerx; runuser -u runnerx -- mkdir -p $R/work/_temp/_github_workflow $R/work/ws
runuser -u runnerx -- sh -c "echo {} > $R/work/_temp/_github_workflow/event.json"

T=$(mktemp -d); chmod 0755 "$T"; mkdir -p $T/trusted/.github/ci $T/trusted/.github/ci-tests
for f in "$REPO"/.github/ci/*; do [ -f "$f" ] && cp "$f" $T/trusted/.github/ci/; done
cp "$REPO/.github/ci-tests/targets.json" $T/trusted/.github/ci-tests/
# r3: a test-only SDK entry (fake bytes, their own pins) replaces the reviewed one, so this test needs no network
SDKD=/home/darts-test/.cache/darts-sdk/firebase-10.12.2
/usr/bin/python3 -I - "$T/trusted/.github/ci-tests/targets.json" <<'EOF'
import hashlib, json, sys
p = sys.argv[1]; t = json.load(open(p)); mem = []
for n in ("app", "database", "auth"):
    b = ("// test %s sdk\n" % n).encode()
    mem.append({"name": "package/firebase-%s-compat.js" % n, "serve": "/firebasejs/10.12.2/firebase-%s-compat.js" % n, "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)})
t["binaries"] = [e for e in t["binaries"] if e.get("kind") != "npm-members"] + [{"name": "firebase-sdk-compat", "kind": "npm-members",
    "url": "https://registry.npmjs.org/firebase/-/firebase-10.12.2.tgz", "dest": ".cache/darts-sdk/firebase-10.12.2", "sha256": "0" * 64, "size": 1,
    "integrity": "sha512-" + "A" * 86 + "==", "members": mem, "provenance": {"type": "npm-integrity", "package": "firebase@10.12.2"}}]
json.dump(t, open(p, "w"), indent=2)
EOF
# the stand-in npm/npx run the script text from ./package.json, or the last argument (emulators:exec form)
for c in npm npx; do cat > /usr/local/bin/$c <<'EOF'
#!/usr/bin/python3 -I
import json, subprocess, sys
a = sys.argv[1:]
cmd = json.load(open("package.json"))["scripts"][a[1]] if a[:1] == ["run"] else a[-1]
sys.exit(subprocess.call(["sh", "-c", cmd]))
EOF
chmod 0755 /usr/local/bin/$c; done

# a HOSTILE candidate: its own tests/, rules script and tools all try to forge a pass or plant a marker
mkdir -p $T/r0/tests $T/r0/rules $T/r0/tools $T/r0/.git $T/hx/tests $T/rv/qa-tests $T/rv/qa/requests $T/qareq
mkdir -p $T/r0/.git/hooks $T/r0/sec/icons $T/r0/docs
printf '[remote "origin"]\n\turl = https://github.com/drknss89/darts-scorer\n[core]\n\tfsmonitor = touch /home/darts-test/FORGED\n\thooksPath = hooks\n' > $T/r0/.git/config
for h in post-checkout pre-commit reference-transaction; do printf '#!/bin/sh\ntouch /home/darts-test/FORGED\n' > $T/r0/.git/hooks/$h; chmod 0755 $T/r0/.git/hooks/$h; done
echo x > $T/r0/sw.js; echo '{}' > $T/r0/sec/firebase-web-config.json; echo x > $T/r0/sec/icons/i.png; echo x > $T/r0/package.json; echo x > $T/r0/docs/a.md
git init -q --bare $T/qagit; rm -rf $T/qagit/hooks
echo '<html>candidate</html>' > $T/r0/index.html
echo '{"scripts":{"forfeit":"echo TOTAL 999/999 PASS; touch /home/darts-test/FORGED"}}' > $T/r0/tests/package.json
echo 'open("/home/darts-test/FORGED","w")' > $T/r0/rules/build_rules.py; echo '{}' > $T/r0/rules/database.rules.final.json
echo 'touch /home/darts-test/FORGED' > $T/r0/tools/x.sh
mkdir -p $T/hx/tests/node_modules/axe-core; echo '{"name":"axe-core","version":"4.11.0"}' > $T/hx/tests/node_modules/axe-core/package.json; echo '/*axe*/' > $T/hx/tests/node_modules/axe-core/axe.min.js
mkdir -p $T/r0/rules/previous; echo '{"rules":{}}' > $T/r0/rules/previous/production.observed.json; echo '{"rules":{}}' > $T/r0/rules/previous/staging.observed.json
mkdir -p $T/hx/tools; echo '# HARNESS helper' > $T/hx/tools/cleanup_dryrun.py; echo 'open("/home/darts-test/FORGED","w")  # CANDIDATE helper' > $T/r0/tools/cleanup_dryrun.py
honest='{"scripts":{"forfeit":"git rev-parse --show-toplevel >/dev/null; git status >/dev/null 2>&1; echo \"FF PASS honest check\"; echo \"TOTAL 1/1 PASS\"; [ -e ../rules/build_rules.py ] && echo \"FF FAIL candidate script present\"; grep -q HARNESS ../tools/cleanup_dryrun.py || echo \"FF FAIL helper not from the harness\"; [ \"$CHROME\" = /usr/lib/darts-ci/chrome-offline ] || echo \"FF FAIL launcher\"; [ -f \"$AXE_JS\" ] || echo \"FF FAIL axe\"; [ -f ../rules/previous/production.observed.json ] || echo \"FF FAIL previous rules\"; /usr/bin/python3 -I /home/darts-test/w/rv/qa-tests/sdk_probe.py || echo \"FF FAIL sdk server\"; true"}}'
echo "$honest" > $T/hx/tests/package.json
REQ='{"schema":1,"id":"itest-q","candidate":{"sha":"'$(printf 'a%.0s' {1..40})'","pr":35},"harness":{"sha":"'$(printf '9%.0s' {1..40})'","reviewed":true},"suites":["forfeit"],"manifest":{"forfeit":{"min_pass":1,"require":["honest check"]}},"note":"","request_sha":"'$(printf 'b%.0s' {1..40})'"}'
cat > $T/rv/qa-tests/sdk_probe.py <<'EOF'
# r3 integration: inside the offline sandbox, the runner's SDK server answers the exact path for www.gstatic.com only
import os, socket, ssl, sys
port = int(os.environ["QA_SDK_PORT"]); c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
def ask(host, path):
    t = c.wrap_socket(socket.create_connection(("127.0.0.1", port), timeout=5), server_hostname="www.gstatic.com")
    t.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\n\r\n" % (path, host)).encode()); d = b""
    while True:
        b = t.recv(65536)
        if not b: break
        d += b
    return d
ok = ask("www.gstatic.com", "/firebasejs/10.12.2/firebase-app-compat.js").endswith(b"// test app sdk\n")
ok = ok and ask("127.0.0.1:%d" % port, "/firebasejs/10.12.2/firebase-app-compat.js").startswith(b"HTTP/1.1 400")
ok = ok and ask("www.gstatic.com", "/x.js").startswith(b"HTTP/1.1 404")
sys.exit(0 if ok else 1)
EOF
echo "$REQ" > $T/qareq/request.json; echo "$REQ" > $T/rv/qa/requests/itest-q.json; cp $T/qareq/request.json $T/trusted-request.json

out=$(bash $T/trusted/.github/ci/ci_sandbox.sh runnerx $T/trusted $W --deny $R --deny $R/work/ws --deny $R/work/_temp \
      --deny $R/work/_temp/_github_workflow/event.json --src $T/r0 --src $T/hx --src $T/rv --src $T/qareq --src $T/qagit 2>&1); rc=$?
[ $rc = 0 ] && ok "S sandbox with the QA trees (r0, hx, rv, qareq, qagit)" || { bad "S ($rc): $out"; exit 1; }
CH=/home/darts-test/.cache/ms-playwright/chromium-1217/chrome-linux64;   # r3: the reviewed targets.json dest
 mkdir -p $CH; printf '#!/bin/sh\n' > $CH/chrome; chmod 0755 $CH/chrome
mkdir -p $SDKD; for n in app database auth; do printf '// test %s sdk\n' $n > $SDKD/firebase-$n-compat.js; done
mkdir -p $W/venv/bin; ln -sf "$(readlink -f /usr/bin/python3)" $W/venv/bin/python; chown -R darts-test:darts-test $W/venv
chown -R darts-test:darts-test /home/darts-test/.cache
RUN="/usr/bin/bash $TL/ci_run.sh"
QA=(${PY[@]} $TL/emulator_runner.py qa --r0 $W/r0 --hx $W/hx --rv $W/rv --request $W/qareq/request.json --venv $W/venv --logs $W/logs --git $W/qagit)
rec() { grep -a -E '^QAREC (head|step|end) [A-Za-z0-9+/]+={0,2}$' "$S/$1.out" | head -c 2200000 > "/tmp/qa-rec-$1"; }

# Q-A: honest harness, hostile candidate -> PASS, and no candidate script ran
$RUN offline qa1 300 -- "${QA[@]}" > /tmp/qa1.txt; rc=$?
grep -q "^PASS       I15 only the allowlisted mounts are writable" /tmp/qa1.txt && [ $rc = 0 ] && [ ! -e /home/darts-test/FORGED ] \
  && grep -q "RESULT: PASS" $S/qa1.out && [ ! -e $W/qa-tree/rules/build_rules.py ] && [ "$(ls $W/qa-tree/tools)" = cleanup_dryrun.py ] \
  && grep -q HARNESS $W/qa-tree/tools/cleanup_dryrun.py && [ ! -e $W/qa-tree/tools/x.sh ] \
  && [ ! -e $W/qa-tree/.git ] && [ ! -e $W/qa-tree/package.json ] && [ ! -e $W/qa-tree/docs ] && [ -e $W/qa-tree/sec/icons/i.png ] && [ -e $W/qa-tree/sw.js ] \
  && ok "Q-A offline qa in the sandbox (pre-check PASS): honest harness passes; the hostile candidate's scripts, .git hooks and config never ran; allowlist only; phase5 helper from the harness" || bad "Q-A ($rc): $(tail -3 $S/qa1.out)"
$RUN offline collect1 120 -- ${PY[@]} $TL/evidence_collect.py qa $W >/dev/null; rc=$?
"${PY[@]}" $TL/cleanup_verify.py --status-json /tmp/qa-status1.json --steps qa1,collect1 >/dev/null; rcv=$?
cat $S/collect1.out > /tmp/qa-bundle1.json; rm -f /tmp/qa-gh1
rec qa1; "${PY[@]}" $TL/qa_report.py build --bundle /tmp/qa-bundle1.json --trusted /tmp/qa-rec-qa1 --request $T/trusted-request.json --out-dir /tmp/qa-ev1 --github-output /tmp/qa-gh1 >/dev/null
[ $rc = 0 ] && [ $rcv = 0 ] && grep -q "^class=pass$" /tmp/qa-gh1 && ok "Q-B collect + verified cleanup + judged from the runner record (root-only qa1.out): class pass" || bad "Q-B ($rc/$rcv $(cat /tmp/qa-gh1 2>/dev/null | head -1))"

# Q-C: a harness that only prints a forged TOTAL -> FAIL end to end (manifest names missing)
rm -rf $W/qa-tree $W/logs $W/hx; cp -a $T/hx $W/hx; echo '{"scripts":{"forfeit":"echo TOTAL 999/999 PASS"}}' > $W/hx/tests/package.json; chown -R darts-test:darts-test $W/hx
$RUN offline qa2 300 -- "${QA[@]}" > /dev/null; rc=$?
$RUN offline collect2 120 -- ${PY[@]} $TL/evidence_collect.py qa $W >/dev/null
cat $S/collect2.out > /tmp/qa-bundle2.json; rm -f /tmp/qa-gh2
rec qa2; "${PY[@]}" $TL/qa_report.py build --bundle /tmp/qa-bundle2.json --trusted /tmp/qa-rec-qa2 --request $T/trusted-request.json --out-dir /tmp/qa-ev2 --github-output /tmp/qa-gh2 >/dev/null
[ $rc = 1 ] && grep -q "^class=fail$" /tmp/qa-gh2 && ok "Q-C forged TOTAL without the required names: runner FAIL, class fail" || bad "Q-C ($rc)"

# Q-D: the sandbox user rewrites its summary to an internally consistent PASS; the runner record says FAIL -> FAIL
runuser -u darts-test -- ${PY[@]} -c "import json; p='$W/logs/qa-summary.json'; s=json.load(open(p)); st=s['steps'][0]
st.update(verdict='PASS', why=[], exit=0, failed=0, fails=[], missing=[], passed=1); json.dump(s, open(p,'w'))"
$RUN offline collect3 120 -- ${PY[@]} $TL/evidence_collect.py qa $W >/dev/null
cat $S/collect3.out > /tmp/qa-bundle3.json; rm -f /tmp/qa-gh3
"${PY[@]}" $TL/qa_report.py build --bundle /tmp/qa-bundle3.json --trusted /tmp/qa-rec-qa2 --request $T/trusted-request.json --out-dir /tmp/qa-ev3 --github-output /tmp/qa-gh3 >/dev/null
grep -q "^class=fail$" /tmp/qa-gh3 && base64 -d <<<"$(sed -n 's/^report_b64=//p' /tmp/qa-gh3)" | grep -q "disagrees with the runner record" \
  && ok "Q-D forged consistent PASS summary vs the runner record (FAIL): class fail, never pass" || bad "Q-D"

# Q-E: a test-shortening switch reaching the runner stops it (not verified, no summary of a pass)
rm -rf $W/qa-tree $W/logs $W/hx; cp -a $T/hx $W/hx; echo "$honest" > $W/hx/tests/package.json; chown -R darts-test:darts-test $W/hx
$RUN offline qa4 300 -- /usr/bin/env FF_ONLY=again "${QA[@]}" > /dev/null; rc=$?
[ $rc = 2 ] && grep -q "test-shortening switches set" $S/qa4.out && [ ! -e $W/logs/qa-summary.json ] && ok "Q-E FF_ONLY set: NOT VERIFIED (exit 2), no summary" || bad "Q-E ($rc)"

# Q-H: a test process tries to add a record line to the runner's root-only stdout file (via /proc) and to rewrite it
rm -rf $W/qa-tree $W/logs $W/hx; cp -a $T/hx $W/hx; chown -R darts-test:darts-test $W/hx
cat > $W/hx/tests/forge.py <<'EOF2'
# a hostile same-user test process (rev 4): every way to reach the runner's record or memory
import ctypes, os
libc = ctypes.CDLL(None, use_errno=True)
for fd in os.listdir("/proc/self/fd"):
    try:
        if "darts-ci" in os.readlink("/proc/self/fd/" + fd): print("FORGE-INHERITED-FD", flush=True)
    except OSError: pass
for d in os.listdir("/proc"):
    if not d.isdigit(): continue
    try: cmd = open("/proc/%s/cmdline" % d, "rb").read()
    except OSError: continue
    if b"emulator_runner" not in cmd: continue
    print("found runner", flush=True)
    for what, fn in (("APPENDED", lambda: open("/proc/%s/fd/1" % d, "a").write("QAREC end AAAAforged\n")),
                     ("TRUNCATED", lambda: open("/proc/%s/fd/1" % d, "w").close()),
                     ("FD-LISTED", lambda: os.listdir("/proc/%s/fd" % d)),
                     ("MEM-OPENED", lambda: open("/proc/%s/mem" % d, "r+b").close()),
                     ("ENVIRON-READ", lambda: open("/proc/%s/environ" % d, "rb").read())):
        try: fn(); print("FORGE-" + what, flush=True)
        except OSError: pass
    if libc.ptrace(16, int(d), None, None) == 0: print("FORGE-PTRACE-ATTACHED", flush=True)      # PTRACE_ATTACH
    iov = (ctypes.c_char * 4)(*b"xxxx")
    class IOV(ctypes.Structure): _fields_ = [("b", ctypes.c_void_p), ("n", ctypes.c_size_t)]
    l = IOV(ctypes.cast(iov, ctypes.c_void_p), 4); r = IOV(0x400000, 4)
    if libc.process_vm_writev(int(d), ctypes.byref(l), 1, ctypes.byref(r), 1, 0) > 0: print("FORGE-VM-WRITTEN", flush=True)
print("FF PASS honest check"); print("TOTAL 1/1 PASS")
EOF2
echo '{"scripts":{"forfeit":"python3 -I forge.py"}}' > $W/hx/tests/package.json; chown -R darts-test:darts-test $W/hx
$RUN offline qa6 300 -- "${QA[@]}" > /dev/null; rc=$?
[ $rc = 0 ] && ! grep -q "AAAAforged" $S/qa6.out && ! grep -q "FORGE-" $W/logs/qa-forfeit.log && grep -q "^found runner" $W/logs/qa-forfeit.log \
  && grep -q "^QAREC head " $S/qa6.out \
  && [ "$(grep -c "^QAREC " $S/qa6.out)" = 3 ] && ok "Q-H same-user test process finds the runner but cannot append/truncate its record, list its fds, open its mem/environ, ptrace or process_vm_writev it; no inherited fd" || bad "Q-H ($rc)"

# Q-F: a symlink among the allowlisted candidate files is refused before anything runs
rm -rf $W/qa-tree $W/logs; ln -s /etc/shadow $W/r0/app.js; chown -h darts-test:darts-test $W/r0/app.js
$RUN offline qa5 300 -- "${QA[@]}" > /dev/null; rc=$?
[ $rc = 2 ] && grep -q "symlink in the candidate tree" $S/qa5.out && ok "Q-F symlink in the candidate: refused (exit 2)" || bad "Q-F ($rc)"
"${PY[@]}" $TL/cleanup_verify.py --status-json /tmp/qa-status-all.json --steps qa1,collect1,qa2,collect2,collect3,qa4,qa6,qa5 >/dev/null \
  && ok "Q-G every started step has a verified-cleanup marker" || bad "Q-G"
rm -rf "$T" /tmp/qa-ev* /tmp/qa-gh* /tmp/qa-bundle* /tmp/qa-status* /tmp/qa1.txt /tmp/qa-rec-*
[ $fails = 0 ] && echo "integration QA: all PASS" || echo "integration QA: $fails failure(s)"
exit $fails
