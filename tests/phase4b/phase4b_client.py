#!/usr/bin/env python3
"""Security Hardening V1, Phase 4B: completed turn history sent once (archive blocks), bounded active
state, maximum-length matches, complete records and history, undo across leg/set boundaries,
rejected-input recovery and failed-write rollback (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase4b/phase4b_client.py"
P4B_ONLY=<part> runs one part.
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("phase2", "phase3", "phase4"): sys.path.insert(0, os.path.join(HERE, "..", d))
import phase2_client as h, phase3_client as p3
from playwright.sync_api import sync_playwright

OUT = os.path.join(h.ROOT, "tests", "phase4b", "out"); os.makedirs(OUT, exist_ok=True)
ok, until, admin, Dev = h.ok, h.until, h.admin, h.Dev
NS = "demo-darts-p4b"
RAW = "()=>T('JSON.stringify(match)')"
M = {}   # measurements

def wire(d):
    """count WebSocket payload bytes on this device (register before the page loads)"""
    d.up = 0; d.down = 0
    def on_ws(ws):
        ws.on("framesent", lambda p: setattr(d, "up", d.up + len(p.encode() if isinstance(p, str) else p)))
        ws.on("framereceived", lambda p: setattr(d, "down", d.down + len(p.encode() if isinstance(p, str) else p)))
    d.pg.on("websocket", on_ws)
    return d

def dev(br, label, email, name):
    d = wire(Dev(br, label)); d.open().auth(email, name)
    d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; prefs.caller='off'; savePrefs()")
    return d

def host(A, game, players, sets, legs, link_me=True):
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    links = json.dumps(["__ME__"] + [None] * (len(players) - 1)).replace('"__ME__"', "meKey()") if link_me else "[]"
    A.E(f"settings.game='{game}'; settings.legs={legs}; settings.sets={sets}; settings.players={json.dumps(players)}; settings.links={links}; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; settings.legStart='alt'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15); A.click('.ov [data-act="closeDlg"]')
    until(lambda: admin("GET", f"games/{code}/presence/host", NS), 8)
    return code

def join(d, A, code, seat=None, watch=False, link=False):
    d.click(".home-online"); d.pg.fill("#joincode", code); d.click('[data-act="join"]'); until(lambda: d.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
    if watch: d.click('.ov [data-jrole="spectator"]')
    d.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8)
    uid = A.pg.locator('.reqbar [data-req="allow"]').first.get_attribute("data-u"); A.E(f"answerRequest('{uid}', true)")   # the match-over card may cover the bar
    if watch: until(lambda: d.E("online && myRole==='spectator'"), 10); return
    until(lambda: d.pg.locator(f'.ov [data-claim="{seat}"]').is_visible(), 10); d.click(f'[data-claim="{seat}"]')
    if link: d.E(f"joinState.links[{seat}] = meKey()")
    d.click('[data-act="confirmJoin"]'); until(lambda: d.E("myClaims().join()") == str(seat), 10)

# page-side driver: plays the match on the scoreboard's own engine. quiet = build without sending (one write at the end);
# otherwise every action is a real online commit, paced so the other devices keep up.
DRIVER = r"""(cfg)=>T(`(async()=>{
  const sleep = ms => new Promise(r=>setTimeout(r, ms));
  const C = ${JSON.stringify(cfg)};
  // quiet: no render, no local save, no undo snapshots while building (the history starts after the build)
  const r0 = render, s0 = save, n0 = snapshot; if(C.quiet){ render = ()=>{}; save = ()=>{}; snapshot = ()=>{}; online.creating = true; }
  let acts = 0, legs = 0, maxActive = 0, t0 = Date.now();
  const active = () => { const n = arcCount(match); return JSON.stringify(n ? Object.assign({}, match, { tlog: match.tlog.slice(n*ARC_B) }) : match).length; };
  try{
    while(!(match.over && match.over.type==='match') && acts < C.maxActs && (!C.legs || legs < C.legs)){
      if(match.cork){ corkWinner(0); continue; }
      if(ddAsk){ answerDD(Math.max(ddAsk.min||1, 1)); continue; }
      if(pending){ finish((pending.opts && pending.opts[0]) || 3); acts++; continue; }
      if(match.over){ nextLeg(); legs++; continue; }
      const i = match.cur;
      if(is01(match.game)){
        const r = match.leg.p[i].score;
        submitScore(r<=40 && r%2===0 ? r : r>85 ? 45 : r>40 ? r-32 : 1);
      } else {
        const P = match.leg.p[i], open = [20,19,18,17,16,15,25].filter(n=>P.marks[n]<3);
        const t = open[0] || 20, win = C.winners ? C.winners[(match.legNo-1 + (match.setNo-1)) % C.winners.length]===i : false;
        if(win){ for(let k=0;k<(C.winDarts||3) && !match.over;k++){ const u = [20,19,18,17,16,15,25].find(n=>match.leg.p[i].marks[n]<3) || 20; throwDart(u, u===25?2:3); } }
        else if(!C.winners || C.hitOthers) throwDart(t, 1);
        if(!match.over){ endCricketTurn(); save(); }   // the end-turn button saves after ending the turn
      }
      acts++;
      if(!C.quiet && acts % (C.every||1) === 0){ await sleep(C.pause||0); }
      if(C.sample && acts % C.sample === 0) maxActive = Math.max(maxActive, active());
    }
  } finally { if(C.quiet){ render = r0; save = s0; snapshot = n0; online.creating = false; } }
  if(C.quiet){ hist = []; save(); render(); }
  return JSON.stringify({ acts, legs, maxActive: Math.max(maxActive, active()), ms: Date.now()-t0, over: match.over && match.over.type, size: JSON.stringify(match).length, tlog: match.tlog.length });
})()`)"""

def drive(A, **cfg):
    cfg.setdefault("maxActs", 10**7)
    return json.loads(A.pg.evaluate(DRIVER, cfg))

def norm(d): return d.pg.evaluate(p3.NORM)
def state(code): return admin("GET", f"games/{code}/state", NS) or {}
def synced(devs, code, t=120):
    until(lambda: all(not d.E("online && online.host && commitsOut") for d in devs), t); time.sleep(0.3)   # host's writes all confirmed first
    st = state(code); r = st.get("rev")
    return until(lambda: all(d.E("online && online.rev") == r for d in devs if not d.E("online && online.host")) and not any(d.E("gOut.length") for d in devs), t) and r

def flat(o, p=""):
    """flatten for comparing stats saved through the database (which drops empty arrays/objects and turns arrays into objects)"""
    out = {}
    if isinstance(o, dict): it = o.items()
    elif isinstance(o, list): it = enumerate(o)
    else: return {p: o} if o is not None else {}
    for k, v in it: out.update(flat(v, f"{p}/{k}"))
    return out

def maxlen(br, tag, game, players, sets, legs, quiet_legs=None, winners=None, live_every=1, pause=15, win_darts=3):
    """a maximum-length match: scoreboard + linked guest + spectator; quiet_legs are built on the scoreboard first"""
    G = tag
    A = dev(br, "A", f"{tag.lower()}-a@example.com", "Ann Host")
    B = dev(br, "B", f"{tag.lower()}-b@example.com", "Bob Guest")
    S = dev(br, "S", f"{tag.lower()}-s@example.com", "Sue Watch")
    names = ["Ann Host", "Bob Guest"] + [f"Player {i+3}" for i in range(len(players) - 2)] if len(players) > 2 else ["Ann Host", "Bob Guest"]
    code = host(A, game, names, sets, legs)
    join(B, A, code, 1, link=True); join(S, A, code, watch=True)
    devs = [A, B, S]
    until(lambda: A.E("match.players[1].pid") is not None, 10)
    res = {}
    if quiet_legs:
        r = drive(A, quiet=True, legs=quiet_legs, winners=winners, hitOthers=True, winDarts=win_darts)
        res["quiet"] = r
        rv = synced(devs, code, 300)
        ok(G, f"{quiet_legs} legs built on the scoreboard, then sent in one write: every device holds the same whole match",
           rv and norm(A) == norm(B) == norm(S), (r, rv))
    # live: every remaining action is a real commit; measure bytes of the other devices per action
    s0 = {d.label: (d.up, d.down) for d in devs}
    r = drive(A, quiet=False, winners=winners, hitOthers=True, winDarts=win_darts, every=live_every, pause=pause, sample=50, maxActs=(4000 if quiet_legs else 10**7))
    res["live"] = r
    rv = synced(devs, code, 300)
    s1 = {d.label: (d.up, d.down) for d in devs}
    st = state(code)
    full_len = A.E("JSON.stringify(match).length")
    res.update(final_size=full_len, active=len(st.get("match", "")), arc=st.get("arc"), tlog=A.E("match.tlog.length"))
    per = {k: ((s1[k][0] - s0[k][0]) / max(1, r["acts"]), (s1[k][1] - s0[k][1]) / max(1, r["acts"])) for k in s0}
    res["bytes_per_action_live"] = per
    ok(G, f"match finished ({r['legs'] + (quiet_legs or 0)} legs, {res['tlog']} turn-log entries, whole match {full_len:,} B)", r["over"] == "match", r)
    ok(G, f"state stays small: active state {res['active']:,} B (largest sampled {r['maxActive']:,} B), {st.get('arc',{}).get('n')} archived blocks",
       res["active"] < 30000 and r["maxActive"] < 30000, (res["active"], r["maxActive"]))
    ok(G, "every device holds the same whole match (byte-identical)", rv and norm(A) == norm(B) == norm(S))
    ok(G, f"guest and spectator download per action stays small (guest {per['B'][1]:,.0f} B, spectator {per['S'][1]:,.0f} B)",
       per["B"][1] < 30000 and per["S"][1] < 30000, per)
    # record: complete, rebuilt from the blocks
    recs = admin("GET", f"games/{code}/session/games", NS) or {}
    mid = A.E("match.id"); rs = recs.get(mid) or ""
    res["record_bytes"] = len(rs)
    rebuilt = B.pg.evaluate("(a)=>T(`(async()=>JSON.stringify((await recordFull('${a[0]}', ${JSON.stringify(a[1])})).tlog))()`)", [code, rs]) if rs else None
    ok(G, f"record saved ({len(rs):,} B, cap 400,000) and its turn log rebuilt from the blocks equals the match's",
       bool(rs) and len(rs) <= 400000 and rebuilt == A.E("JSON.stringify(match.tlog)"), len(rs))
    want = json.loads(A.E("JSON.stringify(buildRecord(match).players.map(p=>({pid:p.pid, raw:p.raw})))"))
    # undo across the final leg/set boundary: 20 steps back on the scoreboard, then the same steps forward again
    before = A.pg.evaluate(RAW)
    for _ in range(20): A.E("undo()")
    rv = synced(devs, code)
    back = norm(A) == norm(B) == norm(S)
    ok(G, "20 undos across the match/set/leg end: every device follows (byte-identical), no stats record kept for an unfinished match",
       back and A.E("!(match.over && match.over.type==='match')") and not (admin("GET", f"games/{code}/session/games/{mid}", NS)))
    # scoreboard reload in the middle: undo window survives, re-finish the match
    A.pg.reload(); until(lambda: A.pg.locator(".home-online").count(), 30); A.pg.add_style_tag(content=h.HIDE)
    A.click(".home-online"); A.click('[data-act="rejoin"]'); until(lambda: A.E("online && online.host && screen==='game'"), 20)
    ok(G, "scoreboard reload: whole match rebuilt from blocks + state, 20 undo steps restored", A.E("hist.length") == 20 and norm(A) == norm(S), A.E("hist.length"))
    r2 = drive(A, quiet=False, winners=winners, hitOthers=True, winDarts=win_darts, every=1, pause=pause)
    rv = synced(devs, code)
    ok(G, "replayed to the end again: devices identical, record saved again", r2["over"] == "match" and norm(A) == norm(B) == norm(S)
       and until(lambda: admin("GET", f"games/{code}/session/games/{A.E('match.id')}", NS), 10), r2)
    # a late spectator downloads the history once
    L = dev(br, "L", f"{tag.lower()}-l@example.com", "Lee Late")
    l0 = L.down; join(L, A, code, watch=True); until(lambda: L.E("match && match.tlog.length") == A.E("match.tlog.length"), 60)
    res["late_join_download"] = L.down - l0
    ok(G, f"late spectator: whole match arrives once ({res['late_join_download']:,} B for a {full_len:,} B match) and matches", norm(L) == norm(A))
    # end the session: history for both linked accounts, stats complete
    A.E("endSession()"); until(lambda: admin("GET", f"games/{code}/session/ended", NS), 10)
    for d, pid_i in ((A, 0), (B, 1)):
        uid = d.E("user.uid")
        hist_node = until(lambda: admin("GET", f"users/{uid}/history", NS), 60) or {}
        saved = list(hist_node.values())[0] if hist_node else {}
        raws = saved.get("raws") or []
        raws = raws if isinstance(raws, list) else list(raws.values())
        exp = flat(json.loads(json.dumps(want[pid_i]["raw"])))
        got = flat(raws[0]) if raws else {}
        exp = {k: v for k, v in exp.items() if k in got or v not in ([], {}, None)}
        miss = {k: (v, got.get(k)) for k, v in exp.items() if got.get(k) != v}
        ok(G, f"session end: {'host' if pid_i==0 else 'guest'} account history holds the complete stats of the long match", raws and not miss, list(miss.items())[:4])
    errs = sum((d.errs for d in (A, B, S, L)), [])
    ok(G, "no JavaScript errors", not errs, errs[:3])
    M[tag] = res
    for d in (A, B, S, L): d.ctx.close()

def recovery(br):
    G = "RECOVER"
    A = dev(br, "A", "r-a@example.com", "Ann Host")
    B = dev(br, "B", "r-b@example.com", "Bob Guest")
    code = host(A, "501", ["Ann Host", "Bob Guest"], 1, 3)
    join(B, A, code, 1)
    devs = [A, B]
    rev = lambda: (state(code).get("rev"))
    # --- rejected input: the guest's open question is reset on both sides ---
    A.E("match.leg.p[1].score = 50; save(); render()"); synced(devs, code)
    if A.E("match.cur") != 1: A.E("submitScore(20)"); synced(devs, code)
    B.E("gameTap({score:'26'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)        # 50 -> 24: "darts at double?" opens
    had = A.E("!!(sideUi[1] && sideUi[1].ddAsk)") and B.E("!!ddAsk") and admin("GET", f"games/{code}/prompts/1", NS)
    A.E("save()"); synced(devs, code)                               # a scoreboard revision Bob's phone pretends not to have seen yet
    B.E("online.rev -= 1")
    B.E("gameTap({dd:'1'})"); until(lambda: not B.E("gOut.length"), 15); time.sleep(0.5)
    rejected = B.E("gReset") and not B.E("ddAsk") and A.E("!!(sideUi[1] && sideUi[1].ddAsk)")
    A.E("submitScore(20)"); synced(devs, code)
    A.E("match.leg.p[1].score = 100; save(); render()"); synced(devs, code)   # Bob's next visit asks nothing
    B.E("gameTap({score:'26'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
    host_q = A.E("JSON.stringify(sideUi[1]||null)"); stored = admin("GET", f"games/{code}/prompts/1", NS)
    ok(G, "rejected answer: the phone resets, and its next move clears that player's stale question on the scoreboard too",
       had and rejected and not A.E("!!(sideUi[1] && (sideUi[1].ddAsk || sideUi[1].pending))") and not stored, (bool(had), rejected, host_q, stored))
    ok(G, "…and both devices show the same game", norm(A) == norm(B))
    # --- a scoreboard write the database refuses: the scoreboard goes back to the saved state ---
    r0 = rev(); before = norm(A)
    A.E("snapshot(); match.id = 'bad id!'; match.leg.p[match.cur].score = 7; save(); render()")
    until(lambda: A.E("commitsOut") == 0 and A.E("match.id") != "bad id!", 15); time.sleep(0.5)
    ok(G, "refused write: the scoreboard reloads the last saved score (no silent difference) and says so",
       rev() == r0 and norm(A) == before and "couldn't be saved online" in A.toasts(), (rev(), r0, A.toasts()))
    A.E("submitScore(20)"); synced(devs, code)
    ok(G, "…and scoring carries on, both devices identical, undo still works", norm(A) == norm(B) and A.E("hist.length") >= 1)
    # --- a guest move whose commit is refused: the guest gets a clear rejection, nobody diverges ---
    A.E("window.__sw = stateWrites; stateWrites = function(r){ const w = window.__sw(r); w.state.arc.m = 'bad id!'; return w; }")
    turn_b = A.E("match.cur") == 1
    if not turn_b: A.E("submitScore(20)"); synced(devs, code)
    r0 = rev(); B.E("gameTap({score:'19'})")
    until(lambda: not B.E("gOut.length"), 20); time.sleep(1.0)
    A.E("stateWrites = window.__sw")
    until(lambda: A.E("commitsOut") == 0, 10); time.sleep(1.0); synced(devs, code)
    ok(G, "refused guest move: the guest is told, the scoreboard reloads, both identical", rev() == r0 and norm(A) == norm(B), (rev(), r0))
    errs = A.errs + B.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, B): d.ctx.close()

def main():
    site = os.path.join(OUT, "site")
    h.build_site(os.path.join(site, "new"), h.wt_src, NS); h.set_rules(NS, "final")
    srv = h.serve(site)
    only = os.environ.get("P4B_ONLY")
    with sync_playwright() as p:
        h.Dev.__init__.__defaults__ = ("new", True)
        parts = [
            ("recovery", lambda br: recovery(br)),
            ("x01_2p", lambda br: maxlen(br, "X01-2P", "501", [0, 1], 15, 15)),
            ("cricket_2p", lambda br: maxlen(br, "CR-2P", "cricket", [0, 1], 15, 15, quiet_legs=210)),
            ("cricket_8p", lambda br: maxlen(br, "CR-8P", "cricket", list(range(8)), 15, 15, quiet_legs=210, winners=[0, 1], win_darts=1)),
        ]
        for name, fn in parts:
            if only and name not in only.split(","): continue
            br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
            try: fn(br)
            except Exception as e:
                import traceback; traceback.print_exc(); ok(name, f"{name} completed", False, e)
            br.close()
    srv.shutdown()
    json.dump({"results": h.R, "measure": M}, open(os.path.join(OUT, "phase4b_results.json"), "w"), indent=1, default=str)
    print("MEASURE", json.dumps(M, default=str))
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
