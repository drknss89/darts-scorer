"""D06-C C-1 Rev2 mutations (data only; exact old/new text, every anchor must occur exactly once in the Rev2 candidate).
MC1-MC10: Rev1 targets; MC2, MC5 and MC8 anchors re-frozen because Rev2 rewrote those lines (behaviour of each mutant is
the Rev1 one). MC11-MC14: one Rev1 behaviour each (#27 7931120260 section 6). M1-M11: historical, verbatim (m_hist.py)."""
MC = {
 "MC1": [('CONTROLS = (("B0", ()), ("P", ("--no-proxy-server",)))', 'CONTROLS = (("B0", ()), ("P", ("--no-proxy-server", "--disable-background-networking")))')],
 "MC2": [('        return rec, combine(rc, trust["S"])                         # trusted channel: inner\'s exit code',
          '        return rec, combine(rc, {"NOT_INTERPRETABLE": 2}.get(interpret(rec["controls"]), 0))   # MC2')],
 "MC3": [('''        for sect, ph in (("check_lo_only", "before"), ("check_qa0", "after")):
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph''',
          '''        for sect, ph in (("check_lo_only", "before"),):                                  # MC3
            if not all(r[1] == "PASS" for r in rec[sect]["results"] if r[0] != id_browser(ph)): return "nonbrowser_" + ph''')],
 "MC4": [('                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX)',
          '                    else: res["err_n"] = min(res["err_n"] + len(chunk), CTL_COUNT_MAX); res.setdefault("reason", chunk[:64].decode("ascii", "replace"))   # MC4')],
 "MC5": [('            if elapsed > ADMISSION_LIMIT:', '            if idx == 0 and elapsed > ADMISSION_LIMIT:   # MC5')],
 "MC6": [('                if not (k1["state"] == "ran" and k1["safety"] == "safe"):', '                if k1["state"] == "child_timeout":   # MC6')],
 "MC7": [('    tokens = dict(CONTROLS)[ctl]\n', '    tokens = dict(CONTROLS)[ctl]; args = [a for a in args if not (ctl == "B0" and a == "--no-first-run")]   # MC7\n')],
 "MC8": [('''    try: diag = None if d is None else revalidated(d)
    except Exception: diag = withheld_diag("malformed")  # noqa: BLE001 - evidence only, never a safety fact''', '    diag = d   # MC8')],
 "MC9": [('set(rec) in (REC_KEYS, REC_KEYS | {"controls"})', 'set(rec) == REC_KEYS')],
 "MC10": [('    b = browser_online(chrome, ctl=ctl) if all(r[1] == "PASS" for r in R) else None',
           '    b = browser_online(chrome, ctl=ctl) if R[0][1] == "PASS" else None   # MC10')],
 "MC11": [('    report(code, True)                                    # facts-first: BEFORE normalization, diag and item construction\n',
           '    pass                                                  # MC11: facts-first removed (Rev1: trust only from the built item)\n')],
 "MC12": [('                  and _pair_ok(c["items"], a)\n', '')],
 "MC13": [('                res["faults"].append("open_writer")       # evidence only: not proof of an escape, no cause implied',
           '                pass   # MC13: open writer reported as a plain timeout (Rev1)')],
 "MC14": [('        c = _diag_local(c)\n', '')]}
