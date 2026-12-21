"""Rev3.3 P3 oracle: pinned Rev6i tuples for the 204 distinct fixtures. The temp dir holds Rev6i AS r31_probe.py plus the
frozen candidate TEST harness (fixtures only), so the candidate probe is never imported."""
import sys, os, shutil, tempfile, json, hashlib, importlib.util
EV = "/tmp/r33ev"; d = tempfile.mkdtemp(prefix="r33-oracle-")
shutil.copy(EV + "/pinned/rev6i-r31_probe.py", d + "/r31_probe.py"); shutil.copy("/tmp/r33/acceptance/test_r31.py", d + "/test_r31.py")
for f in ("r31_netlink.py", "r31_fetch.py"): shutil.copy("/tmp/r33/acceptance/" + f, d)
sys.dont_write_bytecode = True; sys.path.insert(0, d)
spec = importlib.util.spec_from_file_location("t_oracle", d + "/test_r31.py"); T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
P = sys.modules["r31_probe"]
assert hashlib.sha256(open(P.__file__, "rb").read()).hexdigest().startswith("e55c144e"), P.__file__
rows = []
for i, (x, o, c) in enumerate(T._schedules()):
    t = T._simulate(P, x, o, c, "none")[:4]
    rows.append({"id": "F%03d" % i, "exit": x, "stdout": o, "close": c, "rev6i": list(t)})
shutil.rmtree(d)
json.dump({"probe": "rev6i e2200468ec4656d2204aa552bbac618ab295c952 sha256 e55c144e8cfdca21d9bfad10ee142a537924419a9f121c7608f50d4bb9004be0",
           "harness": "frozen candidate test_r31.py _simulate/_schedules (sha256 d22dee8d9cf280dd2774f8de67aedc338d9719c897db426e4d2f04527945dd60)",
           "fixtures": rows}, open(EV + "/predecl/oracle-rev6i-204.json", "w"), indent=1)
from collections import Counter; print(len(rows), Counter(r["rev6i"][0] for r in rows))
