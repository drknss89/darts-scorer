#!/usr/bin/env python3
"""Tests for scripts/sec-backup-check.sh: the read-only backup-folder check (Batch 0 / before Phase B).
Every case also proves the script changed nothing (full snapshot of the folder, hidden entries included) and made no
Firebase / network call (fake firebase, curl, gcloud and gsutil on PATH log any call)."""
import fcntl, hashlib, json, os, shutil, stat, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCRIPT = os.path.join(ROOT, "scripts", "sec-backup-check.sh")
R = []
def ok(name, cond, detail=""):
    R.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {str(detail)[:700]}"), flush=True)

RULES = '{\n  // comment\n  "rules": { ".read": false }\n}\n'
SECRET = "SECRET-MARKER-91c2"

def snapshot(root):
    out = {}
    if not os.path.lexists(root): return out
    for dp, dns, fns in os.walk(root):
        for n in [""] + dns + fns:
            p = os.path.join(dp, n) if n else dp
            st = os.lstat(p)
            h = hashlib.sha256(open(p, "rb").read()).hexdigest() if stat.S_ISREG(st.st_mode) else ""
            out[os.path.relpath(p, root)] = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), st.st_uid, st.st_size, st.st_mtime_ns, h)
    return out

def w(path, text, mode=0o600):
    open(path, "w").write(text); os.chmod(path, mode)

def healthy():
    base = tempfile.mkdtemp(prefix="bkchk-"); bk = os.path.join(base, "home", "stg-backup"); os.makedirs(bk); os.chmod(bk, 0o700)
    o = os.path.join(bk, "staging-rules-original.json"); w(o, RULES)
    w(o + ".sha256", hashlib.sha256(RULES.encode()).hexdigest() + "  staging-rules-original.json\n")
    w(os.path.join(bk, "staging-rules-20261203-180000.json"), RULES)
    w(os.path.join(bk, "staging-data-20261203-190000.json"), json.dumps({"users": {"u": {"name": SECRET}}}))
    w(os.path.join(bk, ".lock"), "")
    q = os.path.join(bk, "quarantine"); os.makedirs(q); os.chmod(q, 0o700)
    w(os.path.join(q, "staging-data-20261203-184302.json.quarantined-20261203-200000"), "")
    w(os.path.join(q, "staging-data-20261203-184325.json.quarantined-20261203-200001"), '{"users": ')
    binp = os.path.join(base, "bin"); os.makedirs(binp)
    for tool in ("firebase", "curl", "gcloud", "gsutil", "wget"):
        w(os.path.join(binp, tool), f"#!/bin/sh\necho {tool} >> {base}/calls.log\nexit 0\n", 0o755)
    return base, bk

def run(base, *args):
    env = {"PATH": os.path.join(base, "bin") + ":" + os.environ["PATH"], "HOME": os.path.join(base, "home")}
    p = subprocess.run(["bash", SCRIPT] + list(args), capture_output=True, text=True, env=env, cwd=base, timeout=60)
    return p.returncode, p.stdout + p.stderr

