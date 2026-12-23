"""Attempt-6 static derivation (expectation-only, #27 7974447269 as concurred and approved). Copies the 32 attempt-5
expected records and changes exactly ONE row: MC6 test_c1_09 timeout_adverse_bytes_unattributed FAIL -> PASS (detail null,
definition stays FAIL). Writes the attempt-6 predeclaration; asserts every other byte is unchanged. No project code.
usage (from attempt6/): python3 -I derive6.py"""
import json, os, hashlib, difflib
def fsha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def dump(o, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1, sort_keys=True)
A5 = "../attempt5"; D, R = "TestD06CControls.test_c1_09_parent_pipe_provenance", "timeout_adverse_bytes_unattributed"
p5 = json.load(open(A5 + "/predeclaration-attempt5.json"))
for f in sorted(os.listdir(A5 + "/expected")):
    e = json.load(open(A5 + "/expected/" + f))
    if f == "MC6.json":
        assert e["rows"][D][R] == ["FAIL", None] and e["definitions"][D] == "FAIL"
        e["rows"][D][R] = ["PASS", None]
        assert any(v[0] == "FAIL" for v in e["rows"][D].values())            # definition stays FAIL
    dump(e, "expected/" + f)
    a, b = open(A5 + "/expected/" + f).read().splitlines(), open("expected/" + f).read().splitlines()
    d = [l for l in difflib.unified_diff(a, b, lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    assert (d == [] if f != "MC6.json" else len(d) == 2 and '"FAIL"' in d[0] and '"PASS"' in d[1]), (f, d)
    if f != "MC6.json": assert fsha(A5 + "/expected/" + f) == fsha("expected/" + f)
for f in os.listdir("mutants"): assert fsha("mutants/" + f) == fsha(A5 + "/mutants/" + f)
p6 = dict(p5)
p6["title"] = "D06-C C-1 Rev2.2 attempt-6 predeclaration (expectation-only MC6 correction; strict Option A; written before ANY attempt-6 execution)"
p6["authority"] = ["#27 7974447269", "#27 7974869260", "#42 7974861180", "#27 7975088583", "#42 7975094834",
                   "owner A&P relayed #27 7975247359, confirmed directly in chat (#27 7975287618)"]
p6["parent_stop_commit"] = "3b5d449a047dbf7ea745b7e56f179e5b0d146378"; p6["parent_note"] = "the attempt-5 STOP"
p6["prior"] = dict(p5["prior"], attempt5={"freeze": "5baff7aef648b18a0466d432c8b03db3c8b8e33d", "stop": "3b5d449a047dbf7ea745b7e56f179e5b0d146378",
                   "predeclaration_sha256": fsha(A5 + "/predeclaration-attempt5.json"), "result": "7/32 exact; STOP at MC6 on one wrong expected row"})
p6["mc_fail_sets"] = json.loads(json.dumps(p5["mc_fail_sets"])); p6["mc_fail_sets"]["MC6"]["test_c1_09_parent_pipe_provenance"].remove(R)
p6["new_row_effects"] = json.loads(json.dumps(p5["new_row_effects"])); p6["new_row_effects"]["MC6"]["test_c1_09_parent_pipe_provenance"].remove(R)
p6["expected_sha256"] = {f[:-5]: fsha("expected/" + f) for f in sorted(os.listdir("expected"))}
p6["tools"] = {f: fsha("tools/" + f) for f in sorted(os.listdir("tools"))}
p6["byte_identical_to_attempt5"] = {f: fsha(A5 + "/tools/" + f) for f in ("iso3.sh", "runner2.py", "preflight3.py", "m_hist.py", "muts3.py")}
for f, h in p6["byte_identical_to_attempt5"].items(): assert p6["tools"][f] == h
p6.pop("byte_identical_to_attempt4", None)
p6["changed_from_attempt5"] = {"expected/MC6.json": {"row": [D, R], "old": ["FAIL", None], "new": ["PASS", None],
                               "old_sha256": p5["expected_sha256"]["MC6"], "new_sha256": p6["expected_sha256"]["MC6"]},
                               "tools/harness6.py": "mechanical attempt-6 routing only (see harness6-vs-attempt5.diff)"}
p6["outputs"] = ["attempt6/runs/<invocation>/", "attempt6/summary.json", "attempt6/harness.log"]
p6["run_command"] = "cd attempt6/tools && python3 -I harness6.py <attempt-6 freeze commit>"
for k in ("sequence", "sequence_names", "mutants", "candidate", "inventory", "mc_targets", "original", "runner_exit_contract", "stop_rule"):
    assert p6[k] == p5[k], k
changed = sorted(k for k in p6["expected_sha256"] if p6["expected_sha256"][k] != p5["expected_sha256"][k]); assert changed == ["MC6"]
dump(p6, "predeclaration-attempt6.json"); print("derived: exactly one expected row changed (MC6)", changed)
