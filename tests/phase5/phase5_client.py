#!/usr/bin/env python3
"""Security Hardening V1, Phase 5: network recovery, connection indicators, duplicate-free continuity,
host takeover after an outage, safe leave, local saving (IndexedDB), storage exhaustion, missing-history
recovery, incomplete-recap warnings and the theoretical extreme 8-player format (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase5/phase5_client.py"
P5_ONLY=<part>[,<part>] runs some parts.
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("phase2", "phase3", "phase4", "phase4b"): sys.path.insert(0, os.path.join(HERE, "..", d))
import phase2_client as h, phase3_client as p3, phase4b_client as t4
from playwright.sync_api import sync_playwright

OUT = os.path.join(h.ROOT, "tests", "phase5", "out"); os.makedirs(OUT, exist_ok=True)
ok, until, admin, Dev = h.ok, h.until, h.admin, h.Dev
NS = t4.NS = "demo-darts-p5"
M = {}
norm, drive = t4.norm, t4.drive

HOOK = """()=>T(`(()=>{ if(window.__said) return; window.__said = [];
  const m0 = msg, t0 = toast; msg = function(t){ __said.push(String(t)); return m0.apply(this, arguments); }; toast = function(t){ __said.push(String(t)); return t0.apply(this, arguments); };
  const o = applyHostState; window.__rv = {}; applyHostState = function(d, k, g){ o(d, k, g); if(online && !__rv[online.rev]) __rv[online.rev] = Date.now(); };
})()`)"""
def dev(br, label, email, name):
    d = t4.dev(br, label, email, name); d.pg.evaluate(HOOK); return d
def said(d): return " / ".join(d.pg.evaluate("()=>window.__said||[]"))
def bar(d): return d.pg.evaluate("()=>{ const e = document.getElementById('netbar'); return e && !e.hidden ? e.textContent : ''; }")
def offline(d, off=True):
    d.ctx.set_offline(off); d.E("fb.goOffline()" if off else "fb.goOnline()")
def state(code): return admin("GET", f"games/{code}/state", NS) or {}
def rev(code): return state(code).get("rev")
def synced(devs, code, t=60):
    until(lambda: all(not d.E("online && online.host && commitsOut") for d in devs), t); time.sleep(0.3)
    return t4.synced(devs, code, t)

def net(br):
    G = "NET"
    A = dev(br, "A", "n-a@example.com", "Ann Host")
    B = dev(br, "B", "n-b@example.com", "Bob Guest")
    S = dev(br, "S", "n-s@example.com", "Sue Watch")
    code = t4.host(A, "501", ["Ann Host", "Bob Guest", "Cal"], 1, 3)
    t4.join(B, A, code, 1); t4.join(S, A, code, watch=True)
    devs = [A, B, S]
    to_b = lambda: [A.E("submitScore(20)") for _ in range(3) if A.E("match.cur") != 1] and synced(devs, code)
    # 1) a guest offline: the move waits, is sent once on reconnect
    to_b(); r0 = rev(code); n0 = A.E("match.tlog.length")
    offline(B); until(lambda: "Offline" in bar(B), 10)
    B.E("gameTap({score:'26'})"); time.sleep(1)
    shown = bar(B)
    ok(G, "guest offline: the bar says offline and that 1 move will be sent when back online", "Offline" in shown and "1 move" in shown, shown)
    offline(B, False); synced(devs, code)
    ok(G, "…back online: the move is applied exactly once, every device identical",
       rev(code) == r0 + 1 and A.E("match.tlog.length") == n0 + 1 and norm(A) == norm(B) == norm(S) and "Back online" in said(B), (rev(code) - r0, said(B)[-80:]))
    # 2) the scoreboard doesn't answer: the phone keeps waiting, offers a safe cancel; a cancelled move never lands
    to_b(); r0 = rev(code)
    A.E("stopIntents()")
    B.E("gameTap({score:'19'})")
    until(lambda: "Waiting for the scoreboard" in bar(B), 20)
    w = bar(B)
    B.pg.locator('#netbar [data-act="cancelPending"]').click()
    until(lambda: not B.E("gOut.length"), 10)
    A.E("startIntents()"); time.sleep(2); synced(devs, code)
    ok(G, "scoreboard silent: the phone waits (no silent drop), offers Cancel; the cancelled move is never applied later",
       "Waiting for the scoreboard" in w and rev(code) == r0 and not admin("GET", f"games/{code}/intents", NS) and norm(A) == norm(B), (w, rev(code) - r0))
    B.E("gameTap({score:'19'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
    ok(G, "…the same score entered again is applied once", rev(code) == r0 + 1 and norm(A) == norm(B) == norm(S))
    # 3) the scoreboard offline: it keeps counting, guests see it is offline, everything arrives in order
    offline(A); until(lambda: "Offline" in bar(A), 10)
    until(lambda: not B.E("!!hostPresence"), 30)
    r0 = rev(code); n0 = A.E("match.tlog.length")
    for v in (26, 26, 26): A.E(f"submitScore({v})")
    ok(G, "scoreboard offline: it keeps counting and says it will send the scores; the guest sees the scoreboard is offline",
       "keeps counting" in bar(A) and "Scoreboard offline" in B.pg.evaluate("()=>document.body.innerText"), bar(A))
    offline(A, False); synced(devs, code)
    ok(G, "…back online: all 3 scores arrive in order, exactly once, every device identical",
       rev(code) == r0 + 3 and A.E("match.tlog.length") == n0 + 3 and norm(A) == norm(B) == norm(S), rev(code) - r0)
    # 4) a prompt survives a guest's outage
    A.E("match.leg.p[1].score = 50; save(); render()"); to_b()
    B.E("gameTap({score:'26'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
    q1 = B.E("!!ddAsk")
    offline(B); time.sleep(1); offline(B, False); synced(devs, code)
    q2 = B.E("!!ddAsk") and A.E("!!(sideUi[1] && sideUi[1].ddAsk)")
    B.E("gameTap({dd:'2'})"); until(lambda: not B.E("gOut.length"), 15); synced(devs, code)
    ok(G, "open question survives the guest's outage and its answer is applied", q1 and q2 and A.E("match.tlog[match.tlog.length-1].dd") == 2 and norm(A) == norm(B))
    # 5) the scoreboard offline + takeover on the owner's other device; the old one comes back and follows
    offline(A); until(lambda: not B.E("!!hostPresence"), 30)
    A.E("submitScore(20)"); A.E("submitScore(20)")               # 2 scores only this device has
    A2 = t4.wire(Dev(br, "A2")); A2.open().auth("n-a@example.com"); A2.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()"); A2.pg.evaluate(HOOK)
    A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]')
    until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 15); A2.E("takeOverScoreboard()")
    until(lambda: A2.E("online && online.host"), 15)
    r0 = rev(code); A2.E("submitScore(17)"); until(lambda: rev(code) == r0 + 1, 10)
    offline(A, False)
    until(lambda: not A.E("online.host"), 20); synced([A, A2, B, S], code)
    ok(G, "old scoreboard back after a takeover: it follows the saved game, says its 2 offline scores weren't kept, all devices identical",
       norm(A) == norm(A2) == norm(B) == norm(S) and "2 scores entered here while offline were not kept" in said(A) and A2.E("online.host"), said(A)[-200:])
    r0 = rev(code)
    if A2.E("match.cur") == 1: B.E("gameTap({score:'5'})"); until(lambda: not B.E("gOut.length"), 15)
    else: A2.E("submitScore(5)")
    synced([A, A2, B, S], code)
    ok(G, "…play carries on from the new scoreboard", rev(code) == r0 + 1 and norm(A) == norm(A2) == norm(B))
    errs = sum((d.errs for d in (A, A2, B, S)), [])
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, A2, B, S): d.ctx.close()

def leave(br):
    G = "LEAVE"
    A = dev(br, "A", "l-a@example.com", "Ann Host")
    B = dev(br, "B", "l-b@example.com", "Bob Guest")
    code = t4.host(A, "501", ["Ann Host", "Bob Guest"], 1, 1)
    t4.join(B, A, code, 1, link=True)
    devs = [A, B]
    until(lambda: A.E("match.players[1].pid") is not None, 10)
    def finish_game():
        A.E("match.leg.p[match.cur].score = 40; save(); render()"); A.E("submitScore(40)")
        if A.E("!!pending"): A.E("finish(2)")
        if A.E("!!ddAsk"): A.E("answerDD(1)")
        until(lambda: admin("GET", f"games/{code}/session/games/{A.E('match.id')}", NS), 10); synced(devs, code)
    finish_game()
    B.E("dialog='quit'; render()")
    ok(G, "a guest's menu offers 'Save my finished games & leave'", B.pg.locator('[data-act="leaveSafe"]').count() == 1)
    B.click('[data-act="leaveSafe"]')
    until(lambda: not B.E("!!online"), 20)
    buid = B.E("user.uid")
    hist_b = until(lambda: admin("GET", f"users/{buid}/history", NS), 15) or {}
    sess = list(hist_b.values())[0] if hist_b else {}
    claims = admin("GET", f"games/{code}/claims", NS) or {}
    ok(G, "guest leaves: their finished game is saved to their stats, their seat is freed, the saved game is forgotten",
       len(sess.get("games") or []) == 1 and "1" not in (claims if isinstance(claims, dict) else {}) and not (isinstance(claims, list) and len(claims) > 1 and claims[1])
       and not B.E("localStorage.getItem(ONLINE_KEY)") and "Saved 1 finished game" in said(B), (sess.get("games"), claims, said(B)[-120:]))
    # the scoreboard carries on; at the end the host's own history holds both games
    A.E("dialog='rematch'; render()"); A.pg.locator('[data-act="rematchGo"]').first.click()
    until(lambda: A.E("!(match.over)"), 10)
    finish_game()
    A.E("endSession()"); auid = A.E("user.uid")
    hist_a = until(lambda: admin("GET", f"users/{auid}/history", NS), 20) or {}
    ok(G, "…the session ends normally: the host's history has both games", len((list(hist_a.values())[0] if hist_a else {}).get("games") or []) == 2, hist_a and list(hist_a.values())[0].get("games"))
    # leaving while offline: nothing is lost silently
    B2 = dev(br, "B2", "l-c@example.com", "Cy Guest"); A3 = dev(br, "A3", "l-d@example.com", "Di Host")
    code2 = t4.host(A3, "501", ["Di Host", "Cy Guest"], 1, 1)
    if code2:
        t4.join(B2, A3, code2, 1, link=True)
        offline(B2); B2.E("dialog='quit'; render()"); B2.click('[data-act="leaveSafe"]')
        until(lambda: B2.E("dialog==='confirm'"), 10)
        txt = B2.pg.evaluate("()=>document.body.innerText")
        ok(G, "leaving while offline: it asks first, explaining the finished games couldn't be saved yet", "couldn't be saved right now" in txt and B2.E("!!online"), txt[:200])
        offline(B2, False)
    errs = sum((d.errs for d in (A, B, B2, A3)), [])
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, B, B2, A3): d.ctx.close()

LOCAL_BUILD = """(cfg)=>T(`(async()=>{
  prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; dialog=null; match=null; entry='';
  Object.assign(settings,{game:'${cfg.game}',players:${JSON.stringify(cfg.players)},firstThrow:'0',teams:'0',bot:0,sets:15,legs:15,legStart:'alt',links:[]}); settings.pids=[];
  startMatch(); screen='game'; render(); return 1; })()`)"""

def local(br):
    G = "LOCAL"
    L = dev(br, "L", "loc-a@example.com", "Ann")
    L.pg.evaluate(LOCAL_BUILD, {"game": "cricket", "players": ["Ann", "Bob"]})
    t0 = time.time(); r = drive(L, quiet=False, legs=150, every=500, pause=0); el = time.time() - t0
    doc = L.E("localStorage.getItem(KEY3).length"); full = L.E("JSON.stringify(match).length")
    until(lambda: L.E("localArc.ok.length && localArc.ok.every(Boolean)"), 20); time.sleep(0.5); L.E("save()")
    nb = L.E("localArc.s.length"); per_ms = el * 1000 / max(1, r["acts"])
    M["local_cricket_150_legs"] = dict(actions=r["acts"], full_bytes=full, localstorage_bytes=L.E("localStorage.getItem(KEY3).length"), idb_blocks=nb, ms_per_action=round(per_ms, 1))
    ok(G, f"long local match ({r['legs']} legs, {full:,} B): saved as a small document ({M['local_cricket_150_legs']['localstorage_bytes']:,} B) + {nb} blocks in IndexedDB, {per_ms:.1f} ms per action",
       M["local_cricket_150_legs"]["localstorage_bytes"] < 120000 and nb > 0, M["local_cricket_150_legs"])
    before = L.pg.evaluate(t4.RAW); steps = L.E("hist.length"); hs = L.E("JSON.stringify(hist.slice(-25))")
    L.pg.reload(); until(lambda: L.E("typeof localLoading!=='undefined' && !localLoading && !!match"), 30); L.pg.evaluate(HOOK)
    ok(G, "reload: the whole match comes back byte-identical, with all its undo steps", L.pg.evaluate(t4.RAW) == before and L.E("hist.length") == steps and L.E("JSON.stringify(hist.slice(-25))") == hs, (L.E("hist.length"), steps))
    # undo across the leg end, then the same play again
    L.E("prefs.anim=false; screen='game'; render()")
    for _ in range(30): L.E("undo()")
    ok(G, "30 undos after the reload work (across a leg end)", L.E("hist.length") == steps - 30)
    # storage exhaustion: reported, never silent; the game goes on
    L.E("window.__set = localStorage.setItem.bind(localStorage); Storage.prototype.setItem = function(){ const e = new Error('The quota has been exceeded.'); e.name = 'QuotaExceededError'; throw e; }")
    r2 = drive(L, quiet=False, maxActs=3, every=1, pause=0)
    txt = said(L); b = bar(L)
    ok(G, "storage full: one clear warning (and a lasting note in the bar); scoring carries on", "storage is full" in txt and "Storage full" in b and r2["acts"] == 3, (txt[-160:], b))
    L.E("Storage.prototype.setItem = function(k, v){ return window.__set(k, v); }; storageWarned = false")
    # a lost block: the scores come back; earlier turns are reported missing (and the recap says so)
    L.E("save()"); until(lambda: L.E("localArc.ok.every(Boolean)"), 20); L.E("save()")
    key = L.E("`${match.id}/3`")
    L.pg.evaluate("(k)=>new Promise(r=>{ const q = indexedDB.open('dartsScorer'); q.onsuccess = ()=>{ const tx = q.result.transaction('blocks','readwrite'); tx.objectStore('blocks').delete(k); tx.oncomplete = ()=>r(1); }; })", key)
    sc = L.E("JSON.stringify(match.leg.p.map(p=>p.score||p.marks))"); sets = L.E("JSON.stringify(match.players.map(p=>[p.sets,p.legs]))")
    L.pg.reload(); until(lambda: L.E("typeof localLoading!=='undefined' && !localLoading && !!match && !!user && screen!=='loading'"), 30); L.pg.evaluate(HOOK)
    L.E("screen='game'; render()")
    ok(G, "a lost saved block: the match still resumes with complete scores, and a lasting note says earlier turns are missing",
       L.E("JSON.stringify(match.players.map(p=>[p.sets,p.legs]))") == sets and L.E("localPartialFor===match.id") and "couldn't be read" in bar(L),
       (bar(L), L.E("localPartialFor"), L.E("match.id"), L.E("JSON.stringify(match.players.map(p=>[p.sets,p.legs]))"), sets, L.E("screen")))
    rec = json.loads(L.E("JSON.stringify(buildRecord(match))"))
    html = L.E("reportHtml([buildRecord(match)], null, null)")
    ok(G, "…its record is marked, and the recap opens with an 'Incomplete turn history' warning", rec.get("partialLog") and "Incomplete turn history" in html)
    errs = L.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])
    L.ctx.close()

def missing(br):
    G = "MISSING"
    A = dev(br, "A", "m-a@example.com", "Ann Host")
    S = dev(br, "S", "m-s@example.com", "Sue Watch")
    code = t4.host(A, "501", ["Ann Host", "Bo"], 15, 15)
    t4.join(S, A, code, watch=True)
    drive(A, quiet=False, legs=12, every=20, pause=30); synced([A, S], code)
    mid = A.E("match.id"); n = state(code)["arc"]["n"]
    # the database loses a block while the scoreboard runs: it is put back at once
    admin("DELETE", f"games/{code}/arc/{mid}/2", NS)
    back = until(lambda: admin("GET", f"games/{code}/arc/{mid}/2", NS), 10)
    ok(G, f"a block lost from the database ({n} blocks) is put back by the scoreboard within seconds (no new revision)", bool(back))
    # a late spectator while a block is missing and the scoreboard is offline: scores now, warning, history later
    offline(A); time.sleep(1)
    admin("DELETE", f"games/{code}/arc/{mid}/4", NS)
    L = dev(br, "L", "m-l@example.com", "Lee Late")
    L.click(".home-online"); L.pg.fill("#joincode", code); L.click('[data-act="join"]'); until(lambda: L.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
    L.click('.ov [data-jrole="spectator"]'); L.click('[data-act="confirmJoin"]')
    offline(A, False); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 10)
    offline(A)                                                     # the scoreboard drops again before it can repair
    uid = A.pg.locator('.reqbar [data-req="allow"]').first.get_attribute("data-u")
    admin("PATCH", f"games/{code}", NS, json.dumps({f"members/{uid}": {"role": "spectator", "name": "Lee Late"}, f"results/{uid}/join": {"ok": True, "rev": 0}}).encode())
    until(lambda: "still loading" in bar(L), 25)
    ok(G, "joining while history is missing: the scores show at once, with a note that earlier turns are still loading",
       L.E("match && JSON.stringify(match.players.map(p=>[p.sets,p.legs]))") == A.E("JSON.stringify(match.players.map(p=>[p.sets,p.legs]))"), bar(L))
    offline(A, False); until(lambda: admin("GET", f"games/{code}/arc/{mid}/4", NS), 20)
    until(lambda: L.E("match.tlog.length") == A.E("match.tlog.length"), 20)
    ok(G, "…the scoreboard reconnects and repairs: the late device gets the whole match, the note clears", norm(L) == norm(A) and not bar(L), bar(L))
    # the scoreboard reloads while blocks are missing online: it uses its own saved copy and repairs
    A.E("save()"); until(lambda: A.E("localArc.ok.length && localArc.ok.every(Boolean)"), 20); A.E("save()")
    for i in (0, 1): admin("DELETE", f"games/{code}/arc/{mid}/{i}", NS)
    A.pg.reload(); until(lambda: A.pg.locator(".home-online").count(), 30); A.pg.add_style_tag(content=h.HIDE)
    A.click(".home-online"); A.click('[data-act="rejoin"]'); until(lambda: A.E("online && online.host && screen==='game'"), 30)
    until(lambda: admin("GET", f"games/{code}/arc/{mid}/0", NS) and admin("GET", f"games/{code}/arc/{mid}/1", NS), 20)
    A.pg.evaluate(HOOK)
    ok(G, "scoreboard reload with blocks missing online: rebuilt from its own saved copy, the blocks are put back", norm(A) == norm(S))
    # a finished game whose blocks were lost after the end: the recap says so; stats are complete
    A.E("match.leg.p[match.cur].score = 40; for(const p of match.players) p.sets = p===match.players[match.cur] ? 7 : p.sets; save(); render()")
    drive(A, quiet=False, every=20, pause=30)
    until(lambda: admin("GET", f"games/{code}/session/games/{mid}", NS), 20); synced([A, S, L], code)
    for i in (5, 6): admin("DELETE", f"games/{code}/arc/{mid}/{i}", NS)
    A.ctx.close()                                                   # the scoreboard is gone: nobody repairs
    admin("PATCH", f"games/{code}", NS, json.dumps({"session/ended": int(time.time() * 1000), "lobby/ended": True}).encode())
    until(lambda: S.E("dialog==='summary'"), 20)
    html = S.E("summaryHtml || ''")
    ok(G, "session ends with a game's blocks missing: the recap opens with 'Incomplete turn history', results and stats still there",
       "Incomplete turn history" in html and "Results, scores and saved stats are complete" in html, html[:300])
    errs = sum((d.errs for d in (A, S, L)), [])
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (S, L): d.ctx.close()

def extreme(br):
    """8 players, best of 15 sets of best of 15 legs, winners rotating through all 8: first to 8 legs means up
    to 57 legs a set and 57 sets (3,249 legs). Built on the scoreboard in chunks (each chunk one write)."""
    G = "EXTREME"
    A = dev(br, "A", "x-a@example.com", "Ann Host")
    B = dev(br, "B", "x-b@example.com", "Bob Guest")
    S = dev(br, "S", "x-s@example.com", "Sue Watch")
    names = ["Ann Host", "Bob Guest"] + [f"Player {i}" for i in range(3, 9)]
    code = t4.host(A, "cricket", names, 15, 15)
    t4.join(B, A, code, 1, link=True); t4.join(S, A, code, watch=True)
    devs = [A, B, S]
    win = list(range(8)); legs = 0; t_build = 0; chunks = 0
    total = int(os.environ.get("P5_EXTREME_LEGS", "3240"))
    while legs < total:
        r = drive(A, quiet=True, legs=min(120, total - legs), winners=win, hitOthers=True, winDarts=1)
        legs += r["legs"]; t_build += r["ms"]; chunks += 1
        t0 = time.time(); synced(devs, code, 300); M.setdefault("extreme_sync_s", []).append(round(time.time() - t0, 1))
        if r["over"] == "match": break
    full = A.E("JSON.stringify(match).length"); tl = A.E("match.tlog.length"); st = state(code)
    M["extreme"] = dict(legs_built=legs, chunks=chunks, build_ms=t_build, full_bytes=full, tlog=tl, active=len(st.get("match", "")), blocks=st.get("arc", {}).get("n"),
                       sets=A.E("JSON.stringify(match.players.map(p=>p.sets))"))
    ok(G, f"theoretical worst case built: {legs:,} legs, {tl:,} turn-log entries, whole match {full/1e6:.1f} MB, state {M['extreme']['active']:,} B, every device identical",
       norm(A) == norm(B) == norm(S) and M["extreme"]["active"] < 30000, M["extreme"])
    # live play on top of it: per-action bytes and time
    s0 = {d.label: d.down for d in devs}; t0 = time.time()
    r = drive(A, quiet=False, winners=win, hitOthers=True, winDarts=1, every=1, pause=15, maxActs=200)
    el = time.time() - t0; synced(devs, code, 120)
    commits = rev(code) - st["rev"]
    per = {d.label: (d.down - s0[d.label]) / max(1, commits) for d in devs}
    M["extreme_live"] = dict(acts=r["acts"], commits=commits, s_per_action_incl_15ms_pause=round(el / max(1, r["acts"]), 3), download_per_commit=per)
    ok(G, f"live play at {full/1e6:.1f} MB: {per['S']:,.0f} B per saved score to the spectator, {el/max(1,r['acts'])*1000:.0f} ms per action on the scoreboard; identical",
       per["S"] < 30000 and norm(A) == norm(B) == norm(S), (M["extreme_live"], [(d.label, d.E("online.rev"), d.E("match.tlog.length"), d.E("JSON.stringify(match.tlog.slice(-2))"), d.E("JSON.stringify({cur:match.cur, over:match.over, turn:match.turn})")) for d in devs], rev(code), norm(A) == norm(B), norm(A) == norm(S)))
    # saving on the scoreboard: small document, blocks in IndexedDB
    until(lambda: A.E("localArc.ok.length>0 && localArc.ok.every(Boolean)"), 60); A.E("save()")
    M["extreme_local"] = dict(localstorage_bytes=A.E("localStorage.getItem(KEY3).length"), idb_blocks=A.E("localArc.s.length"))
    ok(G, f"…saved on the device as {M['extreme_local']['localstorage_bytes']:,} B in localStorage + {M['extreme_local']['idb_blocks']:,} IndexedDB blocks", M["extreme_local"]["localstorage_bytes"] < 200000, M["extreme_local"])
    # a late spectator downloads the history once
    L = dev(br, "L", "x-l@example.com", "Lee Late"); l0 = L.down; t0 = time.time()
    t4.join(L, A, code, watch=True); until(lambda: L.E("match && match.tlog.length") == A.E("match.tlog.length"), 300)
    M["extreme_late_join"] = dict(bytes=L.down - l0, seconds=round(time.time() - t0, 1))
    ok(G, f"late spectator: whole {full/1e6:.1f} MB history arrives once ({M['extreme_late_join']['bytes']/1e6:.1f} MB, {M['extreme_late_join']['seconds']} s), identical", norm(L) == norm(A), M["extreme_late_join"])
    # play to the end: record, recap and both players' history
    t0 = time.time(); r3 = drive(A, quiet=False, winners=win, hitOthers=True, winDarts=1, every=1, pause=10); synced(devs + [L], code, 300)
    mid = A.E("match.id"); rs = until(lambda: admin("GET", f"games/{code}/session/games/{mid}", NS), 30) or ""
    hA = A.E("hash32(JSON.stringify(match.tlog))")
    hB = B.pg.evaluate("(a)=>T(`(async()=>hash32(JSON.stringify((await recordFull('${a[0]}', ${JSON.stringify(a[1])})).tlog)))()`)", [code, rs]) if rs else None
    M["extreme_end"] = dict(final_legs=r3["legs"], over=r3["over"], record_bytes=len(rs), seconds=round(time.time() - t0, 1),
                            sets=A.E("JSON.stringify(match.players.map(p=>p.sets))"), full_bytes=A.E("JSON.stringify(match).length"))
    ok(G, f"…played to the end ({r3['legs']} more legs, {M['extreme_end']['sets']} sets): record {len(rs):,} B (cap 400,000), its turn log rebuilt from {state(code)['arc']['n']:,} blocks equals the match",
       r3["over"] == "match" and 0 < len(rs) <= 400000 and hA == hB, M["extreme_end"])
    t0 = time.time(); A.E("endSession()")
    until(lambda: S.E("dialog==='summary'"), 300)
    M["extreme_recap"] = dict(summary_html_bytes=S.E("(summaryHtml||'').length"), seconds=round(time.time() - t0, 1))
    for d, i in ((A, 0), (B, 1)):
        uid = d.E("user.uid"); hn = until(lambda: admin("GET", f"users/{uid}/history", NS), 120) or {}
        sess = list(hn.values())[0] if hn else {}
        ok(G, f"session end: {'host' if i==0 else 'guest'} history saved for the {M['extreme_end']['full_bytes']/1e6:.1f} MB match", len(sess.get("games") or []) == 1 and sess.get("raws"), list(sess.keys()))
    ok(G, f"recap built ({M['extreme_recap']['summary_html_bytes']/1e6:.1f} MB of HTML, {M['extreme_recap']['seconds']} s)", M["extreme_recap"]["summary_html_bytes"] > 0, M["extreme_recap"])
    errs = sum((d.errs for d in (A, B, S, L)), [])
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, B, S, L): d.ctx.close()

def main():
    site = os.path.join(OUT, "site")
    h.build_site(os.path.join(site, "new"), h.wt_src, NS); h.set_rules(NS, "final")
    srv = h.serve(site)
    only = os.environ.get("P5_ONLY")
    with sync_playwright() as p:
        h.Dev.__init__.__defaults__ = ("new", True)
        for name, fn in (("net", net), ("leave", leave), ("local", local), ("missing", missing), ("extreme", extreme)):
            if only and name not in only.split(","): continue
            br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
            try: fn(br)
            except Exception as e:
                import traceback; traceback.print_exc(); ok(name, f"{name} completed", False, e)
            br.close()
    srv.shutdown()
    json.dump({"results": h.R, "measure": M}, open(os.path.join(OUT, "phase5_results.json"), "w"), indent=1, default=str)
    print("MEASURE", json.dumps(M, default=str))
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
