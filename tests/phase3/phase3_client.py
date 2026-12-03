#!/usr/bin/env python3
"""Security Hardening V1, Phase 3: host-authoritative scoring (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase3/phase3_client.py"

1. EQUIVALENCE: for all 21 games, a seeded random tap sequence is played on a local reference game,
   then replayed ONLINE: each tap on the phone that owns that turn (host = side 1, guest = side 2;
   prompts on the thrower's phone). The scoreboard's final match and the guest's view must be
   byte-identical to the local reference (ids/timestamps/random death animation removed).
2. REJECTIONS / RECOVERY / DUPLICATES / RECONNECT / UI (remove, block, reserved request space, a11y).
"""
import json, os, random, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
import phase2_client as h
from playwright.sync_api import sync_playwright

OUT = os.path.join(h.ROOT, "tests", "phase3", "out"); os.makedirs(OUT, exist_ok=True)
ok, until, admin, Dev = h.ok, h.until, h.admin, h.Dev
GAMES = ["601","501","301","101","medley","cricket","cutthroat","hammer","killer","halveit","shanghai","baseball","golf","atc","atcd","atct","bobs","countup","jdc","c121","catch40"]
STEPS = int(os.environ.get("P3_STEPS", "60"))
SKIP = ["quit","rules","closeRules","toSetup","share","copyInvite","copyWatch","endConfirm","endSession","rematch","rematchGo","nextGame","newGame","home","settings",
        "menu","abandon","abandonKeep","abandonDrop","closeSummary","rand","coEnd","doConfirm","takeOver","resetInvites","closeJoin","openJoin","cancelJoin","camLink","camOff"]
CANDS = """(skip)=>{const sel = document.querySelector('.ov') ? '.ov button' : '.dock button, .board button, .kl button, [data-remainder]';   // a dialog blocks the keypad, as for a real user
  const els=[...document.querySelectorAll(sel)]
  .filter(b=>b.offsetParent && !b.disabled && !b.closest('.hdr') && !b.closest('.reqslot') && !skip.includes(b.dataset.act));
  const seen=new Set(); const out=[];
  for(const b of els){ const ds=Object.assign({}, b.dataset); const k=JSON.stringify(ds); if(!Object.keys(ds).length || seen.has(k)) continue; seen.add(k); out.push({ds, ov: !!b.closest('.ov')}); }
  return out; }"""
CLICK = """(ds)=>{const sel=Object.entries(ds).map(([k,v])=>'[data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase())+'="'+CSS.escape(v)+'"]').join('');
  const b=[...document.querySelectorAll(sel)].find(x=>x.offsetParent && !x.disabled); if(!b) return 'missing '+sel; b.click(); return 'ok'; }"""
NORM = """()=>T(`(()=>{ if(!match) return null; const c=JSON.parse(JSON.stringify(match)); delete c.id; delete c.by; delete c.byu; delete c.started;
  (c.tlog||[]).forEach(e=>{ delete e.t; delete e.dth; }); return JSON.stringify(c); })()`)"""
UI = """()=>T(`JSON.stringify({p:!!pending, dd:!!ddAsk, co:!!coAsk, e:entry, cork:!!(match&&match.cork)})`)"""

