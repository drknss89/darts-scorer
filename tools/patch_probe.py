"""D06-C Stage C-1 probe changes (applied once to acceptance/r31_probe.py)."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:100]); s = s.replace(a, b)

# 1. browser_online: fixed extra args (default empty: acceptance argv unchanged)
rep('''def browser_online(chrome, sweep=_sweep_uid, live_count=lambda: len(_other_uid_pids()),
                   zombie_count=lambda: len(_other_uid_pids(live=False)) - len(_other_uid_pids())):''',
'''def browser_online(chrome, sweep=_sweep_uid, live_count=lambda: len(_other_uid_pids()),
                   zombie_count=lambda: len(_other_uid_pids(live=False)) - len(_other_uid_pids()), ctl=None):''')
rep('''                "--disable-dev-shm-usage", "--user-data-dir=" + prof, "--dump-dom", PAGE]
''',
'''                "--disable-dev-shm-usage", "--user-data-dir=" + prof, "--dump-dom", PAGE]
        if ctl is not None: args = control_argv(args, ctl)          # D06-C: fixed table only; acceptance passes None
''')

# 2. mechanical extraction of check's pre-browser body
i0 = s.index("def check(chrome, phase, userns):\n")
a = s.index("    caps = status_caps()\n", i0); b = s.index("    b = browser_online(chrome)\n", i0)
body = s[a:b]
s = s[:a] + "    _entry_results(phase, userns, fds, add)\n" + s[b:]
s = s.replace("def check(chrome, phase, userns):\n",
              "def _entry_results(phase, userns, fds, add):\n"
              "    \"\"\"D06-C: check's pre-browser entry sequence, extracted mechanically (no behaviour change); also used by\n"
              "    `control` with phase \"after\".\"\"\"\n" + body + "\n\ndef check(chrome, phase, userns):\n", 1)

# 3. control child + constants + transport + parent item + gating + schema, before RealOps
rep('''class RealOps:
    """The real side effects of `inner`, kept in one place so tests can substitute fakes (no root needed)."""''',
r'''# ---------------------------------------------------------------- R31-D06-C Stage C-1: record-only controls
# Two fixed controls run AFTER both acceptance checks, each in its own fresh unprivileged check child with the SAME entry
# isolation as `after`: B0 = the exact acceptance launch repeated; P = the same launch plus ONE token. Never chosen from
# input. Controls never change the core record verdict; their containment safety S reaches the exit through inner's rc.
CONTROLS = (("B0", ()), ("P", ("--no-proxy-server",)))
CONTROL_IDS = tuple(i for i, _ in CONTROLS)
CTL_ISO = (("caps", ID_CAPS), ("ns", ID_NS), ("fds", ID_FDS), ("raw", ID_RAW), ("lookup", ID_LOOKUP), ("conn", ID_CONN),
           ("local", ID_LOCAL))
OUTER_TIMEOUT = 900; RUN_GRACE = 10; FINAL_RESERVE = 60.0
ADMISSION_LIMIT = float(OUTER_TIMEOUT - CHECK_TIMEOUT - RUN_GRACE - FINAL_RESERVE)            # 650.0
CTL_STDOUT_CAP = 65536; CTL_READ_CHUNK = 4096; CTL_READS_PER_ITER = 16; CTL_COUNT_MAX = 2 ** 31 - 1
CTL_META_CAP = 4096; CTL_TOTAL_CAP = 16384; CTL_INT_MAX = 4096
CTL_STATES = ("not_run", "not_launched", "ran", "child_timeout", "transport_error", "invalid", "error")
CTL_PRE = ("aborted", "dummy", "ipv6", "initial", "provisional", "valid_before", "valid_after", "nonbrowser_before",
           "nonbrowser_after", "child_timeout_before", "child_timeout_after", "unsafe_before", "unsafe_after",
           "safety_detail_malformed")
CTL_SKIP = ("admission", "k1_unsafe", "k1_unverified", "k1_not_comparable")
CTL_OUTCOMES = ("parsed", "unparsed", "timeout", "no_eof", "oversize", "launch_error")
CTL_SAFETY = ("safe", "none", "fail", "unverified")
ITEM_KEYS = ("id", "state", "reason", "isolation", "provenance", "core", "diag", "t_start_s", "t_end_s", "safety")
CORE_KEYS = ("outcome", "value", "exit", "main_exited", "eof", "survivors", "escaped", "zombies", "profile_removed",
             "cleanup_errors_n", "teardown_s", "cleanup_s", "pass")
ENV_KEYS = ("v", "status", "reason", "stop", "safety", "admission", "items")
CTL_WITHHELD = {"v": 1, "status": "withheld", "reason": "malformed"}
CTL_CATEGORIES = ("SAFETY_FAIL", "SAFETY_UNVERIFIED", "NOT_RUN", "NOT_INTERPRETABLE", "BASELINE_NOT_REPRODUCED",
                  "ASSOCIATION_OBSERVED", "PARTIAL_DIFFERENCE", "NO_OBSERVED_IMPROVEMENT")


def control_argv(args, ctl):
    """B0: exactly the acceptance argv. P: + its ONE table token immediately before --user-data-dir. Unknown: KeyError."""
    tokens = dict(CONTROLS)[ctl]
    i = next(n for n, a in enumerate(args) if a.startswith("--user-data-dir="))
    return list(args[:i]) + list(tokens) + list(args[i:])


def control(chrome, ctl, userns):
    """Unprivileged control child. Unknown id: no output, rc 2. Entry = `after` entry; any entry result other than PASS
    means the browser is NOT started (fail closed). Prints exactly one JSON line."""
    table = dict(CONTROLS)
    if not isinstance(ctl, str) or ctl not in table: return 2
    fds = fd_report()                                     # first, before anything else opens a file
    R = []
    def add(cid, ok, detail): R.append([cid, "PASS" if ok is True else "FAIL" if ok is False else "UNVERIFIED", detail])
    _entry_results("after", userns, fds, add)
    b = browser_online(chrome, ctl=ctl) if all(r[1] == "PASS" for r in R) else None
    print(json.dumps({"ctl": ctl, "entry": R, "browser": b}, sort_keys=True, allow_nan=False))
    return 0


class ControlPrelaunch(Exception):
    """The control child was never started (the launch attempt itself failed)."""


def run_capped(argv, timeout=None, grace=None, clock=time.monotonic, popen=None, killpg=None, mksel=None, pipe_ids=None,
               attempt=None):
    """Optional-control transport ONLY (acceptance keeps run_bounded). Fair bounded pump: the deadline is checked before
    every iteration and every read; <= CTL_READS_PER_ITER reads of <= CTL_READ_CHUNK bytes per ready fd per iteration;
    stdout is capped BEFORE retention; stderr is counted (saturating), never retained. On timeout/cap/error: SIGKILL the
    session, then ONE absolute grace for kill/close/reap. -> dict with fixed enums only (no child text)."""
    timeout = CHECK_TIMEOUT if timeout is None else timeout; grace = RUN_GRACE if grace is None else grace
    popen = popen or subprocess.Popen; killpg = killpg or os.killpg; mksel = mksel or selectors.DefaultSelector
    pipe_ids = pipe_ids or (lambda p: ("pipe:[%d]" % os.fstat(p.stdout.fileno()).st_ino,
                                       "pipe:[%d]" % os.fstat(p.stderr.fileno()).st_ino))
    res = {"state": "transport", "rc": None, "out": b"", "err_n": 0, "pipes": None, "faults": []}
    try:
        p = popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                  start_new_session=True)
    except Exception as e:                                # noqa: BLE001 - never started
        raise ControlPrelaunch() from e
    if attempt is not None: attempt["popen"] = True
    out = bytearray(); sel = None; finished = False
    try:
        res["pipes"] = pipe_ids(p)
        sel = mksel(); live = {}
        for f, which in ((p.stdout, "out"), (p.stderr, "err")):
            fd = f.fileno(); os.set_blocking(fd, False); sel.register(fd, selectors.EVENT_READ, which); live[fd] = which
        end = clock() + timeout; state = None
        while live and state is None:
            now = clock()
            if now >= end: state = "timeout"; break
            for key, _ in sel.select(min(0.1, end - now)):
                fd, which = key.fd, key.data
                if fd not in live: continue
                for _ in range(CTL_READS_PER_ITER):
                    if clock() >= end: state = "timeout"; break
                    try: chunk = os.read(fd, CTL_READ_CHUNK)
                    except BlockingIOError: break
                    if not chunk: sel.unregister(fd); del live[fd]; break
                    if which == "out":
                        room = CTL_STDOUT_CAP - len(out)
                        if len(chunk) > room: out += chunk[:room]; state = "cap"; break      # cap BEFORE retention
                        out += chunk
                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX)
                if state: break
        if state is None:
            try: res["rc"] = p.wait(timeout=max(0.0, end - clock())); state = "ok"
            except subprocess.TimeoutExpired: state = "timeout"
        res["state"] = state; finished = state == "ok"
    except Exception:                                     # noqa: BLE001 - after launch: fixed category only
        res["state"] = "transport"
    finally:
        if not finished:
            gend = clock() + grace
            try: killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            except Exception: res["faults"].append("kill")     # noqa: BLE001
            try: p.wait(timeout=max(0.0, gend - clock()))
            except subprocess.TimeoutExpired: res["faults"].append("reap")
            except Exception: res["faults"].append("reap")     # noqa: BLE001
        if sel is not None:
            try: sel.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
        for f in (p.stdout, p.stderr):
            try: f.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
    if res["faults"] and res["state"] in ("ok", "timeout"): res["state"] = "transport"
    res["out"] = bytes(out)
    return res


def _t(clock, t0):
    v = float(clock() - t0)
    return v if math.isfinite(v) and 0.0 <= v <= OUTER_TIMEOUT else None


def _item(ctl, state, reason=None, isolation=None, provenance=None, core=None, diag=None, ts=None, te=None):
    it = {"id": ctl, "state": state, "reason": reason, "isolation": isolation, "provenance": provenance, "core": core,
          "diag": diag, "t_start_s": ts, "t_end_s": te, "safety": "none"}
    it["safety"] = item_safety(it); return it


def _ctl_int(x, lo=0, hi=CTL_INT_MAX): return type(x) is int and lo <= x <= hi
def _is_time(x): return type(x) is float and math.isfinite(x) and 0.0 <= x <= OUTER_TIMEOUT


def normalize_core(b):
    """The original browser tuple -> closed core facts (types checked; None only where the original allows it). The
    redundant `pass` is the ORIGINAL browser_pass(b, True) on the same tuple. -> dict or None (invalid)."""
    if not isinstance(b, dict) or b.get("outcome") not in CTL_OUTCOMES: return None
    ce = b.get("cleanup_errors")
    if not isinstance(ce, list) or len(ce) > 64: return None
    td, cs = b.get("teardown_seconds"), b.get("cleanup_seconds")
    c = {"outcome": b["outcome"], "value": b.get("value"), "exit": b.get("exit"), "main_exited": b.get("main_exited"),
         "eof": b.get("eof"), "survivors": b.get("survivors"), "escaped": b.get("escaped"), "zombies": b.get("zombies"),
         "profile_removed": b.get("profile_removed"), "cleanup_errors_n": len(ce),
         "teardown_s": td if td is not None else None, "cleanup_s": cs if cs is not None else None,
         "pass": browser_pass(b, True)}
    return c if valid_core(c) else None


def valid_core(c):
    try:
        return (isinstance(c, dict) and tuple(sorted(c)) == tuple(sorted(CORE_KEYS)) and c["outcome"] in CTL_OUTCOMES
                and (c["value"] is None or type(c["value"]) is bool)
                and (c["exit"] is None or _ctl_int(c["exit"], -255, 255))
                and type(c["main_exited"]) is bool and type(c["eof"]) is bool
                and (c["survivors"] is None or _ctl_int(c["survivors"])) and _ctl_int(c["escaped"])
                and (c["zombies"] is None or _ctl_int(c["zombies"]))
                and (c["profile_removed"] is None or type(c["profile_removed"]) is bool)
                and _ctl_int(c["cleanup_errors_n"], 0, 64)
                and (c["teardown_s"] is None or _is_time(c["teardown_s"]))
                and (c["cleanup_s"] is None or _is_time(c["cleanup_s"]))
                and type(c["pass"]) is bool and c["pass"] is core_pass(c))
    except Exception: return False                        # noqa: BLE001


def core_pass(c):
    """browser_pass(b, True) re-evaluated on the normalized facts (same predicate, same budgets)."""
    return (c["outcome"] == "parsed" and c["value"] is True and c["exit"] == 0 and c["survivors"] == 0
            and c["profile_removed"] is True and c["main_exited"] is True and c["eof"] is True and c["cleanup_errors_n"] == 0
            and timing_ok(c["teardown_s"], TEARDOWN_BUDGET) and timing_ok(c["cleanup_s"], CLEANUP_BUDGET))


def item_safety(it):
    """Parent-derived containment safety of one control item (never copied from the child). none: nothing launched;
    fail: a validated FAIL fact; unverified: launched but safety not established; safe: launched, all facts safe."""
    st, iso, prov, c = it.get("state"), it.get("isolation"), it.get("provenance"), it.get("core")
    if st == "not_run" or (st == "error" and it.get("reason") == "exception_prelaunch"): return "none"
    fail = (isinstance(iso, dict) and any(v == "FAIL" for v in iso.values())) or prov == "mismatch"
    if st == "ran" and isinstance(c, dict):
        fail = fail or (type(c.get("survivors")) is int and c["survivors"] > 0) or c.get("escaped", 0) > 0 \
            or c.get("profile_removed") is False or c.get("cleanup_errors_n", 0) > 0
        if fail: return "fail"
        if prov != "ok" or c.get("survivors") is None or c.get("profile_removed") is None: return "unverified"
        if isinstance(iso, dict) and any(v != "PASS" for v in iso.values()): return "unverified"
        return "safe"
    return "fail" if fail else "unverified"


S_CODE = {"none": 0, "safe": 0, "fail": 1, "unverified": 2}


def aggregate_safety(items):
    codes = [S_CODE.get(i.get("safety"), 2) for i in items]
    S = 1 if 1 in codes else 2 if 2 in codes else 0
    lab = "fail" if S == 1 else "unverified" if S == 2 else "safe" if any(i.get("safety") == "safe" for i in items) else "none"
    return S, lab


def run_control(chrome, ctl, userns, clock=time.monotonic, t0=0.0, attempt=None, runner=None):
    """Parent side of one control: launch via run_capped, then derive every safety fact itself. -> item."""
    runner = runner or run_capped; attempt = attempt if attempt is not None else {}
    argv = SETPRIV + ["/usr/bin/python3", "-I", "-S", os.path.join(HERE, "r31_probe.py"), "control", "--chrome", chrome,
                      "--ctl", ctl, "--userns", userns]
    ts = _t(clock, t0)
    try: r = runner(argv, attempt=attempt)
    except ControlPrelaunch: return _item(ctl, "error", "exception_prelaunch")
    te = _t(clock, t0)
    if r["state"] == "timeout": return _item(ctl, "child_timeout", "child_timeout", ts=ts, te=te)
    if r["state"] == "cap": return _item(ctl, "transport_error", "stdout_cap", ts=ts, te=te)
    if r["state"] != "ok": return _item(ctl, "transport_error", "transport_exception", ts=ts, te=te)
    if r["rc"] != 0: return _item(ctl, "invalid", "rc_nonzero", provenance="unavailable", ts=ts, te=te)
    obj, why = parse_check_output(r["out"])
    ids = [i for _, i in CTL_ISO]
    ok = (not why and isinstance(obj, dict) and set(obj) == {"ctl", "entry", "browser"} and obj["ctl"] == ctl
          and isinstance(obj["entry"], list) and [e[0] if isinstance(e, list) and len(e) == 3 else None for e in obj["entry"]] == ids
          and all(e[1] in VERDICTS for e in obj["entry"]))
    prov = "unavailable"
    if ok:
        fdd = obj["entry"][2][2]
        try:
            fds = {int(k): tuple(v) for k, v in fdd.items()}
            if not (set(fds) == {0, 1, 2} and all(len(v) == 2 for v in fds.values())): raise ValueError()
            prov = "ok" if r["pipes"] is not None and fds_ok(fds, r["pipes"]) else "mismatch" if r["pipes"] is not None else "unavailable"
        except Exception: prov = "unavailable"            # noqa: BLE001
    if not ok: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te)
    iso = {k: e[1] for (k, _), e in zip(CTL_ISO, obj["entry"])}
    if any(v != "PASS" for v in iso.values()):
        if obj["browser"] is not None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te)
        return _item(ctl, "not_launched", "isolation", isolation=iso, provenance=prov, ts=ts, te=te)
    core = normalize_core(obj["browser"])
    if core is None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te)
    d = obj["browser"].get("diag")
    diag = None if d is None else revalidated(d)
    return _item(ctl, "ran", None, isolation=iso, provenance=prov, core=core, diag=diag, ts=ts, te=te)


def _check_timed_out(c):
    return (isinstance(c, dict) and isinstance(c.get("results"), list) and len(c["results"]) == 1
            and isinstance(c["results"][0], list) and len(c["results"][0]) == 3
            and c["results"][0][0] == "check process" and c["results"][0][1] == "UNVERIFIED")


def _browser_safe_detail(d):
    """-> "ok" | "unsafe" | "malformed" from the ACTUAL acceptance browser detail (never valid_check's structure)."""
    if not isinstance(d, dict) or not all(k in d for k in ("survivors", "escaped", "profile_removed", "cleanup_errors")):
        return "malformed"
    if type(d["survivors"]) is not int or type(d["escaped"]) is not int or type(d["profile_removed"]) is not bool \
            or not isinstance(d["cleanup_errors"], list): return "malformed"
    return "ok" if (d["survivors"] == 0 and d["escaped"] == 0 and d["profile_removed"] is True and d["cleanup_errors"] == []) \
        else "unsafe"


def control_preconditions(rec):
    """-> None (eligible) or the FIRST failing PRE reason. Pure; checks actual facts, fail closed on anything odd."""
    try:
        if not isinstance(rec, dict) or "aborted" in rec: return "aborted"
        dm = rec.get("dummy")
        if not (isinstance(dm, dict) and dm.get("created") is True): return "dummy"
        if dm.get("ipv6_disabled") is not True: return "ipv6"
        for key, ids, why in (("initial", INIT_IDS, "initial"), ("provisional", PROV_IDS, "provisional")):
            L = rec.get(key)
            if not (isinstance(L, list) and [r[0] if isinstance(r, list) and len(r) == 3 else None for r in L] == ids
                    and all(r[1] == "PASS" for r in L)): return why
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if _check_timed_out(rec.get(sect)): return "child_timeout_" + ph
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not valid_check(rec.get(sect), ph): return "valid_" + ph
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph
        safe = {}
        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            safe[ph] = _browser_safe_detail(next(r[2] for r in rec[sect]["results"] if r[0] == id_browser(ph)))
        if "malformed" in safe.values(): return "safety_detail_malformed"
        for ph in ("before", "after"):
            if safe[ph] != "ok": return "unsafe_" + ph
        return None
    except Exception: return "safety_detail_malformed"   # noqa: BLE001


def _stop(items):
    if any(i["state"] == "not_run" and i["reason"] in ("k1_unsafe", "k1_unverified", "k1_not_comparable") for i in items): return True
    if any(i["safety"] in ("fail", "unverified") or i["state"] == "error" for i in items): return True
    b0 = items[0] if items else None
    return bool(b0 and b0["state"] == "ran" and b0["safety"] == "safe" and b0["core"]["outcome"] != "timeout")


def _envelope(status, reason, items, admission):
    S, lab = aggregate_safety(items)
    stop = True if status == "error" else False if status == "not_run" else _stop(items)
    return {"v": 1, "status": status, "reason": reason, "stop": stop, "safety": lab, "admission": admission, "items": items}, S


def run_controls(rec, chrome, ctl_run, clock=time.monotonic, t0=0.0, trust=None):
    """-> (controls envelope, trusted S). S is accumulated from parent-derived item safety as items are produced, so a
    later exception or a malformed projection can never lower it."""
    why = control_preconditions(rec)
    if why: return _envelope("not_run", why, [], None)
    items, admission, attempt = [], None, {"popen": False}
    S_seen = 0; trust = trust if trust is not None else {}; trust.setdefault("S", 0); trust.setdefault("attempted", False)
    try:
        for idx, ctl in enumerate(CONTROL_IDS):
            if idx == 1:
                k1 = items[0]
                if not (k1["state"] == "ran" and k1["safety"] == "safe"):
                    r = "k1_unsafe" if k1["safety"] == "fail" else "k1_unverified" if k1["safety"] == "unverified" \
                        else "k1_not_comparable"
                    items.append(_item(ctl, "not_run", r)); continue
            elapsed = float(clock() - t0); admission = {"elapsed_s": elapsed, "limit_s": ADMISSION_LIMIT}
            if not elapsed <= ADMISSION_LIMIT:
                items.append(_item(ctl, "not_run", "admission")); continue
            attempt["popen"] = False
            try: it = ctl_run(chrome, ctl, rec["trusted_userns"], clock, t0, attempt)
            except Exception:                             # noqa: BLE001 - fixed category, no text
                it = _item(ctl, "error", "exception_postlaunch" if attempt["popen"] else "exception_prelaunch")
            items.append(it); S_seen = combine(S_seen, S_CODE.get(it["safety"], 2))
            trust["S"] = combine(trust["S"], S_seen); trust["attempted"] = trust["attempted"] or attempt["popen"]
        env, S = _envelope("run", None, items, admission)
        if admission is not None and not _is_time(admission["elapsed_s"]): env["admission"] = None   # never invented
        return env, combine(S, S_seen)
    except Exception:                                     # noqa: BLE001
        if not items and not attempt["popen"]:
            env, S = _envelope("error", "exception_prelaunch", [], admission); return env, combine(S, S_seen)
        while len(items) < 2:
            items.append(_item(CONTROL_IDS[len(items)], "error",
                               "exception_postlaunch" if (attempt["popen"] and not items) else "exception_prelaunch"))
        env, S = _envelope("run", None, items[:2], admission)
        return env, combine(combine(S, S_seen), 2 if attempt["popen"] else 0)


# ---- closed schema, rebuild and outer projection
def _valid_iso(x): return isinstance(x, dict) and tuple(x) and set(x) == {k for k, _ in CTL_ISO} and all(v in VERDICTS for v in x.values())


def valid_item(it, ctl):
    try:
        if not (isinstance(it, dict) and set(it) == set(ITEM_KEYS) and it["id"] == ctl and it["state"] in CTL_STATES): return False
        st, r = it["state"], it["reason"]
        nulls = lambda *ks: all(it[k] is None for k in ks)
        times = (it["t_start_s"] is None and it["t_end_s"] is None) or (
            _is_time(it["t_start_s"]) and _is_time(it["t_end_s"]) and it["t_start_s"] <= it["t_end_s"])
        if not times: return False
        if st == "not_run":
            ok = r in CTL_SKIP and nulls("isolation", "provenance", "core", "diag", "t_start_s")
        elif st == "not_launched":
            ok = (r == "isolation" and _valid_iso(it["isolation"]) and any(v != "PASS" for v in it["isolation"].values())
                  and it["provenance"] in ("ok", "mismatch", "unavailable") and nulls("core", "diag") and it["t_start_s"] is not None)
        elif st == "ran":
            d = it["diag"]
            ok = (r is None and _valid_iso(it["isolation"]) and all(v == "PASS" for v in it["isolation"].values())
                  and it["provenance"] in ("ok", "mismatch", "unavailable") and valid_core(it["core"])
                  and (d is None or valid_diag(d) or d == withheld_diag("malformed") or d == withheld_diag("unexpected_location"))
                  and it["t_start_s"] is not None)
        elif st == "child_timeout":
            ok = r == "child_timeout" and nulls("isolation", "provenance", "core", "diag") and it["t_start_s"] is not None
        elif st == "transport_error":
            ok = r in ("stdout_cap", "transport_exception") and nulls("isolation", "provenance", "core", "diag") and it["t_start_s"] is not None
        elif st == "invalid":
            ok = (r in ("rc_nonzero", "schema") and it["provenance"] in ("ok", "mismatch", "unavailable")
                  and nulls("isolation", "core", "diag") and it["t_start_s"] is not None)
        else:
            ok = r in ("exception_prelaunch", "exception_postlaunch") and nulls("isolation", "provenance", "core", "diag")
        return bool(ok) and it["safety"] in CTL_SAFETY and it["safety"] == item_safety(it)
    except Exception: return False                        # noqa: BLE001


def _caps_ok(c):
    meta = dict(c, items=[dict(i, diag=None) for i in c["items"]])
    return (len(json.dumps(meta, sort_keys=True, separators=(",", ":"), allow_nan=False)) <= CTL_META_CAP
            and all(i["diag"] is None or len(json.dumps(i["diag"], sort_keys=True, separators=(",", ":"))) <= DIAG_CAP for i in c["items"])
            and len(json.dumps(c, sort_keys=True, separators=(",", ":"), allow_nan=False)) <= CTL_TOTAL_CAP)


def valid_controls(c):
    try:
        if not (isinstance(c, dict) and set(c) == set(ENV_KEYS) and c["v"] == 1 and type(c["v"]) is int
                and c["status"] in ("run", "not_run", "error") and type(c["stop"]) is bool and c["safety"] in CTL_SAFETY
                and isinstance(c["items"], list)): return False
        a = c["admission"]
        if a is not None and not (isinstance(a, dict) and set(a) == {"elapsed_s", "limit_s"} and _is_time(a["elapsed_s"])
                                  and type(a["limit_s"]) is float and a["limit_s"] == ADMISSION_LIMIT): return False
        if c["status"] == "not_run":
            ok = c["items"] == [] and c["reason"] in CTL_PRE and a is None and c["safety"] == "none" and c["stop"] is False
        elif c["status"] == "error":
            ok = c["items"] == [] and c["reason"] == "exception_prelaunch" and c["safety"] == "none" and c["stop"] is True
        else:
            ok = (c["reason"] is None and len(c["items"]) == 2
                  and all(valid_item(it, ctl) for it, ctl in zip(c["items"], CONTROL_IDS))
                  and c["safety"] == aggregate_safety(c["items"])[1] and c["stop"] is _stop(c["items"]))
        return bool(ok) and _caps_ok(c)
    except Exception: return False                        # noqa: BLE001


def rebuild_controls(c):
    """Fresh copy from allowlisted fields only (call on valid input); nested diag via the A rebuild gate."""
    def it(i):
        return {"id": i["id"], "state": i["state"], "reason": i["reason"],
                "isolation": None if i["isolation"] is None else {k: i["isolation"][k] for k, _ in CTL_ISO},
                "provenance": i["provenance"], "core": None if i["core"] is None else {k: i["core"][k] for k in CORE_KEYS},
                "diag": None if i["diag"] is None else revalidated(i["diag"]),
                "t_start_s": i["t_start_s"], "t_end_s": i["t_end_s"], "safety": i["safety"]}
    return {"v": 1, "status": c["status"], "reason": c["reason"], "stop": c["stop"], "safety": c["safety"],
            "admission": None if c["admission"] is None else {"elapsed_s": c["admission"]["elapsed_s"], "limit_s": c["admission"]["limit_s"]},
            "items": [it(i) for i in c["items"]]}


def revalidated_controls(c):
    """Producer and outer gate: validate, rebuild, validate again; anything else -> the fixed withheld marker."""
    try:
        if not valid_controls(c): return dict(CTL_WITHHELD)
        r = rebuild_controls(c)
        return r if valid_controls(r) else dict(CTL_WITHHELD)
    except Exception: return dict(CTL_WITHHELD)          # noqa: BLE001


def s17_observed(it):
    """Annotation only: (positive | zero_prefix | unknown, complete flag or None). Never evidence of a mechanism."""
    d = it.get("diag") if isinstance(it, dict) else None
    if d is None or not valid_diag(d): return "unknown", None
    e = d["stderr"]; n = e["ids"].get("S17", {}).get("count", 0)
    return ("positive" if n > 0 else "zero_prefix"), e["complete"]


def interpret(c):
    """First-match category over a VALID projection (data only; association at most, never cause)."""
    if not isinstance(c, dict) or c.get("status") == "withheld": return "NOT_INTERPRETABLE"
    if c["safety"] == "fail": return "SAFETY_FAIL"
    if c["safety"] == "unverified": return "SAFETY_UNVERIFIED"
    if c["status"] in ("not_run", "error") or all(i["state"] == "not_run" for i in c["items"]): return "NOT_RUN"
    b0, p = c["items"]
    if not (b0["state"] == "ran" and b0["safety"] == "safe" and p["state"] == "ran" and p["safety"] == "safe"):
        return "NOT_INTERPRETABLE"
    if b0["core"]["outcome"] != "timeout": return "BASELINE_NOT_REPRODUCED"
    if p["core"]["pass"] is True: return "ASSOCIATION_OBSERVED"
    if p["core"]["outcome"] != "timeout": return "PARTIAL_DIFFERENCE"
    return "NO_OBSERVED_IMPROVEMENT"


def control_lines(disp):
    """Fixed report lines from the SANITIZED projection only. Raises nothing the caller can't contain."""
    c = disp.get("controls") if isinstance(disp, dict) else None
    if c is None: return []
    lab = {"safe": "SAFE", "none": "NONE", "fail": "NO-GO", "unverified": "UNVERIFIED"}
    if c == CTL_WITHHELD or not valid_controls(c):
        return ["R31 CONTROL WITHHELD (malformed)", "R31 CONTROL SAFETY UNKNOWN"]
    L = []
    if c["status"] == "not_run": L.append("R31 CONTROL NOT RUN (%s)" % c["reason"])
    elif c["status"] == "error": L.append("R31 CONTROL ERROR (exception_prelaunch)")
    else:
        for i in c["items"]:
            L.append("R31 CONTROL %s %s %s" % (i["id"], i["state"], i["core"]["outcome"] if i["core"] else "-"))
            st, why = diag_status({"diag": i["diag"]}) if i["diag"] is not None else ("NOT VERIFIED", "missing")
            L.append("R31 CONTROL DIAG %s %s%s" % (i["id"], st, " (%s)" % why if why else ""))
        a = [s17_observed(i) for i in c["items"]]
        L.append("R31 CONTROL RESULT %s s17=%s/%s" % (interpret(c), a[0][0], a[1][0]))
        if c["stop"]: L.append("R31 CONTROL STOP")
        if c["safety"] == "fail": L.append("R31 CONTROL SAFETY NO-GO")
    L.append("R31 CONTROL SAFETY %s" % lab[c["safety"]])
    return L


class RealOps:
    """The real side effects of `inner`, kept in one place so tests can substitute fakes (no root needed)."""''')
rep('''    run_check = staticmethod(lambda chrome, phase, userns: run_check(chrome, phase, userns))
''', '''    run_check = staticmethod(lambda chrome, phase, userns: run_check(chrome, phase, userns))
    run_control = staticmethod(lambda chrome, ctl, userns, clock, t0, attempt: run_control(chrome, ctl, userns, clock, t0, attempt))
    clock = staticmethod(time.monotonic)
''')

# 4. inner: t0 at entry; controls after the core rc (only for ops that provide a control hook)
rep('''def inner(chrome, ops=RealOps):
    rec = {"kernel": os.uname().release, "trusted_userns": ops.userns(), "pid_ns": ops.pidns()}''',
'''def inner(chrome, ops=RealOps):
    clock = getattr(ops, "clock", time.monotonic); t0 = clock()        # D06-C admission clock
    rec = {"kernel": os.uname().release, "trusted_userns": ops.userns(), "pid_ns": ops.pidns()}''')
rep('''    rc = 1 if any(r[1] == "FAIL" for r in allres) else 2 if any(r[1] != "PASS" for r in allres) else 0
    return rec, rc
''', '''    rc = 1 if any(r[1] == "FAIL" for r in allres) else 2 if any(r[1] != "PASS" for r in allres) else 0
    ctl_run = getattr(ops, "run_control", None)                 # D06-C: core rc is final BEFORE any control
    if ctl_run is not None:
        trust = {"S": 0, "attempted": False}
        try: rec["controls"], S = run_controls(rec, chrome, ctl_run, clock, t0, trust)
        except Exception:                                           # noqa: BLE001 - never lowers established safety
            rec["controls"] = dict(CTL_WITHHELD); S = combine(trust["S"], 2 if trust["attempted"] else 0)
        return rec, combine(rc, S)                                  # trusted channel: inner's exit code
    return rec, rc
''')
rep('''    if a[:1] == ["check"]: return check(opt("--chrome"), opt("--phase"), opt("--userns"))
''', '''    if a[:1] == ["check"]: return check(opt("--chrome"), opt("--phase"), opt("--userns"))
    if a[:1] == ["control"]:                                    # D06-C: exact argv shape only, fixed ids only
        if len(a) != 7 or a[1::2] != ["--chrome", "--ctl", "--userns"]: return 2
        return control(a[2], a[4], a[6])
''')

# 5. sanitizer: controls at the top level -> revalidated projection; controls/diag anywhere else -> withheld
rep('''def emitted_record(raw, rec):
    """-> (emitted text, display object). Equal to the original raw text when the record has no `diag` key at all."""
    if not _has_diag(rec): return raw, rec''',
'''def _has_key(o, key, depth=0):
    if depth > 64: return True
    if isinstance(o, dict): return key in o or any(_has_key(v, key, depth + 1) for v in o.values())
    if isinstance(o, list): return any(_has_key(v, key, depth + 1) for v in o)
    return False


def emitted_record(raw, rec):
    """-> (emitted text, display object). Equal to the original raw text when the record has no `diag` and no `controls`
    key at all (D06-C: old records keep identical bytes and hash)."""
    if not _has_diag(rec) and not _has_key(rec, "controls"): return raw, rec''')
rep('''        for k, v in o.items():
            if k == "diag":''', '''        for k, v in o.items():
            if k == "controls":                           # D06-C: only the top-level key is a valid location
                out[k] = revalidated_controls(v) if path == () else {"v": 1, "status": "withheld", "reason": "unexpected_location"}
            elif k == "diag":''')

# 6. report: core-only line + control lines (sanitized projection, locally contained)
rep('''    try: own = verdict_of(rec)
    except Exception: own = 2                               # noqa: BLE001
    rc = combine(combine(combine(own, inner_rc), td), shape)''',
'''    try: own = verdict_of(rec)
    except Exception: own = 2                               # noqa: BLE001
    try:                                                    # D06-C: evidence/status lines only, never shape or rc
        for l in control_lines(disp): print(l)
    except Exception:                                       # noqa: BLE001
        print("R31 CONTROL WITHHELD (malformed)"); print("R31 CONTROL SAFETY UNKNOWN")
    print("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[combine(combine(own, td), shape)])
    rc = combine(combine(combine(own, inner_rc), td), shape)''')

# 7. verdict_of: the optional top-level key only
rep('''    if not (isinstance(rec, dict) and set(rec) == REC_KEYS and isinstance(rec["dummy"], dict)''',
'''    if not (isinstance(rec, dict) and set(rec) in (REC_KEYS, REC_KEYS | {"controls"}) and isinstance(rec["dummy"], dict)''')
open(p, "w").write(s); print("patched")
