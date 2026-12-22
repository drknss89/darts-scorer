"""Attempt-3 static proof (AST parse only; imports and executes no project or tool code). Writes static-check.json.
usage: python3 -I static_check3.py   (run from attempt3/)"""
import ast, json, hashlib, difflib
KEYS = {"status", "netns_distinct", "lo_only", "no_ipv4_routes", "ipv6", "no_egress4", "no_inherited_sockets", "env_exact"}
def read(p):
    with open(p, encoding="utf-8") as f: return f.read()
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
old, new = read("../attempt2/tools/preflight3.py"), read("tools/preflight3.py")
out = {"preflight3_old_sha256": sha(old), "preflight3_new_sha256": sha(new)}
ol, nl = old.splitlines(), new.splitlines()
changed = [i + 1 for i, (a, b) in enumerate(zip(ol, nl)) if a != b]
out["changed_lines"] = changed; assert len(ol) == len(nl) and changed == [148], changed
t = ast.parse(new); main = next(n for n in t.body if isinstance(n, ast.FunctionDef) and n.name == "main")
assign = {}
for n in ast.walk(main):
    if isinstance(n, ast.Assign):
        for tg in n.targets:
            if isinstance(tg, ast.Subscript) and isinstance(tg.value, ast.Name) and tg.value.id == "c" and isinstance(tg.slice, ast.Constant):
                assign.setdefault(tg.slice.value, []).append(n.lineno)
out["check_assignments"] = assign
assert set(assign) == KEYS, sorted(assign)
assert all(len(v) == 1 for k, v in assign.items() if k != "ipv6") and len(assign["ipv6"]) == 3
ifs = [n for n in ast.walk(main) if isinstance(n, ast.If) and isinstance(n.test, ast.BoolOp)
       and "s1" in ast.dump(n.test) and "s2" in ast.dump(n.test)]
top = ifs[0]; elif_ = top.orelse[0]
branches = [top.body, elif_.body, elif_.orelse]
per = [[x.lineno for b in [br] for x in ast.walk(ast.Module(body=br, type_ignores=[])) if isinstance(x, ast.Assign)
        and any(isinstance(g, ast.Subscript) and isinstance(g.value, ast.Name) and g.value.id == "c" for g in x.targets)] for br in branches]
out["ipv6_branch_assignments"] = per; assert sorted(sum(per, [])) == sorted(assign["ipv6"]) and all(len(p) == 1 for p in per)
want = ast.parse('rec["ok"] = set(c) == {"status", "netns_distinct", "lo_only", "no_ipv4_routes", "ipv6", "no_egress4", '
                 '"no_inherited_sockets", "env_exact"} and all(v is True for v in c.values())').body[0]
okas = [n for n in ast.walk(main) if isinstance(n, ast.Assign) and ast.dump(n.targets[0]) == ast.dump(want.targets[0])]
assert len(okas) == 1 and ast.dump(okas[0].value) == ast.dump(want.value); out["aggregate_expression"] = "exact"
lit = next(x for x in ast.walk(okas[0].value) if isinstance(x, ast.Set)); out["literal_keys"] = sorted(e.value for e in lit.elts)
assert set(out["literal_keys"]) == KEYS == set(assign) and len(lit.elts) == 8
def body_wo_148(src):
    lines = src.splitlines(); lines[147] = lines[147][:len(lines[147]) - len(lines[147].lstrip())] + "pass"
    return ast.dump(ast.parse("\n".join(lines)))
assert body_wo_148(old) == body_wo_148(new); out["no_other_semantic_change"] = True
ho, hn = read("../attempt2/tools/harness3.py"), read("tools/harness3.py")
d = [l for l in difflib.unified_diff(ho.splitlines(), hn.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
out["harness3_diff"] = d
norm = lambda s: s.replace("attempt-3", "attempt-N").replace("attempt3", "attemptN").replace("attempt-2", "attempt-N").replace("attempt2", "attemptN")
rest = [(a, b) for a, b in zip(ho.splitlines(), hn.splitlines()) if a != b]
ok = all(norm(a) == norm(b) or ('"attempt": 2' in a and '"attempt": 3' in b)
         or ('pd2["original"]["stop_commit"]' in a and 'pd2["parent_stop_commit"]' in b and a.replace('pd2["original"]["stop_commit"]', 'X') == b.replace('pd2["parent_stop_commit"]', 'X'))
         or ("attempt-1 STOP" in a and "attempt-2 STOP" in b and norm(a.replace("attempt-1 STOP", "S")) == norm(b.replace("attempt-2 STOP", "S")))
         for a, b in rest)
assert ok and len(ho.splitlines()) == len(hn.splitlines()); out["harness_changes_mechanical_only"] = True
with open("static-check.json", "w", encoding="utf-8") as f: json.dump(out, f, indent=1, sort_keys=True)
print("STATIC CHECK PASS", changed, sorted(assign))