def local_reference(br, game, seed, nplayers=2, teams=0):
    D = Dev(br, f"ref-{game}"); D.open()
    D.pg.wait_for_selector("#authform", timeout=30000)
    D.E("prefs.anim=false; prefs.halveFx=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs(); FIREBASE_CONFIG; online=null")
    tof = json.dumps([i % teams for i in range(nplayers)]) if teams else "[]"
    D.E(f"dialog=null; match=null; entry=''; Object.assign(settings,{{game:'{game}',players:{json.dumps([f'P{i+1}' for i in range(nplayers)])},firstThrow:'0',teams:'{teams}',teamOf:{tof},bot:0,sets:1,legs:2,lives:3,coAttempts:4,cuRounds:4,shRounds:4,links:[]}}); settings.pids=[]; startMatch(); screen='game'; render()")
    D.pg.add_style_tag(content=h.HIDE)
    init = D.E("JSON.stringify(match)")
    rng = random.Random(seed); taps = []; prev_side = None; muts = []
    for k in range(STEPS):
        pre = D.pg.evaluate(NORM); cur = D.E("match && match.cur"); over = D.E("!!(match && match.over && match.over.type==='match')")
        if over: break
        cands = D.pg.evaluate(CANDS, SKIP)
        if not cands: break
        c = cands[rng.randrange(len(cands))]
        act = c["ds"].get("act")
        is_undo = act == "undo" or (act == "back" and not json.loads(D.pg.evaluate(UI))["e"])
        if is_undo: side = muts[-1] if muts else cur          # online, only the phone that made the change being undone may undo it
        elif act in ("nextLeg", "corkWin", "corkGame"): side = 0
        elif c["ov"] or "dd" in c["ds"] or "fin" in c["ds"] or "cofin" in c["ds"]: side = prev_side if prev_side is not None else cur
        else: side = cur
        h0 = D.E("hist.length")
        r = D.pg.evaluate(CLICK, c["ds"]); time.sleep(0.02)
        taps.append({"ds": c["ds"], "side": side, "pre": pre, "ui": D.pg.evaluate(UI)})
        dh = D.E("hist.length") - h0                       # undo steps added (or removed) by this tap
        if dh > 0: muts.extend([side] * dh)
        elif dh < 0: del muts[len(muts) + dh:]
        if act not in ("nextLeg", "corkWin", "corkGame"): prev_side = side
    final = D.pg.evaluate(NORM)
    D.ctx.close()
    return init, taps, final

def equivalence(br, ns, nplayers=2, teams=0, games=GAMES, owners=None, tag="EQ", seed0=100, accounts=("a3", "b3", "c3")):
    """owners: side -> device index (0 = scoreboard, 1 = guest B, 2 = guest C)"""
    G = tag
    nsides = teams or nplayers
    owners = owners or {i: (0 if i == 0 else 1 + (i - 1) % 2) for i in range(nsides)}
    ndev = max(owners.values()) + 1
    devs = [Dev(br, ["A", "B", "C"][k]).open().auth(f"{accounts[k]}@example.com", ["Ann Host", "Bob Guest", "Cat Guest"][k]) for k in range(ndev)]
    A = devs[0]
    for d in devs: d.E("prefs.anim=false; prefs.halveFx=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    A.E(f"settings.game='501'; settings.players={json.dumps([f'P{i+1}' for i in range(nsides)])}; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15)
    A.click('.ov [data-act="closeDlg"]')
    for k in range(1, ndev):
        d = devs[k]
        d.click(".home-online"); d.pg.fill("#joincode", code); d.click('[data-act="join"]'); until(lambda: d.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
        d.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8); A.click('.reqbar [data-req="allow"]')
        mine = [i for i, o in owners.items() if o == k]
        until(lambda: d.pg.locator(f'.ov [data-claim="{mine[0]}"]').is_visible(), 10)
        for i in mine: d.click(f'[data-claim="{i}"]')
        d.click('[data-act="confirmJoin"]')
        until(lambda: d.E("myClaims().join()") == ",".join(map(str, mine)), 10)
    for i, o in owners.items():                # the scoreboard holds its own sides
        if o == 0 and i != 0: A.E(f"toggleClaim({i})"); time.sleep(0.3)
    results = []
    for gi, game in enumerate(games):
        init, taps, final = local_reference(br, game, seed0 + gi, nplayers, teams)
        A.E(f"match = JSON.parse({json.dumps(init)}); match.cur = match.cur||0; hist=[]; entry=''; pending=null; ddAsk=null; coAsk=null; sideUi={{}}; save(); render()")
        until(lambda: all(d.pg.evaluate(NORM) == A.pg.evaluate(NORM) for d in devs[1:]), 10)
        problems = []
        for i, t in enumerate(taps):
            d = devs[owners.get(t["side"], 0)]
            if not until(lambda: all(x.pg.evaluate(NORM) == t["pre"] for x in devs) and not any(x.E("gOut.length") for x in devs[1:]), 10):
                diag = []
                for x in devs:
                    st = x.pg.evaluate(NORM)
                    if st != t["pre"]:
                        a, b = json.loads(st) if st else {}, json.loads(t["pre"])
                        diag.append((x.label, [k for k in set(a) | set(b) if a.get(k) != b.get(k)], (a.get("cur"), len(a.get("tlog") or []), (a.get("tlog") or [None])[-1]), (b.get("cur"), len(b.get("tlog") or []), (b.get("tlog") or [None])[-1]), [(tt["side"], tt["ds"]) for tt in taps[max(0,i-4):i]], x.E("JSON.stringify({rev:online&&online.rev, out:gOut.length, ui:sideUi&&Object.keys(sideUi)})")))
                problems.append(f"tap {i}: not in sync before {t['ds']} {diag}"); print("DIAG", problems[-1], flush=True); break
            r = d.pg.evaluate(CLICK, t["ds"])
            if r != "ok": problems.append(f"tap {i}: {r} on side {t['side']}"); break
        same = until(lambda: all(x.pg.evaluate(NORM) == final for x in devs) and not any(x.E("gOut.length") for x in devs[1:]), 12)
        guest_taps = sum(1 for t in taps if owners.get(t["side"], 0) != 0)
        ok(G, f"{game} ({nplayers}p{', ' + str(teams) + ' teams' if teams else ''}): {len(taps)} taps ({guest_taps} on guest phones) -> every device byte-identical to local play",
           bool(same) and not problems, problems[:1] or "")
        results.append((game, len(taps), guest_taps, bool(same) and not problems))
    errs = sum((d.errs for d in devs), [])
    ok(G, f"no JavaScript errors during the {tag} replay", not errs, errs[:3])
    for d in devs: d.ctx.close()
    return results

