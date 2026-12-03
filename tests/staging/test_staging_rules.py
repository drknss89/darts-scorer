#!/usr/bin/env python3
"""Regression tests for tools/staging-rules.sh (the owner's staging backup / rules helper).

Part A (always): a fake `firebase` CLI on PATH that can succeed, fail, return 403s, malformed or partial JSON,
hang, or misreport a deploy. Checks project/instance/quota targeting, exit codes, that failures leave no file that
looks like a backup, atomic temp files, permissions, that private values are never printed, read-only comparison,
and the publish/restore guards.
Part B (`--cli`): offline checks that the installed Firebase CLI accepts every option the script passes. (The real CLI
needs Google credentials even against the emulator, so it can't be run end-to-end here.)
No real project is contacted in either part.
"""
import json, os, signal, stat, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT = os.path.join(ROOT, "tools", "staging-rules.sh")
R = []
def ok(name, cond, detail=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {str(detail)[:600]}"), flush=True)

SECRET = "SECRET-MARKER-7f3a9"           # appears only inside the fake database values: must never be printed
DATA = {"users": {"uidA": {"name": SECRET, "history": {"s1": {"x": 1}}}, "uidB": {"name": "Bob"}}, "games": {"AB12": {"meta": {"owner": "uidA"}}}}
RULES_ORIG = '{\n  // staging rules (comment kept)\n  "rules": { ".read": false, ".write": false, "games": { "$code": { ".read": "auth != null", ".write": "auth != null" } } }\n}\n'

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
st = os.environ["FAKE_STATE"]; log = open(os.path.join(st, "calls.log"), "a")
log.write(json.dumps({"argv": sys.argv[1:], "quota": os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT")}) + "\n"); log.close()
mode = open(os.path.join(st, "mode")).read().strip() if os.path.exists(os.path.join(st, "mode")) else "ok"
a = sys.argv[1:]
def opt(k): return a[a.index(k) + 1] if k in a else None
cmd = a[0]
if cmd == "login:list": print("Logged in as owner@example.com"); sys.exit(0)
if cmd == "projects:list": print("│ Darts Scorer Staging │ darts-scorer-staging │ 743665199590 │"); sys.exit(0 if mode != "projfail" else 1)
if cmd == "database:instances:list": print({"noinstance": "other-rtdb", "lookalike": "darts-scorer-staging-default-rtdb-old"}.get(mode, "│ darts-scorer-staging-default-rtdb │ us-central1 │ ACTIVE │")); sys.exit(0)
if cmd == "hosting:channel:list": print("live  https://darts-scorer-staging.web.app"); sys.exit(0)
if cmd == "database:get":
    path, out = a[1], opt("--output")
    open(out, "w").close()                       # the real CLI creates the output file before it knows the status
    if mode == "fail": print("Error: HTTP Error: 403, Permission denied", file=sys.stderr); sys.exit(1)
    if mode == "empty": sys.exit(0)
    if mode == "html": open(out, "w").write("<html>403 Forbidden</html>"); sys.exit(0)
    if mode == "partial": open(out, "w").write(open(os.path.join(st, "data.json")).read()[:25]); sys.exit(0)
    if mode == "array": open(out, "w").write("[1,2]\n"); sys.exit(0)
    if mode == "hang": open(out, "w").write('{"users":'); time.sleep(30); sys.exit(0)
    src = "rules.json" if path == "/.settings/rules" else "data.json"
    fp = os.path.join(st, "flip_at")
    if src == "rules.json" and os.path.exists(fp):
        n = int(open(os.path.join(st, "rules_reads")).read()) + 1 if os.path.exists(os.path.join(st, "rules_reads")) else 1
        open(os.path.join(st, "rules_reads"), "w").write(str(n))
        if n == int(open(fp).read()): open(os.path.join(st, "rules.json"), "w").write('{"rules": {".read": "auth != null"}}')
    if mode == "rulesbad" and src == "rules.json": open(out, "w").write('{"norules": 1}\n'); sys.exit(0)
    open(out, "w").write(open(os.path.join(st, src)).read() + "\n"); sys.exit(0)
if cmd == "deploy":
    cfg = json.load(open(opt("--config")))
    if mode == "deployfail": print("Error: deploy failed", file=sys.stderr); sys.exit(1)
    d = cfg["database"][0]
    open(os.path.join(st, "deployed.json"), "w").write(json.dumps({"instance": d["instance"], "rules": d["rules"], "project": opt("--project")}))
    if mode == "deploywrong": open(os.path.join(st, "rules.json"), "w").write('{"rules": {".read": true}}'); sys.exit(0)
    open(os.path.join(st, "rules.json"), "w").write(open(d["rules"]).read()); sys.exit(0)
print("unknown command " + cmd, file=sys.stderr); sys.exit(9)
'''

class Env:
    def __init__(self):
        self.base = tempfile.mkdtemp(prefix="stgtest-")
        self.st = os.path.join(self.base, "state"); self.bin = os.path.join(self.base, "bin"); self.bk = os.path.join(self.base, "home", "stg-backup")
        for d in (self.st, self.bin, os.path.join(self.base, "home")): os.makedirs(d)
        open(os.path.join(self.bin, "firebase"), "w").write(FAKE); os.chmod(os.path.join(self.bin, "firebase"), 0o755)
        self.set_data(DATA); self.set_rules(RULES_ORIG); self.mode("ok")
    def mode(self, m): open(os.path.join(self.st, "mode"), "w").write(m)
    def set_data(self, d): open(os.path.join(self.st, "data.json"), "w").write(json.dumps(d))
    def set_rules(self, t): open(os.path.join(self.st, "rules.json"), "w").write(t)
    def live_rules(self): return open(os.path.join(self.st, "rules.json")).read()
    def calls(self):
        p = os.path.join(self.st, "calls.log")
        return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
    def clear_calls(self):
        p = os.path.join(self.st, "calls.log")
        if os.path.exists(p): os.remove(p)
    def run(self, *args, stdin="", env=None, timeout=60):
        e = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": os.path.join(self.base, "home"), "FAKE_STATE": self.st}
        e.update(env or {})
        p = subprocess.run(["bash", SCRIPT] + list(args), input=stdin, capture_output=True, text=True, env=e, timeout=timeout, cwd=self.base)
        return p.returncode, p.stdout + p.stderr
    def files(self):
        return sorted(os.listdir(self.bk)) if os.path.isdir(self.bk) else []

def part_a():
    E = Env()
    # --- targeting and quota project
    rc, out = E.run("check")
    ok("check: confirms project + instance; quota project set to staging on every call", rc == 0 and "confirmed" in out
       and all(c["quota"] == "darts-scorer-staging" for c in E.calls()), (rc, out, E.calls()))
    E.mode("noinstance"); rc, out = E.run("check")
    ok("check: stops if the staging database instance isn't there", rc != 0 and "not found" in out, out)
    E.mode("lookalike"); rc, out = E.run("check")
    ok("check: a look-alike instance name (…-default-rtdb-old) is not accepted as the staging instance", rc != 0 and "not found" in out, out)
    E.mode("projfail"); rc, out = E.run("check")
    ok("check: a failing Firebase CLI command stops it (exit code checked)", rc != 0 and "projects:list failed" in out, out)
    E.mode("ok"); E.clear_calls()
    rc, out = E.run("backup-data", env={"GOOGLE_CLOUD_QUOTA_PROJECT": "darts-scorer-c9db4"})
    ok("a different GOOGLE_CLOUD_QUOTA_PROJECT already set: stops before any Firebase call", rc != 0 and not E.calls() and "unset" in out, out)
    for bad in ({"STG_TEST_PROJECT": "darts-scorer-c9db4", "FIREBASE_DATABASE_EMULATOR_HOST": "127.0.0.1:9000"}, {"STG_TEST_PROJECT": "demo-x"}):
        rc, out = E.run("backup-data", env=bad)
        ok(f"test override refused outside emulator demo- use ({bad.get('STG_TEST_PROJECT')})", rc != 0 and not E.calls(), out)

    # --- successful data backup
    rc, out = E.run("backup-data")
    fs = E.files(); data_files = [f for f in fs if f.startswith("staging-data-")]
    gets = [c["argv"] for c in E.calls() if c["argv"][0] == "database:get"]
    ok("backup-data: every read names --project darts-scorer-staging and --instance darts-scorer-staging-default-rtdb",
       gets and all(g[g.index("--project") + 1] == "darts-scorer-staging" and g[g.index("--instance") + 1] == "darts-scorer-staging-default-rtdb" for g in gets), gets)
    f = os.path.join(E.bk, data_files[0]) if data_files else None
    ok("backup-data: one validated file, no temp left, folder 700, file 600", rc == 0 and len(data_files) == 1 and len(fs) == 1
       and stat.S_IMODE(os.stat(E.bk).st_mode) == 0o700 and stat.S_IMODE(os.stat(f).st_mode) == 0o600, (rc, fs, out))
    ok("backup-data: the saved file is exactly the database (valid JSON)", f and json.load(open(f)) == DATA)
    ok("backup-data: output shows structure and hashes only (no values)", SECRET not in out and "uidA" not in out and "users (2)" in out and "sha256" in out, out)

    # --- failures never leave something that looks like a backup
    for m, why in (("fail", "CLI exit 1 / HTTP 403 (CLI had already created the output file)"), ("empty", "CLI exit 0 but nothing returned"),
                   ("html", "an HTML error page"), ("partial", "a cut-off download"), ("array", "a root that isn't an object")):
        before = E.files(); E.mode(m); rc, out = E.run("backup-data")
        ok(f"backup-data fails cleanly on {why}: non-zero exit, no new file", rc != 0 and E.files() == before and "Nothing was saved" in out and SECRET not in out, (rc, E.files(), out))
    E.mode("hang"); before = E.files()
    e = {"PATH": E.bin + ":" + os.environ["PATH"], "HOME": os.path.join(E.base, "home"), "FAKE_STATE": E.st}
    pr = subprocess.Popen(["bash", SCRIPT, "backup-data"], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=E.base, start_new_session=True)
    time.sleep(2); os.killpg(pr.pid, signal.SIGINT); pr.wait(15)
    ok("backup-data interrupted mid-download (Ctrl-C): the half-written temp file is removed", E.files() == before and pr.returncode != 0, (E.files(), pr.returncode))
    E.mode("ok")

    # --- backup folder must not be inside a git repository
    gitdir = os.path.join(E.base, "repo"); os.makedirs(gitdir); subprocess.run(["git", "init", "-q", gitdir], check=True)
    rc, out = E.run("backup-data", env={"STG_BACKUP_DIR": os.path.join(gitdir, "bk")})
    ok("backup folder inside a git repository is refused (backups can't be committed by accident)", rc != 0 and "git repository" in out
       and not os.path.exists(os.path.join(gitdir, "bk", "x")), out)

    # --- read-only comparison with the live database
    E.clear_calls(); rc, out = E.run("verify-data", f)
    ok("verify-data: identical backup → exit 0 'IDENTICAL'; only database:get calls (read-only)", rc == 0 and "RESULT: IDENTICAL" in out
       and all(c["argv"][0] == "database:get" for c in E.calls()) and SECRET not in out, out)
    changed = json.loads(json.dumps(DATA)); changed["users"]["uidB"]["name"] = "Bobby " + SECRET
    E.set_data(changed); rc, out = E.run("verify-data", f)
    ok("verify-data: a changed value → exit 3, names the top-level key that differs, shows no values", rc == 3 and "users: different" in out
       and "games: same" in out and SECRET not in out and "Bobby" not in out, out)
    E.set_data(DATA)
    bad = os.path.join(E.base, "bad.json"); open(bad, "w").write('{"users": ')
    rc, out = E.run("verify-data", bad)
    ok("verify-data: an invalid backup file is reported as invalid", rc != 0 and "not a valid data backup" in out, out)
    ok("no temp files left after the comparisons", not [x for x in E.files() if x.startswith(".partial")], E.files())

    # --- rules backup
    rc, out = E.run("backup-rules")
    orig = os.path.join(E.bk, "staging-rules-original.json")
    ok("backup-rules: validated (comments allowed), timestamped copy + staging-rules-original.json, both 600",
       rc == 0 and os.path.exists(orig) and open(orig).read().strip() == RULES_ORIG.strip() and stat.S_IMODE(os.stat(orig).st_mode) == 0o600, (rc, out, E.files()))
    E.mode("rulesbad"); before = E.files(); rc, out = E.run("backup-rules")
    ok("backup-rules: a response without a top-level \"rules\" object is refused, nothing saved", rc != 0 and E.files() == before, out)
    E.mode("ok")

    # --- publish guards
    E2 = Env(); E2.clear_calls()
    rc, out = E2.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish without a rules backup: refused, no deploy", rc != 0 and "backup-rules" in out and not any(c["argv"][0] == "deploy" for c in E2.calls()), out)
    E.clear_calls(); rc, out = E.run("publish", "transitional", stdin="darts-scorer-c9db4\n")
    ok("publish: wrong project id typed → cancelled, no deploy, rules unchanged", rc != 0 and "cancelled" in out
       and not any(c["argv"][0] == "deploy" for c in E.calls()) and E.live_rules() == RULES_ORIG, out)
    E.clear_calls(); rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    dep = json.load(open(os.path.join(E.st, "deployed.json")))
    trans = os.path.join(ROOT, "rules", "database.rules.transitional.json")
    ok("publish transitional: deploys only the staging project + instance with this branch's file, then reads it back and confirms",
       rc == 0 and "match database.rules.transitional.json exactly" in out and dep == {"instance": "darts-scorer-staging-default-rtdb", "rules": trans, "project": "darts-scorer-staging"}
       and E.live_rules() == open(trans).read(), (rc, out, dep))
    rc, out = E.run("publish", "final", stdin="darts-scorer-staging\n")
    ok("publish final from the transitional state (a known state) works and is confirmed", rc == 0 and "database.rules.final.json exactly" in out, out)
    E.set_rules('{"rules": {".read": true, ".write": true}}'); E.clear_calls()
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish when the live rules are unknown (changed by someone else): refused, no deploy", rc != 0 and "neither" in out
       and not any(c["argv"][0] == "deploy" for c in E.calls()), out)
    E.set_rules(RULES_ORIG); E.mode("deployfail")
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("deploy failure: non-zero exit and says how to check", rc != 0 and "deploy failed" in out and E.live_rules() == RULES_ORIG, out)
    E.mode("deploywrong"); rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("deploy 'succeeds' but different rules are live: detected on read-back, non-zero exit, restore hint", rc != 0 and "do NOT match" in out and "restore" in out, out)
    ok("…the failed post-publication check points to emergency-restore", "emergency-restore" in out, out)
    E.mode("ok")
    rc, out = E.run("backup-rules")
    ok("a later backup-rules never overwrites staging-rules-original.json", rc == 0 and open(orig).read().strip() == RULES_ORIG.strip() and "kept unchanged" in out, out)
    E.clear_calls(); rc, out = E.run("restore", "original", stdin="darts-scorer-staging\n")
    ok("restore refuses when UNKNOWN rules are live (after the failed check) and points to emergency-restore; no deploy",
       rc != 0 and "emergency-restore" in out and not any(c["argv"][0] == "deploy" for c in E.calls()), out)
    E.clear_calls(); rc, out = E.run("emergency-restore", stdin="yes\n")
    ok("emergency-restore: anything but the exact phrase cancels; no deploy", rc != 0 and "cancelled" in out and not any(c["argv"][0] == "deploy" for c in E.calls()), out)
    rc, out = E.run("emergency-restore", stdin="RESTORE ORIGINAL darts-scorer-staging\n")
    inc = [f for f in E.files() if f.startswith("incident-rules-")]
    ok("emergency-restore: snapshots the unknown live rules (600), restores the sealed original, confirms on read-back",
       rc == 0 and "exactly" in out and E.live_rules().strip() == RULES_ORIG.strip() and len(inc) == 1
       and stat.S_IMODE(os.stat(os.path.join(E.bk, inc[0])).st_mode) == 0o600, (out, inc))
    rc, out = E.run("restore", "original", stdin="darts-scorer-staging\n")
    ok("restore when the original is already live: nothing to do", rc == 0 and "already live" in out, out)
    E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    rc, out = E.run("restore", "original", stdin="darts-scorer-staging\n")
    ok("restore from transitional (a known state) puts the sealed original back and confirms it", rc == 0 and "exactly" in out and E.live_rules().strip() == RULES_ORIG.strip(), out)
    rc, out = E.run("verify-rules", orig)
    ok("verify-rules: original backup vs live after restore → IDENTICAL", rc == 0 and "IDENTICAL" in out, out)
    ok("every Firebase command in every test named the staging project (no other project ever used)",
       all(("--project" not in c["argv"]) or c["argv"][c["argv"].index("--project") + 1] == "darts-scorer-staging" for c in E.calls() + E2.calls()))

def part_c():
    """Deployment safeguards: sealed original, fresh data check, live-state checks, race re-check, lock, quarantine."""
    def deploys(E): return [c for c in E.calls() if c["argv"][0] == "deploy"]
    def prep():
        E = Env(); assert E.run("backup-data")[0] == 0 and E.run("backup-rules")[0] == 0; E.clear_calls(); return E
    trans = os.path.join(ROOT, "rules", "database.rules.transitional.json")
    # --- original rules backup must be sealed, intact, a safe file
    E = prep(); orig = os.path.join(E.bk, "staging-rules-original.json")
    ok("backup-rules seals the original (staging-rules-original.json.sha256, 600)", os.path.exists(orig + ".sha256")
       and stat.S_IMODE(os.stat(orig + ".sha256").st_mode) == 0o600)
    os.remove(orig + ".sha256")                       # = an original made by the previous script version (no seal)
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish refuses an unsealed original (made by an older version), no deploy", rc != 0 and "not sealed" in out and not deploys(E), out)
    E.set_rules('{"rules": {}}'); rc, out = E.run("seal-original")
    ok("seal-original refuses when the original is not identical to the live rules", rc != 0 and not os.path.exists(orig + ".sha256"), out)
    E.set_rules(RULES_ORIG); rc, out = E.run("seal-original")
    ok("seal-original seals it when it equals the live rules", rc == 0 and os.path.exists(orig + ".sha256"), out)
    os.remove(orig + ".sha256"); time.sleep(1.1)       # backups are named by the second; a same-second backup is refused by design
    rc, out = E.run("backup-rules")
    ok("backup-rules also seals an older unsealed original when it matches the live rules", rc == 0 and "now sealed" in out and os.path.exists(orig + ".sha256"), out)
    raw = open(orig).read(); open(orig, "w").write(raw.replace('"auth != null"', '"true"', 1))
    for cmd, inp in (("publish", "darts-scorer-staging\n"), ("restore", "darts-scorer-staging\n"), ("emergency-restore", "RESTORE ORIGINAL darts-scorer-staging\n")):
        E.clear_calls(); rc, out = E.run(*({"publish": [cmd, "transitional"], "restore": [cmd, "original"]}.get(cmd, [cmd])), stdin=inp)
        ok(f"{cmd} refuses an original edited after sealing, no deploy", rc != 0 and "changed since it was sealed" in out and not deploys(E), out)
    open(orig, "w").write(raw); os.chmod(orig, 0o644); rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish refuses an original that is not mode 600", rc != 0 and "not a safe backup file" in out and not deploys(E), out)
    os.chmod(orig, 0o600)
    os.rename(orig, orig + ".real"); os.symlink(orig + ".real", orig); rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish refuses an original that is a symbolic link", rc != 0 and "not a safe backup file" in out and not deploys(E), out)
    os.remove(orig); os.rename(orig + ".real", orig)

    # --- fresh database backup check before publication
    E = prep(); d0 = [f for f in E.files() if f.startswith("staging-data-")][0]
    changed = json.loads(json.dumps(DATA)); changed["games"]["ZZ99"] = {"x": 1}; E.set_data(changed)
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish refuses when the live database changed since the newest backup (fresh backup required), no deploy",
       rc != 0 and "has changed since" in out and not deploys(E) and SECRET not in out, out)
    time.sleep(1.1); E.run("backup-data"); E.clear_calls()
    bad1 = os.path.join(E.bk, "staging-data-29991231-000001.json"); bad2 = os.path.join(E.bk, "staging-data-29991231-000002.json")
    open(bad1, "w").close(); open(bad2, "w").write('{"users": '); os.chmod(bad1, 0o600); os.chmod(bad2, 0o600)
    os.utime(bad1, (time.time() + 5,) * 2); os.utime(bad2, (time.time() + 6,) * 2)     # newest files are the failed ones
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-c9db4\n")
    ok("publish skips failed (empty / cut-off) data backups and uses the newest valid one that is IDENTICAL to live",
       "skipping staging-data-29991231-000002.json" in out and "skipping staging-data-29991231-000001.json" in out and "RESULT: IDENTICAL" in out
       and "cancelled" in out and not deploys(E), out)
    rc, out = E.run("publish", "transitional", bad2, stdin="darts-scorer-staging\n")
    ok("publish with an explicitly named invalid data backup: refused, no deploy", rc != 0 and not deploys(E), out)
    os.chmod(os.path.join(E.bk, d0), 0o644)
    rc, out = E.run("publish", "transitional", os.path.join(E.bk, d0), stdin="darts-scorer-staging\n")
    ok("publish with a data backup that is not mode 600: refused", rc != 0 and "not a safe backup file" in out and not deploys(E), out)

    # --- quarantine (no deletion)
    for b in (bad1, bad2):
        before = open(b, "rb").read(); os.chmod(b, 0o644)
        rc, out = E.run("quarantine", b)
        q = [f for f in os.listdir(os.path.join(E.bk, "quarantine")) if f.startswith(os.path.basename(b))]
        qp = os.path.join(E.bk, "quarantine", q[0]) if q else None
        ok(f"quarantine {os.path.basename(b)}: moved (not deleted) to quarantine/, bytes unchanged, 600, folder 700",
           rc == 0 and not os.path.exists(b) and qp and open(qp, "rb").read() == before and stat.S_IMODE(os.stat(qp).st_mode) == 0o600
           and stat.S_IMODE(os.stat(os.path.join(E.bk, "quarantine")).st_mode) == 0o700 and ".quarantined-" in qp, out)
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-c9db4\n")
    ok("quarantined files are never selected (no 'skipping' any more)", "skipping" not in out and "RESULT: IDENTICAL" in out, out)
    for target, why in ((os.path.join(E.bk, "staging-rules-original.json"), "the original"), (os.path.join(E.base, "elsewhere.json"), "a file outside the backup folder")):
        if not os.path.exists(target): open(target, "w").write("{}")
        rc, out = E.run("quarantine", target)
        ok(f"quarantine refuses {why}", rc != 0 and os.path.exists(target), out)

    # --- live-state checks and the race re-check
    E = prep()
    E.run("publish", "transitional", stdin="darts-scorer-staging\n"); E.clear_calls()
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("publish when that rule set is already live: nothing to do, no deploy", rc == 0 and "already live" in out and not deploys(E), out)
    open(os.path.join(E.st, "flip_at"), "w").write("2")
    rc, out = E.run("publish", "final", stdin="darts-scorer-staging\n")
    ok("live rules changed by someone else while you typed the confirmation: caught by the re-check, no deploy",
       rc != 0 and "changed while you were confirming" in out and not deploys(E), out)
    os.remove(os.path.join(E.st, "flip_at")); os.remove(os.path.join(E.st, "rules_reads"))
    rc, out = E.run("status")
    ok("status reports UNKNOWN live rules and the emergency command", rc == 0 and "UNKNOWN" in out and "emergency-restore" in out, out)
    rc, out = E.run("emergency-restore", stdin="RESTORE ORIGINAL darts-scorer-staging\n")
    rc2, out2 = E.run("status")
    ok("emergency-restore from that state works; status then says original", rc == 0 and "Live rules on darts-scorer-staging/darts-scorer-staging-default-rtdb: original" in out2, (out, out2))
    E.mode("deploywrong"); E.run("publish", "transitional", stdin="darts-scorer-staging\n"); E.mode("ok")
    rc, out = E.run("emergency-restore", stdin="RESTORE ORIGINAL darts-scorer-staging\n")
    ok("emergency-restore after a failed post-publication check returns to the original", rc == 0 and E.live_rules().strip() == RULES_ORIG.strip(), out)

    # --- one write at a time
    import fcntl
    fd = os.open(os.path.join(E.bk, ".lock"), os.O_RDWR | os.O_CREAT, 0o600); fcntl.flock(fd, fcntl.LOCK_EX); E.clear_calls()
    rc, out = E.run("publish", "transitional", stdin="darts-scorer-staging\n")
    ok("a second concurrent write is refused (lock), no Firebase calls", rc != 0 and "another staging-rules.sh write is running" in out and not E.calls(), out)
    fcntl.flock(fd, fcntl.LOCK_UN); os.close(fd)
    ok("no temp files left in any test backup folder", not [f for f in E.files() if f.startswith(".partial")], E.files())

def part_b():
    """The real Firebase CLI needs Google credentials even for the emulator, so it can't run offline. Instead, check
    the installed CLI (same major version as Cloud Shell's) accepts every option the script passes, offline."""
    fb = os.path.join(ROOT, "tests", "node_modules", ".bin", "firebase")
    h = lambda *a: subprocess.run([fb] + list(a) + ["--help"], capture_output=True, text=True, timeout=120).stdout
    ver = subprocess.run([fb, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    g, d, top = h("database:get"), h("deploy"), subprocess.run([fb, "--help"], capture_output=True, text=True, timeout=60).stdout
    il = h("database:instances:list"); cl = h("hosting:channel:list")
    ok(f"firebase-tools {ver}: database:get accepts --output and --instance", "--output" in g and "--instance" in g, g[:400])
    ok("firebase-tools: deploy accepts --only; global --project, --config and --non-interactive exist",
       "--only" in d and all(x in top for x in ("--project", "--config", "--non-interactive")), top[:400])
    ok("firebase-tools: database:instances:list and hosting:channel:list exist", "instances" in il.lower() and "channel" in cl.lower(), (il[:200], cl[:200]))
    cd = h("hosting:channel:deploy")
    ok("firebase-tools: hosting:channel:list accepts --site; global --json exists; hosting:channel:deploy accepts --expires (preview-url.sh / deploy-preview.sh)",
       "--site" in cl and "--json" in top and "--expires" in cd, (cl[:300], cd[:300]))
    src = open(os.path.join(os.path.dirname(os.path.realpath(fb)), "..", "commands", "database-get.js")).read()
    ok("firebase-tools: database:get opens the --output file before checking the HTTP status (the failure the script guards against)",
       src.index("createWriteStream(options.output)") < src.index("res.status >= 400"))

def snapshot(root):
    """Every entry under root (hidden ones included): type, mode, owner, size, mtime_ns, content hash; plus root itself."""
    import hashlib
    out = {}
    for dp, dns, fns in os.walk(root):
        for n in [""] + dns + fns:
            pth = os.path.join(dp, n) if n else dp
            st = os.lstat(pth)
            h = hashlib.sha256(open(pth, "rb").read()).hexdigest() if stat.S_ISREG(st.st_mode) else ""
            out[os.path.relpath(pth, root)] = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), st.st_uid, st.st_size, st.st_mtime_ns, h)
    return out

def part_d():
    """Normal Phase B rollback (final -> transitional) vs emergency restore (-> original); pinned rules checksums;
    read-only commands leave ~/stg-backup untouched."""
    import hashlib, shutil
    def deploys(E): return [c for c in E.calls() if c["argv"][0] == "deploy"]
    def prep():
        E = Env(); assert E.run("backup-data")[0] == 0 and E.run("backup-rules")[0] == 0; E.clear_calls(); return E
    trans = os.path.join(ROOT, "rules", "database.rules.transitional.json"); fin = os.path.join(ROOT, "rules", "database.rules.final.json")
    pins = dict(l.split()[::-1] for l in open(os.path.join(ROOT, "release", "rules-content.sha256")) if l.strip())
    ok("release/rules-content.sha256 pins transitional 90707bf9d0094906… and final f10c7e3af41fd824…",
       pins.get("transitional", "").startswith("90707bf9d0094906") and pins.get("final", "").startswith("f10c7e3af41fd824") and len(pins) == 2, pins)

    E = prep(); P = "darts-scorer-staging\n"
    rc, out = E.run("rollback", stdin=P)
    ok("rollback while the ORIGINAL rules are live: refused (no Phase B to roll back), no deploy", rc != 0 and "no Phase B to roll back" in out and not deploys(E), out)
    assert E.run("publish", "transitional", stdin=P)[0] == 0; E.clear_calls()
    rc, out = E.run("rollback", stdin=P)
    ok("rollback while transitional is live: nothing to do, no deploy", rc == 0 and "already live" in out and not deploys(E), out)
    assert E.run("publish", "final", stdin=P)[0] == 0; E.clear_calls()
    rc, out = E.run("status")
    ok("status with final live: says final and names the normal rollback command", rc == 0 and "rules-rtdb: final" in out.replace("darts-scorer-staging-default-", "rules-") and "staging-rules.sh rollback" in out, out)
    rc, out = E.run("publish", "transitional", stdin=P)
    ok("publish transitional while final is live: refused, points to rollback (one normal path), no deploy", rc != 0 and "staging-rules.sh rollback" in out and not deploys(E), out)
    E.clear_calls(); rc, out = E.run("restore", stdin=P)
    ok("restore without the word 'original': usage only, no Firebase call (can't be mistaken for the rollback)", rc != 0 and "rollback" in out and not E.calls(), out)
    rc, out = E.run("rollback", stdin="darts-scorer-c9db4\n")
    ok("rollback: wrong project id typed: cancelled, final still live, no deploy", rc != 0 and "cancelled" in out and not deploys(E) and E.live_rules() == open(fin).read(), out)
    changed = json.loads(json.dumps(DATA)); changed["games"]["RB01"] = {"x": 1}; E.set_data(changed)
    rc, out = E.run("rollback", stdin=P)
    ok("rollback needs a data backup IDENTICAL to the live database now (as publish), no deploy", rc != 0 and "has changed since" in out and not deploys(E), out)
    time.sleep(1.1); assert E.run("backup-data")[0] == 0; E.clear_calls()
    open(os.path.join(E.st, "flip_at"), "w").write("2")
    rc, out = E.run("rollback", stdin=P)
    ok("rollback: live rules changed during the confirmation: caught by the re-check, no deploy", rc != 0 and "changed while you were confirming" in out and not deploys(E), out)
    os.remove(os.path.join(E.st, "flip_at")); os.remove(os.path.join(E.st, "rules_reads"))
    rc, out = E.run("rollback", stdin=P)
    ok("rollback with UNKNOWN rules live: refused, points to emergency-restore, no deploy", rc != 0 and "emergency-restore" in out and not deploys(E), out)
    E.set_rules(open(fin).read()); E.mode("deploywrong"); rc, out = E.run("rollback", stdin=P); E.mode("ok")
    ok("rollback whose read-back does not match: non-zero, 'do NOT match', emergency hint", rc != 0 and "do NOT match" in out and "emergency-restore" in out, out)
    E.set_rules(open(fin).read()); E.mode("deployfail"); rc, out = E.run("rollback", stdin=P); E.mode("ok")
    ok("rollback deploy failure: non-zero, reports the live state (still final)", rc != 0 and "live rules are now: final" in out, out)
    E.clear_calls(); rc, out = E.run("rollback", stdin=P)
    dep = json.load(open(os.path.join(E.st, "deployed.json")))
    ok("rollback final -> transitional: deploys this branch's transitional file to the staging project + instance only",
       rc == 0 and dep == {"instance": "darts-scorer-staging-default-rtdb", "rules": trans, "project": "darts-scorer-staging"}, (out, dep))
    ok("rollback: read back equals the pinned transitional checksum and the output prints the full checksum",
       "match database.rules.transitional.json exactly" in out and pins["transitional"] in out and E.live_rules() == open(trans).read(), out)
    rc, out = E.run("status")
    ok("after rollback, status = transitional (the intended post-Phase-B state), not original", rc == 0 and out.count(": transitional") >= 1 and ": original" not in out, out)
    rc2, out2 = E.run("verify-rules", os.path.join(E.bk, "staging-rules-original.json"))
    ok("after rollback the original rules are NOT live (verify-rules original → DIFFERENT)", rc2 == 3 and "DIFFERENT" in out2, out2)
    ok("rollback: every Firebase call named the staging project; quota project staging on every call",
       all(c["quota"] == "darts-scorer-staging" and (("--project" not in c["argv"]) or c["argv"][c["argv"].index("--project") + 1] == "darts-scorer-staging") for c in E.calls()))
    # the emergency path stays separate: from final it goes to the ORIGINAL
    E.run("publish", "final", stdin=P); E.clear_calls()
    rc, out = E.run("emergency-restore", stdin="RESTORE ORIGINAL darts-scorer-staging\n")
    ok("emergency-restore (separate, emergency only) from final goes to the ORIGINAL rules", rc == 0 and E.live_rules().strip() == RULES_ORIG.strip(), out)
    rc, out = E.run("rollback", stdin=P)
    ok("…and rollback after that refuses (original live)", rc != 0 and "no Phase B" in out, out)

    # pinned checksums: a changed rules file in the checkout is refused everywhere
    T = tempfile.mkdtemp(prefix="stgpin-")
    for d in ("tools", "rules", "release"): shutil.copytree(os.path.join(ROOT, d), os.path.join(T, d))
    tt = os.path.join(T, "rules", "database.rules.transitional.json")
    js = json.load(open(tt)); js["rules"][".read"] = True; open(tt, "w").write(json.dumps(js))
    E = prep(); E.run("publish", "final", stdin=P)
    for cmd in (["rollback"], ["status"], ["publish", "transitional"]):
        E.clear_calls(); e = {"PATH": E.bin + ":" + os.environ["PATH"], "HOME": os.path.join(E.base, "home"), "FAKE_STATE": E.st}
        p = subprocess.run(["bash", os.path.join(T, "tools", "staging-rules.sh")] + cmd, input=P, capture_output=True, text=True, env=e, cwd=E.base, timeout=60)
        o = p.stdout + p.stderr
        ok(f"{' '.join(cmd)} with a transitional rules file that differs from its pinned checksum: refused, no deploy",
           p.returncode != 0 and "pinned checksum" in o and not deploys(E), o)

    # read-only commands never touch ~/stg-backup
    E = prep(); d0 = sorted(f for f in E.files() if f.startswith("staging-data-"))[0]
    os.makedirs(os.path.join(E.bk, "quarantine"), mode=0o700)
    open(os.path.join(E.bk, ".lock"), "w").close(); os.chmod(os.path.join(E.bk, ".lock"), 0o600)
    before = snapshot(E.bk); time.sleep(0.05)
    for cmd in (["status"], ["verify-rules", os.path.join(E.bk, "staging-rules-original.json")], ["verify-data", os.path.join(E.bk, d0)]):
        rc, out = E.run(*cmd)
        ok(f"{cmd[0]} is read-only: ~/stg-backup unchanged (names, modes, sizes, mtimes, contents, hidden files)", rc == 0 and snapshot(E.bk) == before, (out, set(snapshot(E.bk).items()) ^ set(before.items())))
    os.chmod(E.bk, 0o755); rc, out = E.run("status")
    ok("status with ~/stg-backup at 755: refused and NOT silently fixed (mode stays 755)", rc != 0 and "mode 700" in out and stat.S_IMODE(os.stat(E.bk).st_mode) == 0o755, out)
    os.chmod(E.bk, 0o700)
    E3 = Env(); rc, out = E3.run("status")
    ok("status with no ~/stg-backup at all: works and does not create the folder", rc == 0 and not os.path.exists(E3.bk), out)

if __name__ == "__main__":
    part_a(); part_c(); part_d()
    if "--cli" in sys.argv: part_b()
    print(f"TOTAL {sum(R)}/{len(R)} PASS"); sys.exit(0 if all(R) else 1)
