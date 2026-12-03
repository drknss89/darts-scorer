#!/usr/bin/env python3
"""Phase 4: bandwidth, storage and spectator responsiveness, emulators only.
  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts --only database,auth "python3 phase4/phase4_measure.py"

Counts the bytes of every WebSocket frame each device sends and receives (Firebase Realtime Database
protocol payload, i.e. what Spark bills as download/upload before TLS/WebSocket framing overhead) for one
scored visit, on the new (v2) client and on the production client (baseline), at a fresh match and at a
grown match. Also times tap -> other devices showing the new score.
"""
import json, os, sys, time, statistics
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as h
from phase2_client import Dev, until, admin
from playwright.sync_api import sync_playwright
OUT = os.path.join(h.ROOT, "tests", "phase4", "out"); os.makedirs(OUT, exist_ok=True)
NS_NEW, NS_OLD = "demo-darts-p4m", "demo-darts-p4o"
M = {}          # all measurements, saved as JSON
STORE = {}      # storage sizes

def wire(d):
    """count WebSocket payload bytes (both directions) on this device"""
    d.up = 0; d.down = 0
    def on_ws(ws):
        ws.on("framesent", lambda p: setattr(d, "up", d.up + len(p.encode() if isinstance(p, str) else p)))
        def rec(p):
            n = len(p.encode() if isinstance(p, str) else p); d.down += n
        ws.on("framereceived", rec)
    d.pg.on("websocket", on_ws)
    d.pg.add_init_script("document.addEventListener('click', ()=>{ window.__lastClick = Date.now(); }, true)")
    return d

def snap(devs): return {d.label: (d.up, d.down) for d in devs}
def delta(a, b): return {k: (b[k][0] - a[k][0], b[k][1] - a[k][1]) for k in a}

HOOK = """()=>T(`(()=>{ if(window.__hooked) return; window.__hooked=1; window.__rv={};
  const o = applyHostState; applyHostState = function(d, k){ o(d, k); if(online && !__rv[online.rev]) __rv[online.rev] = Date.now(); };
})()`)"""

def grow(match_json, target):
    """pad the match with finished earlier legs (copies of real turn entries) until it reaches `target` bytes"""
    m = json.loads(match_json); base = [e for e in m.get("tlog", []) if e.get("k") == "01"] or m.get("tlog", [])
    if not base: return match_json
    pad = []; i = 0
    while len(json.dumps(m)) + len(json.dumps(pad)) < target:
        e = dict(base[i % len(base)]); e["l"] = -1 - i // 40; pad.append(e); i += 1
    m["tlog"] = pad + m["tlog"]
    return json.dumps(m, separators=(",", ":"))

def type_score(d, v):
    for ch in str(v): d.click(f'.dock .pad .k[data-digit="{ch}"]')
    d.click('.dock [data-act="enter"]')

