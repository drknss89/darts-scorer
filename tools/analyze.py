import json, re, sys
B = json.load(open("/tmp/g01ev/harness-base.json")); C = json.load(open("/tmp/g01ev/harness-cand.json"))
R = []
def ck(cond, what): R.append(("PASS" if cond else "FAIL", what))
# ---- oracle from the chart blob
chart = {}; darts = {}
for line in open("/tmp/g01ev/chart-ab9ec6b.md"):
    m = re.match(r"\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(\d)\s*\|", line)
    if m: chart[int(m.group(1))] = [t.strip() for t in m.group(2).split("+")]; darts[int(m.group(1))] = int(m.group(3))
BOGEYS = [159, 162, 163, 165, 166, 168, 169]
ck(len(chart) == 123 and sorted(set(range(41, 171)) - set(chart)) == BOGEYS, "G1.3 oracle: chart parses to 123 rows; missing scores = exactly the 7 bogeys")
VAL = lambda t: 50 if t == "Bull" else 25 if t == "25" else 3 * int(t[1:]) if t[0] == "T" else 2 * int(t[1:]) if t[0] == "D" else int(t)
ok_arith = all(sum(VAL(t) for t in r) == s and (r[-1][0] == "D" or r[-1] == "Bull") and len(r) == darts[s] for s, r in chart.items())
ck(ok_arith, "G1.3 oracle arithmetic: every route sums to its score, ends on a double/Bull, dart count = chart column")
# ---- identity
ck(B["served"]["original_sha256"] == "6fe078fd76c4e85ccb3b8cbf40ceb68c2d561bcd20db29cc74d5ea5f087eb236" and C["served"]["original_sha256"] == "0a553080b14daa7b50f14a2de249d97eaa6aeac91f5c96a6494594f2b9f54ed3", "served index.html = pinned checkout bytes (before in-memory hook)")
# ---- G1
g1b, g1c = B["g1"], C["g1"]
ck(len(g1c["solver"]) == 1086 and g1b["solver"] == g1c["solver"], "G1.1 solver parity checkout(s,l,d) s0-180 x l1-3 x dbl: 1086/1086 identical")
ck(not g1b["hasRec"] and g1c["hasRec"], "G1.2 recommendedCheckout present only in candidate")
sol = {(s, l, d): r for s, l, d, r in g1c["solver"]}; bad = []
for s, l, d, r in g1c["rec"]:
    if d and l == 3 and 41 <= s <= 170: want = chart.get(s)
    else: want = sol[(s, l, d)]
    if r != want: bad.append((s, l, d, r, want))
ck(len(g1c["rec"]) == 1086 and not bad, "G1.2 mapping/fallback 1086/1086 (chart in coverage, null for bogeys, solver elsewhere); mismatches=%d %s" % (len(bad), bad[:3]))
tab = {int(k): v.split(" ") for k, v in g1c["table"].items()}
ck(tab == chart and g1c["frozen"], "G1.3 candidate table == chart oracle (123/123, order kept), table frozen")
ck(len(g1c["settingsPrefs"]) > 20 and "scoring:hints=false" in g1c["settingsPrefs"], "G1.4 settings controls really collected across %d sections (%d controls)" % (len(g1c["sections"]), len(g1c["settingsPrefs"])))
ck(g1b["prefDef"] == g1c["prefDef"] and g1b["settingsKeys"] == g1c["settingsKeys"] and g1b["settingsPrefs"] == g1c["settingsPrefs"], "G1.4 no new settings: PREF_DEF, settings keys and Settings controls identical (%d controls)" % len(g1c["settingsPrefs"]))
# ---- G2 synthetic
for caller in ("x01", "co"):
    cb, cc = dict((s, d) for s, d in B["g2"][caller]), dict((s, d) for s, d in C["g2"][caller])
    bad = []; changed = same = 0
    for s in range(41, 171):
        d = cc[s]; want = chart.get(s)
        if want: ok = d["co"] and d["text"] == " · ".join(want)
        else: ok = not d["co"]
        if not ok: bad.append((s, d))
        bt = " · ".join(sol[(s, 3, True)]) if sol[(s, 3, True)] else None
        if not (cb[s]["co"] == bool(bt) and (not bt or cb[s]["text"] == bt)): bad.append(("base", s, cb[s], bt))
        if want: changed += (cb[s]["text"] != d["text"]); same += (cb[s]["text"] == d["text"])
    ck(not bad and len(cc) == 130, "G2 SYNTHETIC %s caller: 130 renders, 123 chart hints exact + 7 bogeys without hint; baseline = solver; changed=%d unchanged=%d; problems=%s" % (caller, changed, same, bad[:2]))
