"""D06-C C-1 Rev2 probe corrections (R01-R04), applied once to the Rev1 acceptance/r31_probe.py. Static text edits only."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:100]); s = s.replace(a, b)
def cut(start, end, new):
    """Replace the text from `start` (inclusive) up to `end` (exclusive), both unique."""
    global s
    assert s.count(start) == 1 and s.count(end) == 1, (start[:60], end[:60])
    i, j = s.index(start), s.index(end); assert i < j
    s = s[:i] + new + s[j:]

# ---- constants: admission_clock reason, closed facts key
rep('''CTL_SKIP = ("admission", "k1_unsafe", "k1_unverified", "k1_not_comparable")''',
    '''CTL_SKIP = ("admission", "admission_clock", "k1_unsafe", "k1_unverified", "k1_not_comparable")''')
rep('''ITEM_KEYS = ("id", "state", "reason", "isolation", "provenance", "core", "diag", "t_start_s", "t_end_s", "safety")''',
    '''ITEM_KEYS = ("id", "state", "reason", "isolation", "provenance", "core", "diag", "t_start_s", "t_end_s", "safety", "facts")
FACT_KEYS = ("isolation", "survivors", "escaped", "profile_removed", "cleanup_errors_n")      # Rev2 R01: closed safety facts
CTL_DRAIN_ITERS = 100                                     # Rev2 R03: hard bound (x 0.1 s select) within the 10 s grace''')

# ---- R03: transport (launch attempt marked BEFORE Popen; plain timeout only with verified EOF in the same grace)
cut('''class ControlPrelaunch(Exception):''', '''def _t(clock, t0):''', r'''class ControlPrelaunch(Exception):
    """Known unlaunched: the failure happened BEFORE Popen was invoked."""


def _drain_eof(fds, gend, clock, mksel):
    """Rev2 R03: bounded fair non-blocking discard reads until every fd reaches EOF or the (single, existing) grace ends.
    -> True only if EOF was verified on every fd. Nothing is retained."""
    live = set(fds)
    if not live: return True
    s = None
    try:
        s = mksel()
        for fd in live: s.register(fd, selectors.EVENT_READ)
        for _ in range(CTL_DRAIN_ITERS):
            if not live: break
            now = clock()
            if now >= gend: break
            for key, _ in s.select(min(0.1, gend - now)):
                for _ in range(CTL_READS_PER_ITER):
                    if clock() >= gend: break
                    try: ch = os.read(key.fd, CTL_READ_CHUNK)
                    except BlockingIOError: break
                    if not ch: s.unregister(key.fd); live.discard(key.fd); break
    except Exception: return False                        # noqa: BLE001
    finally:
        if s is not None:
            try: s.close()
            except Exception: pass                        # noqa: BLE001
    return not live


def run_capped(argv, timeout=None, grace=None, clock=time.monotonic, popen=None, killpg=None, mksel=None, pipe_ids=None,
               attempt=None):
    """Optional-control transport ONLY (acceptance keeps run_bounded). Fair bounded pump: the deadline is checked before
    every iteration and every read; <= CTL_READS_PER_ITER reads of <= CTL_READ_CHUNK bytes per ready fd per iteration;
    stdout is capped BEFORE retention; stderr is counted (saturating), never retained. On timeout/cap/error: SIGKILL the
    session, then ONE absolute grace for kill/reap/EOF-verification/close. -> dict with fixed enums only (no child text).
    Rev2 R03: the launch attempt is marked BEFORE Popen is invoked (a Popen exception propagates: attempted, unknown);
    a plain timeout is reported only when EOF was verified on every pipe within the grace (else fault open_writer)."""
    timeout = CHECK_TIMEOUT if timeout is None else timeout; grace = RUN_GRACE if grace is None else grace
    popen = popen or subprocess.Popen; killpg = killpg or os.killpg; mksel = mksel or selectors.DefaultSelector
    pipe_ids = pipe_ids or (lambda p: ("pipe:[%d]" % os.fstat(p.stdout.fileno()).st_ino,
                                       "pipe:[%d]" % os.fstat(p.stderr.fileno()).st_ino))
    if not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)): raise ControlPrelaunch()
    res = {"state": "transport", "rc": None, "out": b"", "err_n": 0, "pipes": None, "faults": []}
    if attempt is not None: attempt["popen"] = True       # BEFORE invocation: from here on, safety is unestablished
    p = popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
              start_new_session=True)
    out = bytearray(); sel = None; finished = False; live = {}
    try:
        res["pipes"] = pipe_ids(p)
        sel = mksel()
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
            if res["state"] == "timeout" and not _drain_eof(list(live), gend, clock, mksel):
                res["faults"].append("open_writer")       # evidence only: not proof of an escape, no cause implied
        if sel is not None:
            try: sel.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
        for f in (p.stdout, p.stderr):
            try: f.close()
            except Exception: res["faults"].append("close")    # noqa: BLE001
    if res["faults"] and res["state"] in ("ok", "timeout"): res["state"] = "transport"
    res["out"] = bytes(out)
    return res


''')

# ---- R01: closed facts on every item; safety derived only from facts + provenance + state
rep('''def _item(ctl, state, reason=None, isolation=None, provenance=None, core=None, diag=None, ts=None, te=None):
    it = {"id": ctl, "state": state, "reason": reason, "isolation": isolation, "provenance": provenance, "core": core,
          "diag": diag, "t_start_s": ts, "t_end_s": te, "safety": "none"}
    it["safety"] = item_safety(it); return it''',
'''def _null_facts(): return {k: None for k in FACT_KEYS}


def _derive_facts(isolation, core):
    """Facts implied by already-validated isolation/core (used when no separately extracted facts are given)."""
    f = _null_facts()
    if isinstance(isolation, dict): f["isolation"] = dict(isolation)
    if isinstance(core, dict):
        for k in ("survivors", "escaped", "profile_removed", "cleanup_errors_n"): f[k] = core.get(k)
    return f


def _item(ctl, state, reason=None, isolation=None, provenance=None, core=None, diag=None, ts=None, te=None, facts=None):
    it = {"id": ctl, "state": state, "reason": reason, "isolation": isolation, "provenance": provenance, "core": core,
          "diag": diag, "t_start_s": ts, "t_end_s": te, "safety": "none",
          "facts": facts if facts is not None else _derive_facts(isolation, core)}
    it["safety"] = item_safety(it); return it''')
rep('''    return c if valid_core(c) else None


def valid_core(c):''', '''    return c if valid_core(c) else None


def extract_facts(obj, ctl):
    """Rev2 R01: attributable safety facts, each validated ON ITS OWN (unrelated malformed fields never hide a validated
    adverse fact; nothing is clamped or invented). -> (attributable, facts, fd detail or None)."""
    f = _null_facts()
    if not (isinstance(obj, dict) and type(obj.get("ctl")) is str and obj["ctl"] == ctl): return False, f, None
    e, fdd = obj.get("entry"), None
    if (isinstance(e, list) and len(e) == len(CTL_ISO) and all(isinstance(x, list) and len(x) == 3 for x in e)
            and [x[0] for x in e] == [i for _, i in CTL_ISO] and all(x[1] in VERDICTS for x in e)):
        f["isolation"] = {k: x[1] for (k, _), x in zip(CTL_ISO, e)}; fdd = e[2][2]
    b = obj.get("browser")
    if isinstance(b, dict):
        if type(b.get("survivors")) is int and b["survivors"] >= 0: f["survivors"] = b["survivors"]
        if type(b.get("escaped")) is int and b["escaped"] >= 0: f["escaped"] = b["escaped"]
        if type(b.get("profile_removed")) is bool: f["profile_removed"] = b["profile_removed"]
        if isinstance(b.get("cleanup_errors"), list): f["cleanup_errors_n"] = len(b["cleanup_errors"])
    return True, f, fdd


def _provenance(fdd, pipes):
    try:
        fds = {int(k): tuple(v) for k, v in fdd.items()}
        if not (set(fds) == {0, 1, 2} and all(len(v) == 2 for v in fds.values())): return "unavailable"
        if pipes is None: return "unavailable"
        return "ok" if fds_ok(fds, pipes) else "mismatch"
    except Exception: return "unavailable"                # noqa: BLE001


def facts_safety(f, prov):
    """fail: any validated adverse fact (or provenance mismatch); safe: every fact present and safe; else unverified."""
    iso = f.get("isolation") if isinstance(f, dict) else None
    g = (lambda k: f.get(k)) if isinstance(f, dict) else (lambda k: None)
    fail = ((isinstance(iso, dict) and any(v == "FAIL" for v in iso.values())) or prov == "mismatch"
            or (type(g("survivors")) is int and g("survivors") > 0) or (type(g("escaped")) is int and g("escaped") > 0)
            or g("profile_removed") is False or (type(g("cleanup_errors_n")) is int and g("cleanup_errors_n") > 0))
    if fail: return "fail"
    safe = (isinstance(iso, dict) and len(iso) == len(CTL_ISO) and all(v == "PASS" for v in iso.values()) and prov == "ok"
            and g("survivors") == 0 and type(g("survivors")) is int and g("escaped") == 0 and type(g("escaped")) is int
            and g("profile_removed") is True and g("cleanup_errors_n") == 0 and type(g("cleanup_errors_n")) is int)
    return "safe" if safe else "unverified"


def valid_core(c):''')
rep('''                and type(c["pass"]) is bool and c["pass"] is core_pass(c))
    except Exception: return False                        # noqa: BLE001''',
'''                and type(c["pass"]) is bool and c["pass"] is core_pass(c)
                and (c["outcome"] == "launch_error" or (c["survivors"] is not None and c["profile_removed"] is not None)))
    except Exception: return False                        # noqa: BLE001''')
cut('''def item_safety(it):''', '''S_CODE = {"none": 0, "safe": 0, "fail": 1, "unverified": 2}''', '''def item_safety(it):
    """Parent-derived containment safety of one control item (never copied from the child). Rev2: ONLY the closed facts,
    the parent provenance and the state decide it. none: nothing launched; fail: a validated adverse fact; safe: every
    fact present and safe; otherwise unverified."""
    st = it.get("state")
    if st == "not_run" or (st == "error" and it.get("reason") == "exception_prelaunch"): return "none"
    return facts_safety(it.get("facts"), it.get("provenance"))


''')
rep('''S_CODE = {"none": 0, "safe": 0, "fail": 1, "unverified": 2}
''', '''S_CODE = {"none": 0, "safe": 0, "fail": 1, "unverified": 2}


def _trust_set(trust, ctl, code, final):
    """Rev2 R01 per-attempt trusted safety: provisional (attempted, unestablished = 2) -> final. A confirmed FAIL is
    irreversible; a final result is frozen; trust["S"] = strict aggregate (1 > 2 > 0) over the attempts."""
    A = trust.setdefault("attempts", {})
    a = A.get(ctl)
    if a is None: a = A[ctl] = {"stage": "provisional", "code": 2}
    if a["code"] == 1: pass
    elif code == 1: a["code"], a["stage"] = 1, "final"
    elif a["stage"] != "final": a["code"], a["stage"] = code, ("final" if final else "provisional")
    S = 0
    for v in A.values(): S = combine(S, v["code"])
    trust["S"] = S
''')

# ---- R01: run_control derives and REPORTS the attributable safety BEFORE normalization, diag handling and item build
cut('''def run_control(chrome, ctl, userns, clock=time.monotonic, t0=0.0, attempt=None, runner=None):''',
    '''def _check_timed_out(c):''', r'''def run_control(chrome, ctl, userns, clock=time.monotonic, t0=0.0, attempt=None, runner=None):
    """Parent side of one control: launch via run_capped, then derive every safety fact itself. -> item. Rev2: the
    attributable safety code is reported (attempt["report"]) as soon as it is derived, before anything else can fail."""
    runner = runner or run_capped; attempt = attempt if attempt is not None else {}
    report = attempt.get("report") or (lambda code, final: None)
    argv = SETPRIV + ["/usr/bin/python3", "-I", "-S", os.path.join(HERE, "r31_probe.py"), "control", "--chrome", chrome,
                      "--ctl", ctl, "--userns", userns]
    ts = _t(clock, t0)
    try: r = runner(argv, attempt=attempt)
    except ControlPrelaunch: report(0, True); return _item(ctl, "error", "exception_prelaunch")
    te = _t(clock, t0)
    if r["state"] == "timeout": report(2, True); return _item(ctl, "child_timeout", "child_timeout", ts=ts, te=te)
    if r["state"] == "cap": report(2, True); return _item(ctl, "transport_error", "stdout_cap", ts=ts, te=te)
    if r["state"] != "ok": report(2, True); return _item(ctl, "transport_error", "transport_exception", ts=ts, te=te)
    if r["rc"] != 0: report(2, True); return _item(ctl, "invalid", "rc_nonzero", provenance="unavailable", ts=ts, te=te)
    obj, why = parse_check_output(r["out"])
    attributable, facts, fdd = extract_facts(None if why else obj, ctl)
    prov = _provenance(fdd, r["pipes"]) if facts["isolation"] is not None else "unavailable"
    code = S_CODE[facts_safety(facts, prov)] if attributable else 2
    report(code, True)                                    # facts-first: BEFORE normalization, diag and item construction
    ok = attributable and not why and set(obj) == {"ctl", "entry", "browser"} and facts["isolation"] is not None
    if not ok: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
    iso = facts["isolation"]
    if any(v != "PASS" for v in iso.values()):
        if obj["browser"] is not None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
        return _item(ctl, "not_launched", "isolation", isolation=iso, provenance=prov, ts=ts, te=te, facts=facts)
    core = normalize_core(obj["browser"])
    if core is None: return _item(ctl, "invalid", "schema", provenance=prov, ts=ts, te=te, facts=facts)
    d = obj["browser"].get("diag")
    try: diag = None if d is None else revalidated(d)
    except Exception: diag = withheld_diag("malformed")  # noqa: BLE001 - evidence only, never a safety fact
    return _item(ctl, "ran", None, isolation=iso, provenance=prov, core=core, diag=diag, ts=ts, te=te, facts=facts)


''')

# ---- R02: stop semantics, admission (validated BEFORE launch), per-attempt trust, pair rules
cut('''def _stop(items):''', '''# ---- closed schema, rebuild and outer projection''', r'''def _stop(items):
    if any(i["state"] == "not_run" for i in items): return True          # any suppressed/refused control
    if any(i["safety"] in ("fail", "unverified") or i["state"] == "error" for i in items): return True
    b0 = items[0] if items else None
    return bool(b0 and b0["state"] == "ran" and b0["safety"] == "safe" and b0["core"]["outcome"] != "timeout")


def _envelope(status, reason, items, admission):
    S, lab = aggregate_safety(items)
    stop = True if status == "error" else False if status == "not_run" else _stop(items)
    return {"v": 1, "status": status, "reason": reason, "stop": stop, "safety": lab, "admission": admission, "items": items}, S


def _admit(clock, t0):
    """Rev2 R02: -> elapsed (finite float, 0..900) or None (invalid: wrong type, exception, nonfinite, negative, >900)."""
    try:
        now = clock()
        if type(now) is not float or type(t0) is not float: return None
        v = now - t0
        return v if (math.isfinite(v) and 0.0 <= v <= OUTER_TIMEOUT) else None
    except Exception: return None                         # noqa: BLE001


def run_controls(rec, chrome, ctl_run, clock=time.monotonic, t0=0.0, trust=None):
    """-> (controls envelope, trusted S). Trusted S is per-attempt (provisional before launch, final as soon as the
    parent derives it, confirmed FAIL irreversible) and kept in `trust`, so a later exception or a malformed projection
    can never lower it, and a verified safe attempt is not left at its provisional value."""
    trust = trust if trust is not None else {}
    trust.setdefault("S", 0); trust.setdefault("attempted", False); trust.setdefault("attempts", {})
    why = control_preconditions(rec)
    if why: return _envelope("not_run", why, [], None)[0], trust["S"]
    items, admission, attempt = [], None, {"popen": False}
    try:
        for idx, ctl in enumerate(CONTROL_IDS):
            if idx == 1:
                k1 = items[0]
                if not (k1["state"] == "ran" and k1["safety"] == "safe"):
                    r = "k1_unsafe" if k1["safety"] == "fail" else "k1_unverified" if k1["safety"] == "unverified" \
                        else "k1_not_comparable"
                    items.append(_item(ctl, "not_run", r)); continue
            elapsed = _admit(clock, t0)
            if elapsed is None:
                admission = None; items.append(_item(ctl, "not_run", "admission_clock")); continue
            admission = {"elapsed_s": elapsed, "limit_s": ADMISSION_LIMIT}
            if elapsed > ADMISSION_LIMIT:
                items.append(_item(ctl, "not_run", "admission")); continue
            attempt["popen"] = False
            _trust_set(trust, ctl, 2, False)              # provisional: attempted, safety not yet established
            attempt["report"] = (lambda c, f, ctl=ctl: _trust_set(trust, ctl, c, f))
            try: it = ctl_run(chrome, ctl, rec["trusted_userns"], clock, t0, attempt)
            except Exception:                             # noqa: BLE001 - fixed category, no text
                it = _item(ctl, "error", "exception_postlaunch" if attempt["popen"] else "exception_prelaunch")
            trust["attempted"] = trust["attempted"] or attempt["popen"]
            _trust_set(trust, ctl, S_CODE.get(it["safety"], 2), True)
            items.append(it)
        env, S = _envelope("run", None, items, admission)
        return env, trust["S"]
    except Exception:                                     # noqa: BLE001
        trust["attempted"] = trust["attempted"] or attempt["popen"]
        if not items and not attempt["popen"]:
            return _envelope("error", "exception_prelaunch", [], admission)[0], trust["S"]
        while len(items) < 2:
            items.append(_item(CONTROL_IDS[len(items)], "error",
                               "exception_postlaunch" if (attempt["popen"] and not items) else "exception_prelaunch"))
        return _envelope("run", None, items[:2], admission)[0], trust["S"]


def _pair_ok(items, a):
    """Rev2 R02 cross-item rules: K2 gate/skip reason and admission metadata = the latest actual check."""
    b0, p = items
    k1_ok = b0["state"] == "ran" and b0["safety"] == "safe"
    if b0["state"] == "not_run" and b0["reason"] not in ("admission", "admission_clock"): return False
    if p["state"] == "not_run" and p["reason"] in ("k1_unsafe", "k1_unverified", "k1_not_comparable"):
        want = "k1_unsafe" if b0["safety"] == "fail" else "k1_unverified" if b0["safety"] == "unverified" else "k1_not_comparable"
        if k1_ok or p["reason"] != want: return False
        latest = b0
    else:
        if not k1_ok: return False
        latest = p
    if latest["state"] == "not_run" and latest["reason"] == "admission_clock": return a is None
    if latest["state"] == "not_run" and latest["reason"] == "admission": return a is not None and a["elapsed_s"] > ADMISSION_LIMIT
    return a is not None and a["elapsed_s"] <= ADMISSION_LIMIT


''')

# ---- closed schema: facts validation (strict, equal to isolation/core where both exist)
rep('''def valid_item(it, ctl):
    try:''', '''def _valid_facts(it):
    f = it["facts"]
    if not (isinstance(f, dict) and set(f) == set(FACT_KEYS)): return False
    if not (f["isolation"] is None or _valid_iso(f["isolation"])): return False
    if not (f["survivors"] is None or _ctl_int(f["survivors"])) or not (f["escaped"] is None or _ctl_int(f["escaped"])): return False
    if not (f["profile_removed"] is None or type(f["profile_removed"]) is bool): return False
    if not (f["cleanup_errors_n"] is None or _ctl_int(f["cleanup_errors_n"], 0, 64)): return False
    st = it["state"]
    if st in ("not_run", "error", "child_timeout", "transport_error"): return all(v is None for v in f.values())
    if st == "not_launched":
        return f["isolation"] == it["isolation"] and all(f[k] is None for k in FACT_KEYS if k != "isolation")
    if st == "ran":
        c = it["core"]
        return (f["isolation"] == it["isolation"] and isinstance(c, dict)
                and all(f[k] == c[k] and type(f[k]) is type(c[k]) for k in ("survivors", "escaped", "profile_removed", "cleanup_errors_n")))
    return True                                           # invalid: any individually validated facts


def valid_item(it, ctl):
    try:''')
rep('''        return bool(ok) and it["safety"] in CTL_SAFETY and it["safety"] == item_safety(it)''',
    '''        return bool(ok) and _valid_facts(it) and it["safety"] in CTL_SAFETY and it["safety"] == item_safety(it)''')
rep('''            ok = (c["reason"] is None and len(c["items"]) == 2
                  and all(valid_item(it, ctl) for it, ctl in zip(c["items"], CONTROL_IDS))
                  and c["safety"] == aggregate_safety(c["items"])[1] and c["stop"] is _stop(c["items"]))''',
'''            ok = (c["reason"] is None and len(c["items"]) == 2
                  and all(valid_item(it, ctl) for it, ctl in zip(c["items"], CONTROL_IDS))
                  and _pair_ok(c["items"], a)
                  and c["safety"] == aggregate_safety(c["items"])[1] and c["stop"] is _stop(c["items"]))''')
rep('''                "diag": None if i["diag"] is None else revalidated(i["diag"]),''', '''                "diag": _diag_rebuild(i["diag"]),''')
rep('''                "t_start_s": i["t_start_s"], "t_end_s": i["t_end_s"], "safety": i["safety"]}''',
    '''                "t_start_s": i["t_start_s"], "t_end_s": i["t_end_s"], "safety": i["safety"],
                "facts": {"isolation": None if i["facts"]["isolation"] is None else {k: i["facts"]["isolation"][k] for k, _ in CTL_ISO},
                          **{k: i["facts"][k] for k in FACT_KEYS if k != "isolation"}}}''')

# ---- R04: diag-local outer rebuild (invalid diag -> fixed withheld marker; the validated rest is kept)
rep('''def revalidated_controls(c):
    """Producer and outer gate: validate, rebuild, validate again; anything else -> the fixed withheld marker."""
    try:
        if not valid_controls(c): return dict(CTL_WITHHELD)''',
'''def _diag_rebuild(d):
    """One permitted control diag through the existing A rebuild gate; any fault -> the fixed withheld marker."""
    if d is None: return None
    try: return revalidated(d)
    except Exception: return withheld_diag("malformed")  # noqa: BLE001


def _diag_local(c):
    """Rev2 R04: rebuild each item's diag independently; an invalid or unrebuildable diag becomes the fixed withheld
    marker (missing stays null). Everything else is left to the strict non-diag validation."""
    if not (isinstance(c, dict) and isinstance(c.get("items"), list)): return c
    out = dict(c); out["items"] = []
    for it in c["items"]:
        if isinstance(it, dict) and "diag" in it:
            it = dict(it); d = it["diag"]
            it["diag"] = _diag_rebuild(d)
        out["items"].append(it)
    return out


def revalidated_controls(c):
    """Producer and outer gate: diag-local rebuild, validate, rebuild, validate again; anything else -> withheld."""
    try:
        c = _diag_local(c)
        if not valid_controls(c): return dict(CTL_WITHHELD)''')
rep('''        return ["R31 CONTROL WITHHELD (malformed)", "R31 CONTROL SAFETY UNKNOWN"]''',
    '''        return ["R31 CONTROL WITHHELD (malformed)", "R31 CONTROL SAFETY UNKNOWN (projection withheld)"]''')

# ---- inner: producer gate; trusted S only from the per-attempt trust
rep('''        trust = {"S": 0, "attempted": False}
        try: rec["controls"], S = run_controls(rec, chrome, ctl_run, clock, t0, trust)
        except Exception:                                           # noqa: BLE001 - never lowers established safety
            rec["controls"] = dict(CTL_WITHHELD); S = combine(trust["S"], 2 if trust["attempted"] else 0)
        return rec, combine(rc, S)                                  # trusted channel: inner's exit code''',
'''        trust = {"S": 0, "attempted": False, "attempts": {}}
        try:
            env, _ = run_controls(rec, chrome, ctl_run, clock, t0, trust)
            rec["controls"] = revalidated_controls(env)            # Rev2 R02: producer gate before storage
        except Exception:                                           # noqa: BLE001 - never lowers established safety
            rec["controls"] = dict(CTL_WITHHELD)
        return rec, combine(rc, trust["S"])                         # trusted channel: inner's exit code''')
rep('''        print("R31 CONTROL WITHHELD (malformed)"); print("R31 CONTROL SAFETY UNKNOWN")''',
    '''        print("R31 CONTROL WITHHELD (malformed)"); print("R31 CONTROL SAFETY UNKNOWN (projection withheld)")''')
open(p, "w").write(s); print("patched")
