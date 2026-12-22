"""Attempt-4 static proof (git objects, AST parse and hashes only; imports and executes no project code).
usage: python3 -I static_check4.py <workdir>   (run from attempt4/). Writes static-check.json."""
import ast, json, hashlib, subprocess, sys, difflib
W = sys.argv[1]
def git(*a): return subprocess.run(["git", "-C", W] + list(a), capture_output=True, check=True).stdout
def sha(b): return hashlib.sha256(b).hexdigest()
OLD, NEW = "41b150b41018133bbeea1abf1441b0800189e7d1", git("rev-parse", "HEAD").decode().strip()
out = {"old_candidate": OLD, "new_candidate": NEW, "new_tree": git("rev-parse", "HEAD^{tree}").decode().strip()}
assert git("rev-list", "--parents", "-n1", NEW).decode().split()[1:] == [OLD]
files = git("diff", "--name-only", OLD, NEW).decode().split()
out["changed_paths"] = files; assert files == [".github/workflows/qa-r31-probe.yml", "acceptance/test_r31.py"]
wd = [l for l in git("diff", "-U0", OLD, NEW, "--", ".github/workflows/qa-r31-probe.yml").decode().splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")]
out["workflow_diff"] = wd; assert len(wd) == 2 and all(l.endswith("  test_r31.py") for l in wd)
to, tn = git("show", OLD + ":acceptance/test_r31.py").decode(), git("show", NEW + ":acceptance/test_r31.py").decode()
assert wd[1].split()[1] == sha(tn.encode())
for f in ("r31_probe.py", "r31_netlink.py", "r31_fetch.py"):
    assert git("show", OLD + ":acceptance/" + f) == git("show", NEW + ":acceptance/" + f)
out["probe_sha256"] = sha(git("show", NEW + ":acceptance/r31_probe.py"))
def meths(src):
    t = ast.parse(src); m = {}
    for c in t.body:
        if isinstance(c, ast.ClassDef):
            for f in c.body:
                if isinstance(f, ast.FunctionDef): m[c.name + "." + f.name] = ast.get_source_segment(src, f)
    return m, [ast.dump(n) for n in t.body if not isinstance(n, ast.ClassDef)], [c.name for c in t.body if isinstance(c, ast.ClassDef)]
mo, so, co = meths(to); mn, sn, cn = meths(tn)
changed = sorted(k for k in set(mo) | set(mn) if mo.get(k) != mn.get(k))
out["changed_methods"] = changed; assert changed == ["TestD06CControls.test_c1_05_capped_fair_transport"] and so == sn and co == cn
assert len([k for k in mn if ".test" in k]) == 274
a, b = mo[changed[0]], mn[changed[0]]; R4, NX = "        def r4():", "        class DetProc:"
assert a[:a.index(R4)] == b[:b.index(R4)] and a[a.index(NX):] == b[b.index(NX):]; out["only_r4_block"] = True
assert '("fair_pump", r4)' in b and '("fair_pump", r4)' in a; out["row_id_retained"] = "fair_pump"
r4 = b[b.index(R4):b.index(NX)]
for banned in ("Thread", "_C1FakeProc", "time.", "sleep"): assert banned not in r4, banned
out["r4_no_threads_or_wall_time"] = True
out["r4_assert_messages"] = [l.strip() for l in r4.splitlines() if "self.assert" in l]
assert len(set(m.split('"')[-2] for m in out["r4_assert_messages"])) == len(out["r4_assert_messages"])
pd = json.load(open("../predeclaration-c1-rev2.json"))
assert pd["candidate"]["files"]["r31_probe.py"] == out["probe_sha256"]; out["mutants_still_valid"] = "probe unchanged; all 25 mutant texts derive from it"
for n, h in pd["expected_sha256"].items(): assert sha(open("../expected/%s.json" % n, "rb").read()) == h
out["expected_unchanged"] = 27
h3, h4 = open("../attempt3/tools/harness3.py").read(), open("tools/harness3.py").read()
out["harness_diff"] = [l for l in difflib.unified_diff(h3.splitlines(), h4.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
for f in ("iso3.sh", "runner2.py", "m_hist.py", "muts2.py", "preflight3.py"):
    assert open("../attempt3/tools/" + f, "rb").read() == open("tools/" + f, "rb").read()
out["tools_identical_to_attempt3"] = 5
with open("static-check.json", "w", encoding="utf-8") as f: json.dump(out, f, indent=1, sort_keys=True)
print("STATIC CHECK PASS", out["changed_paths"], out["changed_methods"])