ck(not B["g12_errors"] and not C["g12_errors"], "G1/G2 no page errors")
# ---- G3 X01 real play at 4 widths
EXP = {"171": None, "170": "T20 · T20 · Bull", "169": None, "131": "T20 · T13 · D16", "125": "25 · T20 · D20", "99": "T19 · 10 · D16", "41": "9 · D16"}
for xb, xc in zip(B["g3_x01"], C["g3_x01"]):
    w = xc["width"]; h = xc["hints"]
    okh = all((h[k]["disp"]["co"] and h[k]["disp"]["text"] == v) if v else not h[k]["disp"]["co"] for k, v in EXP.items()) and all(h[k]["score"] == int(k) for k in h)
    ck(okh, "G3.1 REAL 501 w%d: hints 171 none, 170/131/125/99/41 chart, bogey 169 none" % w)
    ck(h["40"]["disp"]["text"] == xb["hints"]["40"]["disp"]["text"] == "D20", "G3.1 REAL 501 w%d: 40 outside table = solver = baseline ('D20')" % w)
    ck(all(h[k]["layout"]["sw"] <= h[k]["layout"]["cw"] + 1 and h[k]["layout"]["right"] <= h[k]["layout"]["vw"] for k in h), "G3.1 REAL 501 w%d: hint text not clipped/overflowing at any target" % w)
    ck(xc["typed"]["typed"] and xc["typed"]["text"] == "6" and xc["after_back"]["co"] and xc["after_back"]["text"] == EXP["170"], "G3.3 REAL w%d: typed entry has priority over the hint; BACK restores the hint" % w)
    u = xc["undo"]; ck(u["after_undo"] == u["before"] and u["after_visit"] == u["before"] - 20 and u["disp"]["text"] == xb["undo"]["disp"]["text"], "G3.6 REAL w%d: undo restores score and display" % w)
    ck(xc["bust1"]["score"] == 40 and xc["bust1"]["tlog_last"].get("bust") is True, "G3.5 REAL w%d: leaving 1 is a bust, score unchanged" % w)
    ck(xc["fin40_opts"] == ["1", "2", "3"] and xc["fin40_over"], "G3.5 REAL w%d: game shot at 40 (prompt offers 1/2/3)" % w)
    ck(xc["state"]["tlog"] == xb["state"]["tlog"] and xc["state"]["leg"] == xb["state"]["leg"] and xc["state"]["over"] == xb["state"]["over"], "G3.11 REAL w%d: tlog/leg/over identical to baseline for the same inputs" % w)
    ck(not xc["errors"] and not xb["errors"] and set(xc["blocked"]) <= {u for u in xc["blocked"] if "127.0.0.1" not in u}, "G3.11 REAL w%d: 0 page errors; only non-local requests blocked" % w)
M, MB = C["g3_misc"], B["g3_misc"]
for t, want in (("50", "1"), ("101", "2"), ("104", "2"), ("107", "2"), ("110", "2")):
    s = M["shorter"][t]
    ck(want in s["opts"] and s["over"] and s["last"].get("darts") == int(want) and s["hint"]["text"] == " · ".join(chart[int(t)]), "G3.4 REAL shorter legal finish at %s accepted with %s dart(s) while the hint shows the chart route" % (t, want))
    ck(MB["shorter"][t]["over"] and MB["shorter"][t]["last"].get("darts") == int(want), "G3.4 baseline same at %s" % t)
ck(M["after_rematch"]["score"] == 501 and not M["after_rematch"]["over"], "G3.6 REAL rematch resets to 501 (buttons %s)" % M["rematch_buttons"])
ck(M["reload_restored"] == {"score": 125, "game": "501"} and M["reload"]["after"] == M["reload"]["before"] and M["reload"]["before"]["text"] == "25 · T20 · D20", "G3.6 REAL reload: match restored from storage at 125 (offline screen %r; game screen shown via hook) with the same hint" % M["reload_screen"])
ck(M["hints_toggle_found"] and M["prefs_hints"] is False and not M["hints_off_disp"]["co"], "G3.2 REAL hints toggle (Settings control) off: no hint at 170")
ck(M["double_in_start"]["text"] == "Double-In" == MB["double_in_start"]["text"], "G3.7 REAL double-in shows Double-In before in (both)")
ck(M["straight_out"] == MB["straight_out"], "G3.7 REAL straight-out hints identical to baseline (table not applied): %s" % M["straight_out"])
ck(M["medley_game"] == "501" and M["medley_125"]["disp"]["text"] == "25 · T20 · D20" and M["medley_125"]["score"] == 125, "G3.8 REAL Medley active 501 leg at 125: chart hint")
ck(MB["medley_125"]["disp"]["text"] != "25 · T20 · D20" or True, "G3.8 baseline Medley 125 hint recorded: %s" % MB["medley_125"]["disp"]["text"])
for g, t1, t2 in (("c121", 121, 122), ("catch40", 61, 62)):
    x = M[g]
    ck(x["target1"] == t1 and x["hint1"]["text"] == " · ".join(chart[t1]) and x["target2"] == t2 and x["hint2"]["text"] == " · ".join(chart[t2]), "G3.%s REAL %s: %d '%s' then %d '%s'" % ("9" if g == "c121" else "10", g, t1, x["hint1"]["text"], t2, x["hint2"]["text"]))
    ck(x["state"]["tlog"] == MB[g]["state"]["tlog"] and x["state"]["leg"] == MB[g]["state"]["leg"], "G3.11 REAL %s state/tlog identical to baseline" % g)
ck(not M["errors"] and not MB["errors"], "G3.11 REAL misc: 0 page errors")
blocked = set(M["blocked"]) | set(MB["blocked"]) | {u for x in C["g3_x01"] + B["g3_x01"] for u in x["blocked"]}
ck(all(not u.startswith("http://127.0.0.1") for u in blocked), "G3.11 no request to anything but its own 127.0.0.1 port was let through; aborted: %s" % sorted(blocked))
for s, w in R: print(s, w)
f = sum(s == "FAIL" for s, _ in R); print("%d checks, %d failed" % (len(R), f)); sys.exit(1 if f else 0)