def behaviour(br, ns):
    G = "P3"
    A = Dev(br, "A").open().auth("a4@example.com", "Ann Host")
    B = Dev(br, "B").open().auth("b4@example.com", "Bob Guest")
    S = Dev(br, "S").open().auth("s4@example.com", "Sue Watch")
    for d in (A, B, S): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    A.E("settings.game='501'; settings.legs=3; settings.players=['Ann Host','Bob Guest']; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15); A.click('.ov [data-act="closeDlg"]')
    dock0 = A.pg.evaluate("()=>{const r=document.querySelector('.dock').getBoundingClientRect(); return [r.top, r.height]}")
    B.click(".home-online"); B.pg.fill("#joincode", code); B.click('[data-act="join"]'); until(lambda: B.pg.locator('.ov [data-act="confirmJoin"]').count(), 8); B.click('[data-act="confirmJoin"]')
    until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8)
    dock1 = A.pg.evaluate("()=>{const r=document.querySelector('.dock').getBoundingClientRect(); return [r.top, r.height]}")
    ok(G, "reserved request space: the keypad doesn't move when a request appears", dock0 == dock1, (dock0, dock1))
    A.axe("reserved join-request space with a request", scope=".reqslot")
    A.click('.reqbar [data-req="allow"]')
    dock2 = A.pg.evaluate("()=>{const r=document.querySelector('.dock').getBoundingClientRect(); return [r.top, r.height]}")
    ok(G, "reserved request space: the keypad doesn't move when the request goes", dock0 == dock2, (dock0, dock2))
    until(lambda: B.pg.locator('.ov [data-claim="1"]').is_visible(), 10); B.click('[data-claim="1"]'); B.click('[data-act="confirmJoin"]'); until(lambda: B.E("myClaims().join()") == "1", 10)
    rev = lambda: admin("GET", f"games/{code}/state/rev", ns)
    buid = B.E("user.uid")
    # --- guest scoring + prompts on the thrower's phone ---
    A.click('[data-score="60"]'); until(lambda: B.E("isMyTurn()"), 8); r0 = rev()
    for ch in "41": B.click(f'.dock .pad .k[data-digit="{ch}"]')
    B.click('.dock [data-act="enter"]'); until(lambda: rev() == r0 + 1, 8)
    ok(G, "guest types a total + ENTER: applied by the scoreboard as one revision", rev() == r0 + 1 and A.E("match.leg.p[1].score") == 460)
    A.click('[data-score="100"]'); until(lambda: B.E("isMyTurn()"), 8)
    A.E("match.leg.p[1].score = 40; save(); render()"); until(lambda: B.E("match.leg.p[1].score") == 40, 8); r1 = rev()
    for ch in "40": B.click(f'.dock .pad .k[data-digit="{ch}"]')
    B.click('.dock [data-act="enter"]')
    ok(G, "checkout prompt (darts used) shows on the thrower's phone only", until(lambda: B.pg.locator('.ov [data-fin]').count(), 6) and not A.pg.locator('.ov [data-fin]').count() and rev() == r1)
    B.axe("guest checkout prompt")
    B.click('.ov [data-fin="2"]')
    ok(G, "the prompt answer travels with the turn: leg won on the scoreboard", until(lambda: A.E("match.players[1].legs") == 1, 8) and rev() == r1 + 1)
    if until(lambda: B.pg.locator('.ov [data-dd]').count(), 3):
        r2 = rev(); B.click('.ov [data-dd="1"]')
        ok(G, "darts-at-double question answered on the thrower's phone, applied once", until(lambda: rev() == r2 + 1, 8))
    for d in (A, B):
        if d.pg.locator('.ov [data-act="nextLeg"]').count(): d.click('.ov [data-act="nextLeg"]'); break
    until(lambda: A.E("!match.over") and B.E("!match.over"), 8)
    # --- forged / malformed intents (written straight to the database by the guest account) ---
    def forge(calls, side=1, base=None, iid=None):
        js = f"""async()=>{{ try{{ const ref = {('gref(online.code,"intents/' + iid + '")') if iid else 'gref(online.code,"intents").push()'}; const id = ref.key;
          await ref.set({{ uid:user.uid, side:{side}, baseRev:{'online.rev' if base is None else base}, calls:{json.dumps(calls)}, t:firebase.database.ServerValue.TIMESTAMP }});
          return id; }}catch(e){{ return null; }} }}"""
        iid2 = B.pg.evaluate("async c=>{ return await T(c); }", f"({js})()")
        if not iid2: time.sleep(0.5); return None, None
        res = until(lambda: admin("GET", f"games/{code}/results/{buid}/{iid2}", ns), 8)
        return iid2, res
    until(lambda: A.E("match.cur") == 0 or A.E("match.cur") == 1, 3)
    if A.E("match.cur") != 0: A.E("match.cur=0; save(); render()"); time.sleep(0.6)
    rb = rev()
    _, r = forge('[{"score":"60"}]')
    ok(G, "rejected: out-of-turn intent (state unchanged, reason returned)", r and r.get("ok") is False and "turn" in r.get("reason", "") and rev() == rb, r)
    A.click('[data-score="45"]'); until(lambda: rev() == rb + 1, 8); rb = rev()
    _, r = forge('[{"score":"181"}]')
    ok(G, "rejected: impossible value", r and r.get("ok") is False and rev() == rb, r)
    _, r = forge('[{"score":"60","x":"1"}]')
    ok(G, "rejected: unknown field in an event", r and r.get("ok") is False and "understood" in r.get("reason", "") and rev() == rb, r)
    _, r = forge('[{"act":"rematchGo"}]')
    ok(G, "rejected: action that only the scoreboard may do", r and r.get("ok") is False and rev() == rb, r)
    _, r = forge('not json')
    ok(G, "rejected: malformed intent", r and r.get("ok") is False and rev() == rb, r)
    _, r = forge('[{"score":"60"}]', base=rb - 1)
    ok(G, "rejected: stale base revision (the game moved on)", r and r.get("ok") is False and "moved on" in r.get("reason", "") and rev() == rb, r)
    _, r = forge('[{"act":"undo"}]')
    ok(G, "rejected: undo of another phone's score", r and r.get("ok") is False and "undo" in r.get("reason", "").lower() and rev() == rb, r)
    iid, r = forge('[{"score":"60"}]')
    ok(G, "accepted: valid intent applied once", r and r.get("ok") is True and rev() == rb + 1, r); rb = rev()
    A.click('[data-score="26"]'); until(lambda: rev() == rb + 1, 8); rb = rev()
    _, r = forge('[{"score":"60"}]', iid=iid, base=rb)
    ok(G, "duplicate: re-sending an applied intent id is rejected (no double scoring)", r and r.get("ok") is False and rev() == rb, r)
    _, r = forge('[{"score":"60"}]', side=0)
    ok(G, "rules: an intent for a player you don't hold is refused outright", r is None and rev() == rb)
    # --- rejected-action recovery in the UI ---
    until(lambda: B.E("isMyTurn()"), 6)
    A.E("intentQueue = intentQueue.then(()=>new Promise(r=>window.__go=r)); 0")   # hold the scoreboard's queue (test hook)
    before = A.pg.evaluate(NORM)
    B.click('[data-score="100"]')
    ok(G, "guest sees its own score immediately (optimistic)", until(lambda: B.E("match.leg.p[1].score") == A.E("match.leg.p[1].score") - 100, 4))
    A.E("pushState()")                                                                # the game moves on before the queued turn is processed
    A.pg.evaluate("()=>window.__go()")
    ok(G, "rejected turn: the guest's screen returns to the scoreboard's score and says why", until(lambda: B.pg.evaluate(NORM) == A.pg.evaluate(NORM) and "moved on" in (B.pg.evaluate("()=>(document.getElementById('sr-live')||{}).textContent||''")), 10))
    ok(G, "the rejection is announced to screen readers (role=alert)", B.pg.evaluate("()=>(document.getElementById('sr-live')||{}).getAttribute && document.getElementById('sr-live').getAttribute('role')") == "alert")
    # --- rapid taps: three darts in quick succession are applied in order, once each ---
    A.E("Object.assign(settings,{game:'cricket'}); startMatch(keepOf(match.players)); match.cur=1; save(); render()")
    until(lambda: B.E("match.game") == "cricket" and B.E("isMyTurn()"), 10); rc = rev()
    for dart in ('[data-n="20"][data-m="3"]', '[data-n="20"][data-m="3"]', '[data-n="19"][data-m="1"]'): B.pg.click(dart)
    ok(G, "rapid taps: 3 darts -> exactly 3 revisions, applied in order", until(lambda: rev() == rc + 3 and not B.E("gOut.length"), 10) and A.E("JSON.stringify(match.leg.p[1].marks)") == B.E("JSON.stringify(match.leg.p[1].marks)") and A.E("match.leg.p[1].marks[20]") == 3 and A.E("match.leg.p[1].marks[19]") == 1, A.E("JSON.stringify(match.leg.p[1].marks)"))
    B.click('.dock [data-act="undo"]') if B.pg.locator('.dock [data-act="undo"]').count() else B.click('.ib[data-act="undo"]')
    ok(G, "guest undo of its own dart: applied by the scoreboard", until(lambda: rev() == rc + 4 and A.E("match.leg.p[1].marks[19]") == 0, 8))
    # --- spectator ---
    sl = A.pg.evaluate("async()=>{ await T('loadInviteKeys()'); return T('inviteLink(\"spectator\")'); }")
    S.pg.goto(sl); until(lambda: S.E("online && myRole==='spectator'"), 15)
    S.pg.click('[data-n="20"][data-m="1"]', force=True) if S.pg.locator('[data-n="20"][data-m="1"]').count() else None
    time.sleep(0.6)
    ok(G, "spectator can't score (no intent written)", rev() == rc + 4 and not admin("GET", f"games/{code}/intents", ns))
    # --- reconnect: scoreboard closes; an intent sent just before survives and is applied once on return ---
    A.pg.close()
    until(lambda: not B.E("hostPresence"), 20)
    ok(G, "scoreboard offline: the guest's keypad locks with 'Scoreboard offline' (even on its own turn)", until(lambda: "Scoreboard offline" in B.pg.inner_text(".dock") and B.pg.locator(".dock.locked").count(), 8) and rev() == rc + 4)
    B.E("hostPresence={dev:'x'}; gameTap({n:'18', m:'1'})")                              # an intent already in flight when the scoreboard dropped
    until(lambda: admin("GET", f"games/{code}/intents", ns), 6)
    A.pg = A.ctx.new_page(); A.pg.goto(f"{h.ORIG}/new/index.html"); until(lambda: A.pg.locator(".home-online").count(), 30); A.pg.add_style_tag(content=h.HIDE)
    A.click(".home-online"); A.click('[data-act="rejoin"]')
    ok(G, "reconnected scoreboard applies the queued intent exactly once", until(lambda: rev() == rc + 5 and not admin("GET", f"games/{code}/intents", ns), 15) and until(lambda: B.E("match.leg.p[1].marks[18]") == 1 and not B.E("gOut.length"), 10))
    time.sleep(2)
    ok(G, "no duplicate after reconnect (revision stays)", rev() == rc + 5)
    B.pg.reload(); until(lambda: B.pg.locator(".home-online").count(), 30); B.pg.add_style_tag(content=h.HIDE); B.click(".home-online"); B.click('[data-act="rejoin"]')
    ok(G, "guest reload + rejoin: same state, can keep scoring", until(lambda: B.pg.evaluate(NORM) == A.pg.evaluate(NORM), 10))
    # --- Remove / Remove and block / Unblock ---
    A.click('[data-act="share"]'); A.pg.click(f'.ov [data-mem="remove"][data-u="{buid}"]'); A.click('.ov [data-act="doConfirm"]')
    ok(G, "Remove (no block): player loses access", until(lambda: not B.E("online"), 10) and not admin("GET", f"games/{code}/blocked/{buid}", ns))
    B.click(".home-online") if B.pg.locator(".home-online").count() else None
    B.E("dialog=null; screen='onlineLobby'; render()"); B.pg.fill("#joincode", code); B.click('[data-act="join"]'); until(lambda: B.pg.locator('.ov [data-act="confirmJoin"]').count(), 8); B.click('[data-act="confirmJoin"]')
    ok(G, "after Remove they can ask to join again", until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count() or A.pg.locator('.ov [data-req="allow"]').count(), 10))
    A.click('.ov [data-req="allow"]') if A.pg.locator('.ov [data-req="allow"]').count() else A.click('.reqbar [data-req="allow"]')
    until(lambda: (admin("GET", f"games/{code}/members/{buid}", ns) or {}).get("role"), 8)
    A.E("dialog='share'; render()"); until(lambda: A.pg.locator(f'.ov [data-mem="removeblock"][data-u="{buid}"]').count(), 8)
    A.pg.click(f'.ov [data-mem="removeblock"][data-u="{buid}"]'); A.click('.ov [data-act="doConfirm"]')
    ok(G, "Remove and block: blocked", until(lambda: admin("GET", f"games/{code}/blocked/{buid}", ns) is True, 8))
    until(lambda: A.pg.locator(f'.ov [data-mem="unblock"][data-u="{buid}"]').count(), 8)
    A.axe("share sheet with Remove / Remove and block / Unblock")
    A.pg.click(f'.ov [data-mem="unblock"][data-u="{buid}"]')
    ok(G, "Unblock: block lifted", until(lambda: admin("GET", f"games/{code}/blocked/{buid}", ns) is None, 8))
    errs = A.errs + B.errs + S.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])

def main():
    site = os.path.join(OUT, "site")
    h.build_site(os.path.join(site, "new"), h.wt_src, "demo-darts-p3")
    srv = h.serve(site)
    h.set_rules("demo-darts-p3", "final")
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        h.Dev.__init__.__defaults__ = ("new", True)
        for part in (behaviour, equivalence):
            try: part(br, "demo-darts-p3")
            except Exception as e:
                import traceback; traceback.print_exc(); ok(part.__name__, f"{part.__name__} completed", False, e)
                for i, c in enumerate(br.contexts):
                    for j, pg in enumerate(c.pages):
                        try: pg.screenshot(path=os.path.join(OUT, f"fail_{part.__name__}_{i}_{j}.png"))
                        except Exception: pass
        br.close()
    srv.shutdown()
    json.dump(h.R, open(os.path.join(OUT, "phase3_results.json"), "w"), indent=1)
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
