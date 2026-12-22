"""D06-C C-1 Rev2 outer harness (E-C1-01/02). Executes the ONE predeclared sequence. After EACH invocation it compares
the record with the frozen expectation and stops immediately (exit 1, no next invocation, no repair or rerun) on ANY
difference: wrapper/runner exit, preflight, stderr, warnings, duplicate/missing/unexpected definitions or rows, a
status, a predeclared failure detail, or a raw clean check before/after.
usage: python3 -I harness2.py <predeclaration.json> <evidence-dir>"""
import sys, os, json, hashlib, shutil, subprocess, tempfile, glob, time

TOOLS = os.path.dirname(os.path.abspath(__file__))


def sha(b): return hashlib.sha256(b).hexdigest()


def fsha(p):
    with open(p, "rb") as f: return sha(f.read())


def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


def dump(o, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1, sort_keys=True)


def tree(d):
    """Every entry under d (files, dirs, hidden, ignored, caches) -> {relpath: sha256 or 'dir'}."""
    out = {}
    for root, dirs, files in os.walk(d):
        for x in dirs: out[os.path.relpath(os.path.join(root, x), d)] = "dir"
        for x in files: out[os.path.relpath(os.path.join(root, x), d)] = fsha(os.path.join(root, x))
    return out


def repo_state(repo):
    head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    st = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--ignored", "--untracked-files=all"],
                        capture_output=True, text=True, check=True).stdout
    return head, st


def main(pd_path, ev):
    pd = load(pd_path); repo = pd["candidate"]["workdir"]; src = os.path.join(repo, "acceptance")
    os.makedirs(os.path.join(ev, "runs"), exist_ok=True); summary = {"predeclaration_sha256": fsha(pd_path), "runs": []}

    def stop(name, why, extra=None):
        summary["stop"] = {"invocation": name, "reason": why, "detail": extra}
        dump(summary, os.path.join(ev, "summary.json")); print("STOP at %s: %s" % (name, why)); sys.exit(1)

    tools_now = {f: fsha(os.path.join(TOOLS, f)) for f in pd["tools"]}
    if tools_now != pd["tools"]: stop("<start>", "tool hash mismatch", tools_now)
    for step in pd["sequence"]:
        name = step["name"]; out = os.path.join(ev, "runs", name); t0 = time.time()
        head, st = repo_state(repo)
        if head != pd["candidate"]["commit"] or st != "": stop(name, "repo not clean at frozen candidate before run", [head, st])
        if glob.glob("/tmp/c2-scratch-*"): stop(name, "scratch leftovers before run", glob.glob("/tmp/c2-scratch-*"))
        for f, h in pd["candidate"]["files"].items():
            if fsha(os.path.join(src, f)) != h: stop(name, "candidate file hash changed", f)
        snap = tempfile.mkdtemp(prefix="c2-snap-")
        for f in ("r31_probe.py", "test_r31.py", "r31_netlink.py", "r31_fetch.py"): shutil.copy(os.path.join(src, f), snap)
        probe = None
        if step["probe"] == "pinned_rev33": probe = os.path.join(ev, "pinned-rev33-r31_probe.py")
        elif step["probe"] != "candidate": probe = os.path.join(ev, "mutants", step["probe"] + ".py")
        if probe:
            shutil.copy(probe, os.path.join(snap, "r31_probe.py"))
        if fsha(os.path.join(snap, "r31_probe.py")) != step["probe_sha256"]: stop(name, "probe under test hash mismatch")
        before = tree(snap)
        try:
            rc = subprocess.run([os.path.join(TOOLS, "iso2.sh"), snap, out, TOOLS] + step["selection"], timeout=1800).returncode
        except subprocess.TimeoutExpired:
            shutil.rmtree(snap, ignore_errors=True); stop(name, "invocation timeout (1800 s)")
        after = tree(snap); shutil.rmtree(snap)
        rec = {"name": name, "rc": rc, "seconds": round(time.time() - t0, 1), "probe_sha256": step["probe_sha256"]}
        for f in sorted(os.listdir(out)): rec.setdefault("artifacts", {})[f] = fsha(os.path.join(out, f))
        summary["runs"].append(rec); dump(summary, os.path.join(ev, "summary.json"))
        # ---- isolation and raw clean
        if before != after: stop(name, "source snapshot changed during the run", sorted(set(before.items()) ^ set(after.items())))
        if glob.glob("/tmp/c2-scratch-*"): stop(name, "scratch leftovers after run")
        with open(os.path.join(out, "scratch-leftovers.txt"), encoding="utf-8") as f:
            if f.read().strip(): stop(name, "files left in the run's TMPDIR")
        head2, st2 = repo_state(repo)
        if (head2, st2) != (pd["candidate"]["commit"], ""): stop(name, "repo changed during the run", [head2, st2])
        pf = os.path.join(out, "preflight.json")
        if not os.path.exists(pf): stop(name, "no preflight record (rc %d)" % rc)
        p = load(pf)
        if p.get("ok") is not True: stop(name, "isolation preflight failed", p.get("checks"))
        for f in ("preflight.stderr", "runner.stderr"):
            q = os.path.join(out, f)
            if not os.path.exists(q) or os.path.getsize(q) != 0: stop(name, "%s not empty or missing" % f)
        # ---- runner contract and exact expectation
        if rc != 0: stop(name, "runner exit %d (contract: 0 = record written)" % rc)
        o = os.path.join(out, "out.json")
        if not os.path.exists(o): stop(name, "no structured record")
        r = load(o); exp = load(os.path.join(ev, "expected", name + ".json"))
        if r["warnings"]: stop(name, "warnings", r["warnings"])
        if r["duplicate_rows"]: stop(name, "duplicate rows", r["duplicate_rows"])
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
        rec["result"] = "AS PREDECLARED"; dump(summary, os.path.join(ev, "summary.json"))
        print("%-10s AS PREDECLARED  %s  %.1fs" % (name, r["counts"], rec["seconds"]))
    summary["complete"] = True; dump(summary, os.path.join(ev, "summary.json")); print("SEQUENCE COMPLETE: every invocation as predeclared")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
