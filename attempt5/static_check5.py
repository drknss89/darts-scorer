"""Attempt-5 static proof (git objects, AST parse, text and hashes only; imports and executes no project code).
usage (from attempt5/): python3 -I static_check5.py <workdir>. Writes static-check.json."""
import ast, json, hashlib, subprocess, sys, difflib
W = sys.argv[1]
def git(*a): return subprocess.run(["git", "-C", W] + list(a), capture_output=True, check=True).stdout
def sha(b): return hashlib.sha256(b).hexdigest()
OLD, NEW = "a05d5df3f8686df586ab198e3dbb08d961c636c4", git("rev-parse", "HEAD").decode().strip()
out = {"old": OLD, "new": NEW, "tree": git("rev-parse", "HEAD^{tree}").decode().strip()}
assert git("rev-list", "--parents", "-n1", NEW).decode().split()[1:] == [OLD]
out["paths"] = git("diff", "--name-only", OLD, NEW).decode().split()
assert out["paths"] == [".github/workflows/qa-r31-probe.yml", "acceptance/r31_probe.py", "acceptance/test_r31.py"]
wd = [l for l in git("diff", "-U0", OLD, NEW, "--", ".github/workflows/qa-r31-probe.yml").decode().splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")]
assert len(wd) == 4 and sorted(l.split()[-1] for l in wd) == ["r31_probe.py", "r31_probe.py", "test_r31.py", "test_r31.py"]
po, pn = git("show", OLD + ":acceptance/r31_probe.py").decode(), git("show", NEW + ":acceptance/r31_probe.py").decode()
to, tn = git("show", OLD + ":acceptance/test_r31.py").decode(), git("show", NEW + ":acceptance/test_r31.py").decode()
assert {l.split()[1] for l in wd if l[0] == "+"} == {sha(pn.encode()), sha(tn.encode())}; out["pins"] = "match new blobs"
for f in ("r31_netlink.py", "r31_fetch.py"): assert git("show", OLD + ":acceptance/" + f) == git("show", NEW + ":acceptance/" + f)
def funcs(s): t = ast.parse(s); return {n.name: ast.get_source_segment(s, n) for n in t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
fo, fn = funcs(po), funcs(pn)
out["probe_changed_functions"] = sorted(k for k in set(fo) | set(fn) if fo.get(k) != fn.get(k))
assert out["probe_changed_functions"] == ["_provenance", "inner", "item_safety", "run_control", "run_controls"]
assert [ast.dump(n) for n in ast.parse(po).body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))] == \
       [ast.dump(n) for n in ast.parse(pn).body if not isinstance(n, (ast.FunctionDef, ast.ClassDef))]
