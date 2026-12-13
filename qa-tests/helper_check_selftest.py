# Local self-test for helper_check.py (not a QA suite; run: python3 -I qa-tests/helper_check_selftest.py in a clone).
import importlib.util, os, shutil, subprocess, sys, tempfile, threading
spec = importlib.util.spec_from_file_location("hc", os.path.join(os.path.dirname(os.path.abspath(__file__)), "helper_check.py")); hc = importlib.util.module_from_spec(spec); spec.loader.exec_module(hc)
good = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "show", "80e2741:tools/cleanup_dryrun.py"], capture_output=True, check=True).stdout
TMP = []
import atexit; atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in TMP])
def tree(helper="good"):
    t = tempfile.mkdtemp(); TMP.append(t); os.makedirs(t + "/tools"); os.makedirs(t + "/tests/phase5"); open(t + "/tests/phase5/cleanup_test.py", "w").close()
    p = t + "/tools/cleanup_dryrun.py"
    if helper == "good": open(p, "wb").write(good)
    elif helper == "symlink": open(t + "/real.py", "wb").write(good); os.symlink(t + "/real.py", p)
    elif helper == "fifo": os.mkfifo(p)
    elif helper == "dir": os.makedirs(p)
    return t
cases = []
def case(name, root, expect):
    got = hc.results(root); cases.append((name, got == expect)); print(("ok  " if got == expect else "BAD ") + name, got)
t = tree(); case("good tree", t, [True] * 5)
case("relative QA_ROOT", os.path.relpath(t), [False] * 5); case("empty QA_ROOT", "", [False] * 5)
case("symlinked helper (no follow)", tree("symlink"), [True, False, False, True, True])
done = []
th = threading.Thread(target=lambda: done.append(hc.results(tree("fifo")))); th.daemon = True; th.start(); th.join(5)
cases.append(("FIFO helper does not block", bool(done) and done[0] == [True, False, False, True, True])); print("ok  " if cases[-1][1] else "BAD ", "FIFO", done)
case("helper is a directory", tree("dir"), [True, False, False, True, True])
case("missing helper", tree("missing"), [False, False, False, True, True])
t2 = tree(); open(t2 + "/tools/build_sec.py", "w").close(); case("candidate tool present", t2, [False, True, True, False, True])
t3 = tree(); shutil.rmtree(t3 + "/tools"); os.symlink(t + "/tools", t3 + "/tools"); case("tools dir is a symlink", t3, [False, False, False, False, True])
t4 = tree(); open(t4 + "/tools/cleanup_dryrun.py", "wb").write(good + b"#"); case("modified helper", t4, [True, True, False, True, True])
t5 = tree(); os.remove(t5 + "/tests/phase5/cleanup_test.py"); case("phase5 test missing", t5, [True, True, True, True, False])
case("QA_ROOT missing", "/nonexistent-qa-root", [False, False, False, False, False])
print("%d/%d" % (sum(ok for _, ok in cases), len(cases))); sys.exit(0 if all(ok for _, ok in cases) else 1)
