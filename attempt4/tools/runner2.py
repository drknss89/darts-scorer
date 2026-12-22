"""D06-C C-1 Rev2 evidence runner (E-C1-01). Loads <dir>/test_r31.py (the probe is imported from <dir>), runs the
selection, and writes ONE structured JSON record: every definition, every subTest row (with duplicates listed), the first
line of every failure, and every warning raised while the tests ran.

Exit-code contract (declared before any run):
  0  the run completed and a valid structured record was written. This is NOT "tests passed"; the harness decides that
     by comparing the record with the frozen predeclaration.
  3  the runner itself failed (import error, unwritable output, internal exception); no record is guaranteed.
usage: python3 -I -W error::ResourceWarning runner2.py <dir> <out.json> [Class | Class.method ...]"""
import sys, os, json, unittest, importlib.util, traceback, warnings


def first_line(err):
    try: return "".join(traceback.format_exception_only(err[0], err[1])).strip().splitlines()[-1][:300]
    except Exception: return "?"                           # noqa: BLE001


def main(argv):
    d, outp, sel = argv[1], argv[2], argv[3:]
    sys.path.insert(0, d); sys.dont_write_bytecode = True
    defs, rows, dups, caught = {}, {}, [], []

    def key(t): return "%s.%s" % (type(t).__name__, t._testMethodName)

    def mark(k, st):
        cur = defs.get(k)
        if cur == "ERROR" or (cur == "FAIL" and st == "PASS"): return
        defs[k] = st

    def put(k, rid, val):
        r = rows.setdefault(k, {})
        if rid in r: dups.append([k, rid])
        r[rid] = val

    class R(unittest.TestResult):
        def addSuccess(self, t): super().addSuccess(t); mark(key(t), "PASS")
        def addFailure(self, t, e): super().addFailure(t, e); mark(key(t), "FAIL"); put(key(t), "<definition>", ["FAIL", first_line(e)])
        def addError(self, t, e): super().addError(t, e); mark(key(t), "ERROR"); put(key(t), "<definition>", ["ERROR", first_line(e)])
        def addSkip(self, t, r): super().addSkip(t, r); mark(key(t), "SKIP")
        def addSubTest(self, t, st, e):
            super().addSubTest(t, st, e); k = key(t); rid = str(st.params.get("row", st._subDescription()))
            if e is None: put(k, rid, ["PASS", None])
            elif issubclass(e[0], t.failureException): put(k, rid, ["FAIL", first_line(e)]); mark(k, "FAIL")
            else: put(k, rid, ["ERROR", first_line(e)]); mark(k, "ERROR")

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        spec = importlib.util.spec_from_file_location("test_r31", os.path.join(d, "test_r31.py"))
        T = importlib.util.module_from_spec(spec); sys.modules["test_r31"] = T; spec.loader.exec_module(T)
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromNames(sel, T) if sel else loader.loadTestsFromModule(T)
        r = R(); suite.run(r)
        caught = ["%s: %s" % (x.category.__name__, str(x.message)[:200]) for x in w]
    rec = {"definitions": defs, "rows": rows, "duplicate_rows": dups, "warnings": caught, "ran": r.testsRun,
           "counts": {s: sum(1 for v in defs.values() if v == s) for s in ("PASS", "FAIL", "ERROR", "SKIP")}}
    with open(outp, "w", encoding="utf-8") as f: json.dump(rec, f, indent=1, sort_keys=True)
    print("ran", r.testsRun, rec["counts"], "rows", sum(len(v) for v in rows.values()), "dups", len(dups), "warnings", len(caught))
    return 0


if __name__ == "__main__":
    try: rc = main(sys.argv)
    except BaseException:                                   # noqa: BLE001 - fixed category; details to stderr
        traceback.print_exc(); rc = 3
    sys.exit(rc)