out["probe_diff"] = [l for l in difflib.unified_diff(po.splitlines(), pn.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
for k in ("fds_ok", "run_check", "run_capped", "_drain_eof", "facts_safety", "extract_facts", "valid_controls", "_pair_ok", "rebuild_controls",
          "revalidated_controls", "control_lines", "report", "verdict_of"):
    assert fo[k] == fn[k], k
out["acceptance_and_transport_unchanged"] = True
def meths(s):
    t = ast.parse(s); return {c.name + "." + f.name: ast.get_source_segment(s, f) for c in t.body if isinstance(c, ast.ClassDef) for f in c.body if isinstance(f, ast.FunctionDef)}
mo, mn = meths(to), meths(tn)
out["test_changed_methods"] = sorted(k for k in set(mo) | set(mn) if mo.get(k) != mn.get(k))
assert out["test_changed_methods"] == ["TestD06CControls.test_c1_05_capped_fair_transport", "TestD06CControls.test_c1_09_parent_pipe_provenance",
                                       "TestD06CControls.test_c1_24_safety_no_go_precedence"]
assert to[:to.index("class _C1Wrap")] == tn[:tn.index("class _C1Wrap")] and to[to.rindex("if __name__"):] == tn[tn.rindex("if __name__"):]
assert len([k for k in mn if ".test" in k]) == 274
# r4: only the protected lifetime changed; every trace statement and assertion identical (AST, ignoring indentation)
a, b = mo[out["test_changed_methods"][0]], mn[out["test_changed_methods"][0]]
R4, NX = "        def r4():", "        class DetProc:"
assert a[:a.index(R4)] == b[:b.index(R4)] and a[a.index(NX):] == b[b.index(NX):]
r4o = ast.parse("if 1:\n" + a[a.index(R4):a.index(NX)]).body[0].body[0]; r4n = ast.parse("if 1:\n" + b[b.index(R4):b.index(NX)]).body[0].body[0]
def named(fn_node):
    """Each trace statement by name (OUT, ERR, streams, trace, ScriptSel, rd, the run_capped call), wherever it sits."""
    d = {}
    for st in ast.walk(fn_node):
        if isinstance(st, (ast.ClassDef, ast.FunctionDef)) and st is not fn_node and st.name in ("ScriptSel", "rd"): d[st.name] = ast.unparse(st)
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) and st.targets[0].id in ("OUT", "ERR", "streams", "trace", "r"):
            d[st.targets[0].id] = ast.unparse(st)
    return d
no, nn = named(r4o), named(r4n)
assert set(no) == set(nn) == {"OUT", "ERR", "streams", "trace", "ScriptSel", "rd", "r"} and no == nn, "r4 trace statements differ"
def after(fn_node):                                       # top-level statements after the try (assertions), in order
    body = fn_node.body; i = max(n for n, st in enumerate(body) if isinstance(st, ast.Try)); return [ast.unparse(x) for x in body[i + 1:]]
assert after(r4o) == after(r4n) and len(after(r4n)) >= 12, "r4 assertions differ"
out["r4_trace_statements_identical"] = sorted(nn); out["r4_assertion_statements_identical"] = len(after(r4n))
tries = [n for n in r4n.body if isinstance(n, ast.Try)]          # the single top-level protected lifetime
assert len(tries) == 1 and tries[0].finalbody and not [n for n in r4o.body if isinstance(n, ast.Try) and n.finalbody and "os.pipe" in ast.unparse(n)]
pipes_in_try = [n for n in ast.walk(ast.Module(body=tries[0].body, type_ignores=[])) if isinstance(n, ast.Call) and ast.unparse(n.func) == "os.pipe"]
assert len(pipes_in_try) == 2 and not [n for n in ast.walk(r4n) if isinstance(n, ast.Call) and ast.unparse(n.func) == "os.pipe" and n not in pipes_in_try]
fin = ast.unparse(ast.Module(body=tries[0].finalbody, type_ignores=[]))
assert "os.read = real" in fin and "for fd in alloc" in fin and "wraps[fd].close()" in fin and "os.close(fd)" in fin
out["r4_cleanup"] = "both os.pipe() calls inside the single try; finally restores os.read if patched and closes every allocated fd once (wrappers idempotent)"
NEW9 = ["fds_alias_collision_unavailable", "fds_alias_only_unavailable", "fds_dict_value_unavailable", "fds_string_value_unavailable",
        "fds_three_item_list_unavailable", "fds_malformed_plus_entry_fail", "rc_nonzero_entry_fail", "rc_nonzero_browser_adverse",
        "rc_nonzero_pipe_mismatch", "rc_nonzero_safe_looking", "rc_nonzero_wrong_id", "timeout_adverse_bytes_unattributed",
        "rc_nonzero_malformed_report", "cap_adverse_bytes_unattributed"]
NEW24 = ["producer_safe_item_after_trusted_fail_withheld", "producer_safe_item_after_trusted_nv_withheld",
         "producer_valid_safe_envelope_trusted_fail_withheld", "producer_valid_safe_envelope_trusted_nv_withheld"]
for rid in NEW9 + NEW24: assert tn.count('"%s"' % rid) == 1 and to.count('"%s"' % rid) == 0, rid
out["new_rows"] = {"test_c1_09": NEW9, "test_c1_24": NEW24}
msgs = [l.strip() for l in mn["TestD06CControls.test_c1_09_parent_pipe_provenance"].splitlines() if "companion:" in l]; out["mc17_companion_messages"] = len(msgs); assert len(msgs) >= 6
ctx = ast.parse(open("tools/muts3.py").read()); MC = ast.literal_eval(ctx.body[1].value)
H = ast.literal_eval([n for n in ast.parse(open("tools/m_hist.py").read()).body if isinstance(n, ast.Assign) and n.targets[0].id == "MUT"][0].value)
cnt = {k: [pn.count(x) for x, _ in e] for k, e in list(MC.items()) + list(H.items())}
assert all(v == [1] * len(v) for v in cnt.values()) and len(cnt) == 30; out["anchor_counts"] = cnt
with open("static-check.json", "w", encoding="utf-8") as f: json.dump(out, f, indent=1, sort_keys=True)
print("STATIC CHECK PASS", out["probe_changed_functions"], out["r4_trace_statements_identical"], out["r4_assertion_statements_identical"])