def new_client(br):
    h.set_rules(NS_NEW, "final")
    A = wire(Dev(br, "host")).open().auth("m1@example.com", "Ann Host")
    B = wire(Dev(br, "guest")).open().auth("m2@example.com", "Bob Guest")
    S = wire(Dev(br, "spectator")).open().auth("m3@example.com", "Sue Watch")
    for d in (A, B, S): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    A.E("settings.game='501'; settings.legs=15; settings.sets=15; settings.players=['Ann Host','Bob Guest']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15); A.click('.ov [data-act="closeDlg"]')
    for d, role in ((B, "player"), (S, "spectator")):
        d.click(".home-online"); d.pg.fill("#joincode", code); d.click('[data-act="join"]'); until(lambda: d.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
        if role == "spectator": d.click('.ov [data-jrole="spectator"]')
        d.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8); A.click('.reqbar [data-req="allow"]')
        if role == "player":
            until(lambda: d.pg.locator('.ov [data-claim="1"]').is_visible(), 10); d.click('[data-claim="1"]'); d.click('[data-act="confirmJoin"]')
            until(lambda: d.E("myClaims().join()") == "1", 10)
        else: until(lambda: d.E("online && myRole==='spectator'"), 10)
    for d in (A, B, S): d.pg.evaluate(HOOK)
    devs = [A, B, S]
    rev = lambda: admin("GET", f"games/{code}/state/rev", NS_NEW) or 0
    def settle(r):
        until(lambda: all(d.E("online && online.rev") == r for d in devs) and not B.E("gOut.length"), 10); time.sleep(0.6)
    def visit(who, v):
        r0 = rev(); s0 = snap(devs); T = A if who == "host" else B
        type_score(T, v); t0 = T.pg.evaluate("()=>window.__lastClick"); settle(r0 + 1)
        dd = delta(s0, snap(devs))
        lat = {d.label: (d.pg.evaluate(f"()=>(window.__rv||{{}})[{r0+1}]||0") - t0) for d in devs if d is not T and d is not A}
        size = len(admin("GET", f"games/{code}/state/match", NS_NEW) or "")
        return dict(who=who, rev=r0 + 1, bytes=dd, latency_ms=lat, match_bytes=size, full_bytes=A.E("JSON.stringify(match).length"))
    def run(label, n):
        rows = []
        for k in range(n):
            rows.append(visit("host", 26)); rows.append(visit("guest", 26))
            A.E("if(match.leg.p[0].score<200){ snapshot(); match.leg.p.forEach(p=>p.score=501); save(); render(); }")   # keep the leg going
            settle(rev())
        M[f"new/{label}"] = rows
        return rows
    settle(rev()); visit("host", 26); visit("guest", 26)          # warm up
    fresh = run("fresh", 6)
    # grown match: the host loads a long match (earlier legs padded), then the same visits
    for target in (100_000, 390_000, 1_500_000):
        big = grow(A.E("JSON.stringify(match)"), target)
        s0 = snap(devs)
        A.E(f"snapshot(); match = JSON.parse({json.dumps(big)}); save(); render()"); settle(rev())
        M[f"new/load{target//1000}k"] = delta(s0, snap(devs))            # the one write that sends the new history (blocks) once
        run(f"grown{target//1000}k", 3)
    # a spectator joining a 1.5 MB match: downloads it once
    L = wire(Dev(br, "late")); L.open().auth("m4@example.com", "Lee Late")
    l0 = L.down; L.click(".home-online"); L.pg.fill("#joincode", code); L.click('[data-act="join"]'); until(lambda: L.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
    L.click('.ov [data-jrole="spectator"]'); L.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8); A.click('.reqbar [data-req="allow"]')
    until(lambda: L.E("match && match.tlog.length") == A.E("match.tlog.length"), 60)
    STORE["new/late_join_download"] = L.down - l0; STORE["new/late_join_match_bytes"] = A.E("JSON.stringify(match).length"); L.ctx.close()
    # storage of the whole game node after this session
    node = admin("GET", f"games/{code}", NS_NEW)
    STORE["new/storage"] = {k: len(json.dumps(v, separators=(",", ":"))) for k, v in (node or {}).items()}
    STORE["new/storage_total"] = len(json.dumps(node, separators=(",", ":")))
    STORE["new/undo_steps"] = {k: len(v) for k, v in ((node or {}).get("undo") or {}).items()} if isinstance((node or {}).get("undo"), dict) else [len(x or "") for x in (node or {}).get("undo") or []]
    errs = A.errs + B.errs + S.errs
    for d in devs: d.ctx.close()
    return errs

def old_client(br):
    h.set_rules(NS_OLD, "transitional")
    class Old(Dev):
        def __init__(s, br, label, path="old", perms=False): super().__init__(br, label, path, perms)
    P = wire(Old(br, "host")).open().auth("o1@example.com", "Pat Host")
    W = wire(Old(br, "viewer")).open().auth("o2@example.com", "Wes Watch")
    for d in (P, W): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    P.E("dialog=null; Object.assign(settings,{game:'501',players:['Pat Host','Bob'],teams:'0',bot:0,firstThrow:'0',legs:15,sets:15,links:[]}); startMatch(); screen='game'; save(); render()")
    P.E("hostOnline()"); code = until(lambda: P.E("online && online.code"), 10); time.sleep(0.5); P.E("dialog=null; render()")
    if not P.E("myClaims().includes(1)"): P.E("toggleClaim(1)"); until(lambda: P.E("myClaims().includes(1)"), 8)   # the scoreboard scores for both players
    W.E(f"lookupGame('{code}')"); until(lambda: W.E("!!joinState"), 10); W.E("joinState.pick=[]; confirmJoin()"); until(lambda: W.E("!!(online && match)"), 10)
    W.E("dialog=null; screen='game'; render()")
    devs = [P, W]
    rev = lambda: admin("GET", f"games/{code}/state/rev", NS_OLD) or 0
    def settle(r): until(lambda: W.E("online && online.rev") == r, 10); time.sleep(0.6)
    def visit():
        r0 = rev(); s0 = snap(devs)
        try: type_score(P, 26)
        except Exception:
            P.pg.screenshot(path=os.path.join(OUT, "old_fail.png")); print("OLD UI", P.E("JSON.stringify({dialog, pending:!!pending, ddAsk:!!ddAsk, screen, cur:match.cur, sc:match.leg.p.map(p=>p.score)})")); raise
        settle(r0 + 1)
        st = admin("GET", f"games/{code}/state", NS_OLD) or {}
        return dict(rev=r0 + 1, bytes=delta(s0, snap(devs)), match_bytes=len(st.get("match") or ""), hist_bytes=len(st.get("hist") or ""))
    def run(label, n):
        rows = []
        for k in range(n):
            rows.append(visit()); rows.append(visit())
            P.E("if(match.leg.p[0].score<200){ snapshot(); match.leg.p.forEach(p=>p.score=501); save(); render(); }"); settle(rev())
        M[f"old/{label}"] = rows
    settle(rev()); visit()
    # fill the 20-step history first, as in any real game after 20 visits
    for k in range(20): visit()
    run("fresh", 6)
    for target in (100_000, 390_000):
        big = grow(P.E("JSON.stringify(match)"), target)
        P.E(f"snapshot(); match = JSON.parse({json.dumps(big)}); save(); render()"); settle(rev())
        for k in range(20): visit()        # the old client sends 20 snapshots of the grown match with every visit
        run(f"grown{target//1000}k", 2)
    node = admin("GET", f"games/{code}", NS_OLD)
    STORE["old/storage_total"] = len(json.dumps(node, separators=(",", ":")))
    errs = P.errs + W.errs
    for d in devs: d.ctx.close()
    return errs

def summarise():
    out = {}
    for key, rows in M.items():
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict) or "bytes" not in rows[0]: continue
        for who in ("host", "guest", None):
            rs = [r for r in rows if r.get("who") == who] if who else rows
            if not rs: continue
            per_dev = {}
            for dev in rs[0]["bytes"]:
                ups = [r["bytes"][dev][0] for r in rs]; downs = [r["bytes"][dev][1] for r in rs]
                per_dev[dev] = dict(up_med=statistics.median(ups), down_med=statistics.median(downs))
            lat = {}
            for r in rs:
                for dev, v in (r.get("latency_ms") or {}).items(): lat.setdefault(dev, []).append(v)
            lat = {dev: dict(p50=statistics.median(v), p95=sorted(v)[max(0, int(len(v) * 0.95) - 1)], max=max(v), n=len(v)) for dev, v in lat.items()}
            out[f"{key}/{who or 'all'}"] = dict(n=len(rs), match_bytes=statistics.median(r["match_bytes"] for r in rs), full_bytes=statistics.median(r.get("full_bytes", r["match_bytes"]) for r in rs),
                                                 hist_bytes=statistics.median(r.get("hist_bytes", 0) for r in rs), per_device=per_dev, latency_ms=lat)
            if who is None: break
    return out

def main():
    site = os.path.join(OUT, "site_m")
    h.build_site(os.path.join(site, "new"), h.wt_src, NS_NEW); h.build_site(os.path.join(site, "old"), h.git_src, NS_OLD)
    srv = h.serve(site)
    errs = []
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        h.Dev.__init__.__defaults__ = ("new", True)
        try: errs += [] if os.environ.get("P4M_ONLY") == "old" else new_client(br)
        except Exception as e:
            import traceback; traceback.print_exc(); h.ok("M", "new client measurement completed", False, e)
        try: errs += old_client(br)
        except Exception as e:
            import traceback; traceback.print_exc(); h.ok("M", "baseline measurement completed", False, e)
        br.close()
    srv.shutdown()
    s = summarise()
    json.dump({"raw": M, "storage": STORE, "summary": s}, open(os.path.join(OUT, "phase4_measure.json"), "w"), indent=1)
    for k, v in s.items(): print(k, json.dumps(v))
    print("STORAGE", json.dumps(STORE))
    h.ok("M", "no JavaScript errors while measuring", not errs, errs[:3])
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
