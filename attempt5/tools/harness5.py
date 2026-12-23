"""D06-C C-1 Rev2.2 attempt-5 harness. Executes the ONE predeclared 32-step sequence (attempt-local, bound by the
attempt-5 predeclaration). Before invocation 1 it verifies, from the actual files and git objects: the attempt-5 freeze identity
(HEAD = the given commit, sole parent = the attempt-4 result commit), every attempt-5 tool against the committed bytes and
the attempt-5 predeclaration, the original predeclaration hash, every attempt-5 expected/mutant file, the pinned probe, and the
candidate commit, tree, five files and two pins (candidate binding from the attempt-5 predeclaration). After EACH invocation it compares everything with the frozen record
and stops at the first difference (exit 1; no next invocation, no repair, rerun or reclassification). Writes ONLY
under attempt5/ (runs/, summary.json, harness.log) and refuses to start if any of those already exist.
usage: python3 -I harness3.py <attempt5-freeze-commit>"""
import sys, os, json, hashlib, shutil, subprocess, tempfile, glob, time

TOOLS = os.path.dirname(os.path.abspath(__file__)); A2 = os.path.dirname(TOOLS); ROOT = os.path.dirname(A2)


def sha(b): return hashlib.sha256(b).hexdigest()


def fsha(p):
    with open(p, "rb") as f: return sha(f.read())


def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


def dump(o, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1, sort_keys=True)


def git(repo, *a): return subprocess.run(["git", "-C", repo] + list(a), capture_output=True, check=True).stdout


def tree(d):
    out = {}
    for root, dirs, files in os.walk(d):
        for x in dirs: out[os.path.relpath(os.path.join(root, x), d)] = "dir"
        for x in files: out[os.path.relpath(os.path.join(root, x), d)] = fsha(os.path.join(root, x))
    return out


def repo_state(repo):
    return git(repo, "rev-parse", "HEAD").decode().strip(), git(repo, "status", "--porcelain", "--ignored", "--untracked-files=all").decode()


def leftovers(): return sorted(glob.glob("/tmp/c2-scratch-*") + glob.glob("/tmp/c2-snap-*"))


