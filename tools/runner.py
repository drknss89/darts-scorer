"""Rev C-1 runner: loads <dir>/test_r31.py (probe imported from <dir>), runs the selected tests, and writes a JSON log of
EVERY definition and EVERY subTest row by fully qualified name. ERROR takes precedence over FAIL. Fixed fields only.
usage: python3 -I runner.py <dir> <out.json> [Class | Class.method ...]"""
import sys, os, json, unittest, importlib.util, traceback
d, outp, sel = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, d); sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("test_r31", os.path.join(d, "test_r31.py"))
T = importlib.util.module_from_spec(spec); sys.modules["test_r31"] = T; spec.loader.exec_module(T)
loader = unittest.TestLoader()
suite = loader.loadTestsFromNames(sel, T) if sel else loader.loadTestsFromModule(T)
defs, rows = {}, {}
def key(t): return "%s.%s" % (type(t).__name__, t._testMethodName)
def mark(k, st):
    cur = defs.get(k)
    if cur == "ERROR" or (cur == "FAIL" and st == "PASS"): return
    defs[k] = st
def first_line(err):
    try: return "".join(traceback.format_exception_only(err[0], err[1])).strip().splitlines()[-1][:300]
    except Exception: return "?"
class R(unittest.TestResult):
    def addSuccess(self, t): super().addSuccess(t); mark(key(t), "PASS")
    def addFailure(self, t, e): super().addFailure(t, e); mark(key(t), "FAIL"); rows.setdefault(key(t), {})["<definition>"] = ["FAIL", first_line(e)]
    def addError(self, t, e): super().addError(t, e); mark(key(t), "ERROR"); rows.setdefault(key(t), {})["<definition>"] = ["ERROR", first_line(e)]
    def addSkip(self, t, r): super().addSkip(t, r); mark(key(t), "SKIP")
    def addSubTest(self, t, st, e):
        super().addSubTest(t, st, e); k = key(t); rid = str(st.params.get("row", st._subDescription()))
        if e is None: rows.setdefault(k, {})[rid] = ["PASS", None]
        elif issubclass(e[0], t.failureException): rows.setdefault(k, {})[rid] = ["FAIL", first_line(e)]; mark(k, "FAIL")
        else: rows.setdefault(k, {})[rid] = ["ERROR", first_line(e)]; mark(k, "ERROR")
r = R(); suite.run(r)
json.dump({"definitions": defs, "rows": rows, "ran": r.testsRun,
           "counts": {s: sum(1 for v in defs.values() if v == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")}},
          open(outp, "w"), indent=1, sort_keys=True)
print("ran", r.testsRun, {s: sum(1 for v in defs.values() if v == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")})