def run_env(E, _):
    p = subprocess.run(["bash", SCRIPT], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": os.path.join(E.base, "home")}, timeout=60)
    return p.returncode, p.stdout + p.stderr

def check(name, mutate=None, args=(), expect_ok=False, must=()):
    base, bk = healthy()
    if mutate: mutate(bk)
    before = snapshot(bk)
    rc, out = run(base, *args)
    after = snapshot(bk)
    calls = os.path.exists(os.path.join(base, "calls.log"))
    good = (rc == 0 and "BACKUPS OK" in out) if expect_ok else (rc != 0 and "STOP" in out and "BACKUPS OK" not in out)
    good = good and all(m in out for m in must) and SECRET not in out
    ok(name + " | nothing changed, no Firebase/network call", good and before == after and not calls,
       (rc, out, set(before.items()) ^ set(after.items()), calls))
    shutil.rmtree(base, ignore_errors=True)
    return out

def main():
    out = check("healthy folder: BACKUPS OK, exit 0", expect_ok=True, must=("PASS BK3 seal matches", "BK6 staging-data-20261203-184302.json quarantined", "hidden files"))
    seal = hashlib.sha256(RULES.encode()).hexdigest()
    check("--expect-seal with the recorded value: OK", args=("--expect-seal", seal), expect_ok=True, must=("equals the value recorded",))
    check("--expect-seal with a different value: STOP", args=("--expect-seal", "0" * 64), must=("differs from the recorded",))
    check("--expect-seal with a malformed value: STOP before any check", args=("--expect-seal", "abc"))
    check("seal MISSING: STOP and the seal is NOT created", lambda b: os.remove(os.path.join(b, "staging-rules-original.json.sha256")), must=("MISSING",))
    check("original edited after sealing (seal mismatch): STOP", lambda b: w(os.path.join(b, "staging-rules-original.json"), RULES.replace("false", "true")), must=("MISMATCH",))
    check("seal with two lines: STOP", lambda b: w(os.path.join(b, "staging-rules-original.json.sha256"), seal + "  staging-rules-original.json\n" + seal + "  x\n"), must=("unexpected format",))
    check("seal naming another file: STOP", lambda b: w(os.path.join(b, "staging-rules-original.json.sha256"), seal + "  other.json\n"), must=("unexpected format",))
    check("seal file mode 644: STOP", lambda b: os.chmod(os.path.join(b, "staging-rules-original.json.sha256"), 0o644))
    check("original missing: STOP", lambda b: os.remove(os.path.join(b, "staging-rules-original.json")), must=("FAIL BK2",))
    check("original mode 644: STOP", lambda b: os.chmod(os.path.join(b, "staging-rules-original.json"), 0o644), must=("FAIL BK2",))
    check("original not a rules document: STOP", lambda b: (w(os.path.join(b, "staging-rules-original.json"), '{"x":1}'),
          w(os.path.join(b, "staging-rules-original.json.sha256"), hashlib.sha256(b'{"x":1}').hexdigest() + "  staging-rules-original.json\n")), must=("FAIL BK2",))
    def link_orig(b):
        o = os.path.join(b, "staging-rules-original.json"); os.rename(o, o + ".real"); os.symlink(o + ".real", o)
    check("original is a symbolic link: STOP", link_orig)
    check("hidden .lock mode 644: STOP (hidden files are checked)", lambda b: os.chmod(os.path.join(b, ".lock"), 0o644), must=("file .lock is 644",))
    check("other hidden file mode 644: STOP", lambda b: w(os.path.join(b, ".hidden"), "x", 0o644), must=(".hidden",))
    check("quarantine folder 755: STOP", lambda b: os.chmod(os.path.join(b, "quarantine"), 0o755), must=("folder quarantine is 755",))
    check("quarantined file 644: STOP", lambda b: os.chmod(os.path.join(b, "quarantine", "staging-data-20261203-184302.json.quarantined-20261203-200000"), 0o644))
    check("backup folder 755: STOP (and not fixed)", lambda b: os.chmod(b, 0o755), must=("must be yours, 700",))
    check("symbolic link inside the folder: STOP", lambda b: os.symlink("/etc/hostname", os.path.join(b, "staging-data-20261203-210000.json")), must=("symbolic link",))
    check("leftover .partial.* temp file: STOP", lambda b: w(os.path.join(b, ".partial.Ab12Cd"), ""), must=("BK5 leftover",))
    check("leftover staging-rules-original.json.tmp: STOP", lambda b: w(os.path.join(b, "staging-rules-original.json.tmp"), RULES), must=("BK5 leftover",))
    check("failed backup still in the main folder: STOP", lambda b: w(os.path.join(b, "staging-data-20261203-184302.json"), ""), must=("still in the main folder",))
    check("a quarantined failed backup missing: STOP", lambda b: os.remove(os.path.join(b, "quarantine", "staging-data-20261203-184325.json.quarantined-20261203-200001")), must=("184325.json not found",))
    check("no quarantine folder at all: STOP", lambda b: shutil.rmtree(os.path.join(b, "quarantine")))
    check("invalid (cut-off) data backup selectable in the main folder: STOP", lambda b: w(os.path.join(b, "staging-data-20261203-220000.json"), '{"users": '), must=("not a valid data backup",))
    check("invalid rules backup in the main folder: STOP", lambda b: w(os.path.join(b, "staging-rules-20261203-220000.json"), "[1]"), must=("not a valid rules file",))
    check("unexpected file in the main folder: STOP", lambda b: w(os.path.join(b, "notes.txt"), "x"), must=("unexpected entry",))
    # lock held by a running write
    base, bk = healthy(); fd = os.open(os.path.join(bk, ".lock"), os.O_RDWR); fcntl.flock(fd, fcntl.LOCK_EX)
    before = snapshot(bk); rc, out = run(base); fcntl.flock(fd, fcntl.LOCK_UN); os.close(fd)
    ok("lock held by a running staging-rules.sh write: STOP, nothing changed", rc != 0 and "is held" in out and snapshot(bk) == before, out)
    base, bk = healthy(); shutil.rmtree(bk); rc, out = run(base)
    ok("no backup folder: STOP, and the folder is NOT created", rc != 0 and not os.path.exists(bk), out)
    # integration: a folder made by the real staging-rules.sh (fake CLI) passes; the two failed backups quarantined by the tool
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import test_staging_rules as T
    E = T.Env(); assert E.run("backup-data")[0] == 0 and E.run("backup-rules")[0] == 0
    for n in ("184302", "184325"):
        f = os.path.join(E.bk, f"staging-data-20261203-{n}.json"); open(f, "w").close(); os.chmod(f, 0o600)
    rc0, out0 = run_env(E, "x")
    ok("integration: before quarantine, the failed backups in the main folder are reported (STOP)", rc0 != 0 and "still in the main folder" in out0, out0)
    for n in ("184302", "184325"): assert E.run("quarantine", os.path.join(E.bk, f"staging-data-20261203-{n}.json"))[0] == 0
    before = snapshot(E.bk); rc, out = run_env(E, "x")
    ok("integration: folder made by staging-rules.sh (backup-data, backup-rules + seal, lock, quarantine) → BACKUPS OK, unchanged",
       rc == 0 and "BACKUPS OK" in out and snapshot(E.bk) == before and ".lock present and not held" in out, out)
    src = open(SCRIPT).read()
    ok("script source: no firebase/gcloud/curl/wget, no chmod/mv/rm/cp/mkdir/touch/redirect-to-file (read-only by construction)",
       not any(t in src for t in ("firebase ", "gcloud", "curl", "wget", "chmod", "mv ", "rm ", "cp ", "mkdir", "touch ", "seal-original", "> \"", ">\"")), "")
    print(f"TOTAL {sum(R)}/{len(R)} PASS"); sys.exit(0 if all(R) else 1)

if __name__ == "__main__":
    main()