def main(freeze):
    outs = [os.path.join(A2, x) for x in ("runs", "summary.json", "harness.log")]
    if any(os.path.exists(x) for x in outs): print("REFUSED: attempt-5 outputs already exist"); return 2
    os.makedirs(os.path.join(A2, "runs")); summary = {"attempt": 5, "freeze": freeze, "runs": []}
    logf = open(os.path.join(A2, "harness.log"), "a", encoding="utf-8")

    def log(m): print(m); logf.write(m + "\n"); logf.flush()

    def stop(name, why, extra=None):
        summary["stop"] = {"invocation": name, "reason": why, "detail": extra}
        dump(summary, os.path.join(A2, "summary.json")); log("STOP at %s: %s" % (name, why)); logf.close(); sys.exit(1)

    pd2p = os.path.join(A2, "predeclaration-attempt5.json"); pd2 = load(pd2p); pd = load(os.path.join(ROOT, pd2["original"]["file"]))
    repo = pd["candidate"]["workdir"]; src = os.path.join(repo, "acceptance")
    # ---- freeze identity: the evidence worktree is exactly the attempt-5 freeze, clean apart from our outputs
    head = git(ROOT, "rev-parse", "HEAD").decode().strip()
    parents = git(ROOT, "rev-list", "--parents", "-n", "1", freeze).decode().split()[1:]
    if head != freeze or parents != [pd2["parent_stop_commit"]]: stop("<start>", "freeze identity", [head, parents])
    st = [l for l in git(ROOT, "status", "--porcelain", "--ignored", "--untracked-files=all").decode().splitlines()
          if not l[3:].startswith("attempt5/runs/") and l[3:] not in ("attempt5/summary.json", "attempt5/harness.log")]
    if st: stop("<start>", "evidence worktree not clean", st)
    if fsha(pd2p) != sha(git(ROOT, "show", "%s:attempt5/predeclaration-attempt5.json" % freeze)): stop("<start>", "attempt-5 predeclaration differs from the freeze")
    for f, h in pd2["tools"].items():
        b = git(ROOT, "show", "%s:attempt5/tools/%s" % (freeze, f))
        if fsha(os.path.join(TOOLS, f)) != h or sha(b) != h: stop("<start>", "tool identity", f)
    # ---- original bindings (actual files)
    if fsha(os.path.join(ROOT, pd2["original"]["file"])) != pd2["original"]["sha256"]: stop("<start>", "original predeclaration hash")
    for n, h in pd2["expected_sha256"].items():
        if fsha(os.path.join(A2, "expected", n + ".json")) != h: stop("<start>", "expected file hash", n)
    for n, m in pd2["mutants"].items():
        if fsha(os.path.join(A2, "mutants", n + ".py")) != m["sha256"]: stop("<start>", "mutant hash", n)
    if fsha(os.path.join(ROOT, "pinned-rev33-r31_probe.py")) != pd2["sequence"][1]["probe_sha256"]: stop("<start>", "pinned probe hash")
    if [s["name"] for s in pd2["sequence"]] != pd2["sequence_names"] or len(pd2["sequence"]) != 32: stop("<start>", "sequence differs")
    c = pd2["candidate"]
    if git(repo, "rev-parse", "HEAD^{tree}").decode().strip() != c["tree"] or fsha(os.path.join(repo, ".github/workflows/qa-r31-probe.yml")) != c["workflow_sha256"]:
        stop("<start>", "candidate tree/workflow")
    for step in pd2["sequence"]:
        name = step["name"]; out = os.path.join(A2, "runs", name); t0 = time.time()
        if os.path.exists(out): stop(name, "output directory already exists")
        clean = {"pre": {}, "post": {}}
        h_, s_ = repo_state(repo); clean["pre"] = {"repo_head": h_, "repo_status": s_, "tmp_leftovers": leftovers()}
        if h_ != pd2["candidate"]["commit"] or s_ != "": stop(name, "repo not clean at frozen candidate before run", clean)
        if clean["pre"]["tmp_leftovers"]: stop(name, "scratch/snapshot leftovers before run", clean)
        for f, h in pd2["candidate"]["files"].items():
            if fsha(os.path.join(src, f)) != h: stop(name, "candidate file hash changed", f)
        snap = tempfile.mkdtemp(prefix="c2-snap-")
        for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(src, f), snap)
        probe = None
        if step["probe"] == "pinned_rev33": probe = os.path.join(ROOT, "pinned-rev33-r31_probe.py")
        elif step["probe"] != "candidate": probe = os.path.join(A2, "mutants", step["probe"] + ".py")
        if probe: shutil.copy(probe, os.path.join(snap, "r31_probe.py"))
        if fsha(os.path.join(snap, "r31_probe.py")) != step["probe_sha256"]: shutil.rmtree(snap); stop(name, "probe under test hash mismatch")
        before = tree(snap); clean["pre"]["snapshot"] = before
        try:
            rc = subprocess.run([os.path.join(TOOLS, "iso3.sh"), snap, out, TOOLS] + step["selection"], timeout=1800,
                                stdin=subprocess.DEVNULL).returncode
        except subprocess.TimeoutExpired:
            shutil.rmtree(snap, ignore_errors=True); stop(name, "invocation timeout (1800 s)")
        after = tree(snap); shutil.rmtree(snap)
        h2, s2 = repo_state(repo); clean["post"] = {"snapshot": after, "repo_head": h2, "repo_status": s2, "tmp_leftovers": leftovers()}
        os.makedirs(out, exist_ok=True); dump(clean, os.path.join(out, "clean.json"))
        rec = {"name": name, "rc": rc, "seconds": round(time.time() - t0, 1), "probe_sha256": step["probe_sha256"],
               "artifacts": {f: fsha(os.path.join(out, f)) for f in sorted(os.listdir(out))}}
        summary["runs"].append(rec); dump(summary, os.path.join(A2, "summary.json"))
        if before != after: stop(name, "source snapshot changed during the run")
        if clean["post"]["tmp_leftovers"]: stop(name, "scratch/snapshot leftovers after run")
        sl = os.path.join(out, "scratch-leftovers.txt")
        if not os.path.exists(sl): stop(name, "no TMPDIR audit")
        with open(sl, encoding="utf-8") as f:
            if f.read().strip(): stop(name, "files left in the run's TMPDIR")
        if (h2, s2) != (pd2["candidate"]["commit"], ""): stop(name, "repo changed during the run")
        pf = os.path.join(out, "preflight.json")
        if not os.path.exists(pf): stop(name, "no preflight record (rc %d)" % rc)
        try: p = load(pf)
        except ValueError: stop(name, "malformed preflight record")
        if p.get("ok") is not True: stop(name, "isolation preflight failed", p.get("checks"))
        for f in ("preflight.stderr", "runner.stderr"):
            q = os.path.join(out, f)
            if not os.path.exists(q) or os.path.getsize(q) != 0: stop(name, "%s not empty or missing" % f)
        if rc != 0: stop(name, "runner exit %d (contract: 0 = record written)" % rc)
        o = os.path.join(out, "out.json")
        if not os.path.exists(o): stop(name, "no structured record")
        try: r = load(o)
        except ValueError: stop(name, "malformed structured record")
        exp = load(os.path.join(A2, "expected", name + ".json"))
        if r.get("warnings") != []: stop(name, "warnings", r.get("warnings"))
        if r.get("duplicate_rows") != []: stop(name, "duplicate rows", r.get("duplicate_rows"))
        if r["definitions"] != exp["definitions"]:
            dd = {k: [r["definitions"].get(k), exp["definitions"].get(k)] for k in set(r["definitions"]) | set(exp["definitions"])
                  if r["definitions"].get(k) != exp["definitions"].get(k)}
            stop(name, "definition results differ from the predeclaration", dd)
        got = {d: {k: v[0] for k, v in rows.items()} for d, rows in r["rows"].items()}
        want = {d: {k: v[0] for k, v in rows.items()} for d, rows in exp["rows"].items()}
        if got != want:
            diff = {}
            for d in set(got) | set(want):
                for k in set(got.get(d, {})) | set(want.get(d, {})):
                    if got.get(d, {}).get(k) != want.get(d, {}).get(k): diff["%s/%s" % (d, k)] = [got.get(d, {}).get(k), want.get(d, {}).get(k)]
            stop(name, "row results differ from the predeclaration", diff)
        for d, rows in exp["rows"].items():
            for k, v in rows.items():
                if v[1] is not None and r["rows"][d][k][1] != v[1]: stop(name, "predeclared failure detail differs", [d, k, r["rows"][d][k][1]])
        if r["ran"] != exp["ran"]: stop(name, "tests run %d != %d" % (r["ran"], exp["ran"]))
        rec["result"] = "AS PREDECLARED"; dump(summary, os.path.join(A2, "summary.json"))
        log("%-10s AS PREDECLARED  %s  %.1fs" % (name, r["counts"], rec["seconds"]))
    summary["complete"] = True; dump(summary, os.path.join(A2, "summary.json")); log("SEQUENCE COMPLETE: every invocation as predeclared")
    logf.close(); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
