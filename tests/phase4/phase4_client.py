#!/usr/bin/env python3
"""Security Hardening V1, Phase 4: persistent undo, open-question continuity, account-based undo,
duplicate-free recovery (emulators only).

  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 phase4/phase4_client.py"
"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase3"))
import phase2_client as h, phase3_client as p3
from playwright.sync_api import sync_playwright

OUT = os.path.join(h.ROOT, "tests", "phase4", "out"); os.makedirs(OUT, exist_ok=True)
ok, until, admin, Dev = h.ok, h.until, h.admin, h.Dev
NS = "demo-darts-p4"
RAW = "()=>T('JSON.stringify(match)')"
VISITS = [20, 19, 18, 17, 15, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 20, 19, 18, 17, 16, 15, 14, 13]   # 25 small visits: never near a checkout

def undo_btn(d):
    for sel in ('.dock [data-act="undo"]', '.ib[data-act="undo"]'):
        if d.pg.locator(sel).count(): return d.pg.locator(sel).first
    return None

def rejoin(d):
    d.pg.reload(); until(lambda: d.pg.locator(".home-online").count(), 30); d.pg.add_style_tag(content=h.HIDE)
    d.click(".home-online"); d.click('[data-act="rejoin"]')

def host_game(A, players, game="501", legs=3):
    A.click(".home-online"); A.click('[data-act="onlineHostSetup"]')
    A.E(f"settings.game='{game}'; settings.legs={legs}; settings.sets=1; settings.players={json.dumps(players)}; settings.bot=0; settings.teams='0'; settings.firstThrow='0'; setupStep=3; render()")
    A.click('[data-act="host"]'); code = until(lambda: A.E("online && !online.creating && online.code"), 15); A.click('.ov [data-act="closeDlg"]')
    until(lambda: admin("GET", f"games/{code}/presence/host", NS), 8)
    return code

def join(d, A, code, seat, role_watch=False):
    d.click(".home-online"); d.pg.fill("#joincode", code); d.click('[data-act="join"]'); until(lambda: d.pg.locator('.ov [data-act="confirmJoin"]').count(), 8)
    if role_watch: d.click('.ov [data-jrole="spectator"]')
    d.click('[data-act="confirmJoin"]'); until(lambda: A.pg.locator('.reqbar [data-req="allow"]').count(), 8); A.click('.reqbar [data-req="allow"]')
    if role_watch: until(lambda: d.E("online && myRole==='spectator'"), 10); return
    until(lambda: d.pg.locator(f'.ov [data-claim="{seat}"]').is_visible(), 10); d.click(f'[data-claim="{seat}"]'); d.click('[data-act="confirmJoin"]')
    until(lambda: d.E("myClaims().join()") == str(seat), 10)

def undo_persistence(br):
    G = "UNDO"
    A = Dev(br, "A").open().auth("u-a@example.com", "Ann Host")
    S = Dev(br, "S").open().auth("u-s@example.com", "Sue Watch")
    for d in (A, S): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    code = host_game(A, ["Ann Host", "Unclaimed"])
    join(S, A, code, None, role_watch=True)
    rev = lambda: admin("GET", f"games/{code}/state/rev", NS)
    pre = []
    for v in VISITS:
        pre.append(A.pg.evaluate(RAW)); A.E(f"submitScore({v})"); time.sleep(0.05)
    ok(G, "25 scoreboard visits recorded (local history 25, cap 400)", A.E("hist.length") == 25)
    stored = admin("GET", f"games/{code}/undo", NS) or {}
    if isinstance(stored, list): stored = {str(i): v for i, v in enumerate(stored) if v is not None}     # REST returns 1..20 as an array
    keys = sorted(int(k) for k in stored); sizes = [len(v) for v in stored.values()]
    ok(G, "database keeps exactly the last 20 undo steps (undo/1..20) as small diffs", keys == list(range(1, 21)), (keys[:3], keys[-3:], f"max diff {max(sizes) if sizes else 0} chars"))
    json.dump({"undo_diff_chars": sizes}, open(os.path.join(OUT, "undo_diff_sizes.json"), "w"))
    rejoin(A)
    ok(G, "after a scoreboard reload: 20 undo steps restored", until(lambda: A.E("online && online.host") and A.E("hist.length") == 20, 15), A.E("hist.length"))
    exact = True
    for k in range(20):
        r0 = rev(); b = undo_btn(A); b.click(); until(lambda: rev() == r0 + 1, 8)
        if A.pg.evaluate(RAW) != pre[24 - k]: exact = False; print("   undo", k + 1, "differs"); break
    ok(G, "20 undos after reload: each restores the exact earlier state (byte-identical)", exact)
    ok(G, "spectator follows every undo", until(lambda: S.pg.evaluate(p3.NORM) == A.pg.evaluate(p3.NORM), 8))
    b = undo_btn(A); r0 = rev()
    if b and b.is_enabled(): b.click(); time.sleep(0.8)
    ok(G, "the 21st undo isn't available (state unchanged)", rev() == r0 and A.pg.evaluate(RAW) == pre[5])
    for v in (60, 45, 26): A.click(f'[data-score="{v}"]'); time.sleep(0.3)
    ok(G, "scoring continues after the undos; spectator in sync", until(lambda: rev() == r0 + 3 and S.pg.evaluate(p3.NORM) == A.pg.evaluate(p3.NORM), 8))
    # the same sequence locally must give the same match
    L = Dev(br, "L").open(); L.pg.wait_for_selector("#authform", timeout=30000)
    L.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    L.E("dialog=null; match=null; Object.assign(settings,{game:'501',players:['Ann Host','Unclaimed'],firstThrow:'0',teams:'0',bot:0,sets:1,legs:3,links:[]}); settings.pids=[]; startMatch(); screen='game'; render()")
    L.E(f"match.players.forEach((p,i)=>p.pid=({A.E('JSON.stringify(match.players.map(p=>p.pid))')})[i])")   # same profile links as online
    for v in VISITS: L.E(f"submitScore({v})")
    for _ in range(20): L.E("undo()")
    for v in (60, 45, 26): L.E(f"submitScore({v})")
    ln, an = L.pg.evaluate(p3.NORM), A.pg.evaluate(p3.NORM)
    if ln != an:
        import difflib; sm = difflib.SequenceMatcher(None, ln, an); print("   LOCALDIFF", [(o[0], ln[max(0,o[1]-80):o[2]+40], an[max(0,o[3]-80):o[4]+40]) for o in sm.get_opcodes() if o[0] != "equal"][:3])
    ok(G, "reload + 20 undos + new scoring == the same sequence played locally", ln == an)
    L.ctx.close()
    # takeover continuity
    for v in VISITS[:10]: A.E(f"submitScore({v})"); time.sleep(0.05)
    until(lambda: not A.E("commitsOut"), 15)        # Phase 6: the old scoreboard's writes have landed (a takeover mid-write is tested in phase6)
    window = A.E("JSON.stringify(hist.slice(-20))"); pre2 = [A.pg.evaluate(RAW)]
    A2 = Dev(br, "A2").open().auth("u-a@example.com")
    A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]'); until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 10); A2.click('[data-act="takeOver"]')
    ok(G, "takeover: the new scoreboard has the same 20-step undo history", until(lambda: A2.E("online && online.host") and A2.E("JSON.stringify(hist.slice(-20))") == window, 10),
       (A2.E("hist.length"), A2.E("!!(online && online.host)"), A.E("hist.length"), A2.toasts(), A2.E("JSON.stringify(hostPresence)"), A2.E("deviceId")))
    hw = json.loads(window); good = True
    for k in range(5):
        r0 = rev(); undo_btn(A2).click(); until(lambda: rev() == r0 + 1, 8)
        if A2.pg.evaluate(RAW) != hw[-1 - k]: good = False; break
    ok(G, "takeover: 5 undos on the new device restore the exact earlier states", good)
    A2.click('[data-score="60"]')
    ok(G, "takeover: scoring continues; old device and spectator follow", until(lambda: A.pg.evaluate(p3.NORM) == A2.pg.evaluate(p3.NORM) == S.pg.evaluate(p3.NORM), 8))
    errs = A.errs + A2.errs + S.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, A2, S): d.ctx.close()

def prompts_and_accounts(br):
    G = "CONT"
    A = Dev(br, "A").open().auth("c-a@example.com", "Ann Host")
    B = Dev(br, "B").open().auth("c-b@example.com", "Bob Guest")
    for d in (A, B): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    code = host_game(A, ["Ann Host", "Bob Guest"], legs=5)
    join(B, A, code, 1)
    rev = lambda: admin("GET", f"games/{code}/state/rev", NS)
    last_dd = lambda d: d.E("(()=>{const t=match.tlog; for(let i=t.length-1;i>=0;i--) if(t[i].dd!==undefined) return t[i].dd; return null})()")
    def to_b_turn():
        if A.E("match.cur") == 0: A.click('[data-score="26"]')
        until(lambda: B.E("isMyTurn()"), 8)
    def bust_b():                       # B on 40, scores 60: bust within checkout range -> "darts at double?" on B's phone
        A.E("match.leg.p[1].score = 40; save(); render()"); until(lambda: B.E("match.leg.p[1].score") == 40, 8)
        B.click('[data-score="60"]'); return until(lambda: B.pg.locator('.ov [data-dd]').count(), 8)
    # (1) account-based undo: B scores on phone 1, continues on phone 2 and undoes it there
    to_b_turn(); before = A.pg.evaluate(p3.NORM); r0 = rev()
    B.click('[data-score="45"]'); until(lambda: rev() == r0 + 1, 8)
    B2 = Dev(br, "B2").open().auth("c-b@example.com")
    B2.click(".home-online"); B2.pg.fill("#joincode", code); B2.click('[data-act="join"]'); until(lambda: B2.pg.locator('.ov [data-claim="1"]').is_visible(), 10)
    B2.click('[data-claim="1"]'); B2.click('[data-act="confirmJoin"]'); until(lambda: B2.E("myClaims().join()") == "1", 10)
    ok(G, "account-based undo: Undo is enabled on the same account's new phone", until(lambda: undo_btn(B2) and undo_btn(B2).is_enabled(), 8))
    undo_btn(B2).click()
    ok(G, "account-based undo: the new phone undoes the move made on the old phone", until(lambda: rev() == r0 + 2 and A.pg.evaluate(p3.NORM) == before, 8))
    B.ctx.close(); B = B2
    # (1b) long typing on a guest phone: 25 keys typed and deleted, an impossible total, then a real score
    to_b_turn(); r0 = rev(); before_s = A.E("match.leg.p[1].score")
    for k in range(25): B.click('.dock .pad .k[data-digit="9"]'); B.click('.dock [data-act="back"]')
    for ch in "3": B.click(f'.dock .pad .k[data-digit="{ch}"]')
    B.click('.dock [data-op="×"]')
    for ch in "218": B.click(f'.dock .pad .k[data-digit="{ch}"]')
    B.click('.dock [data-act="enter"]'); buf = B.E("gBuf.length")
    B.click('[data-score="45"]')
    ok(G, "guest phone: keys typed then deleted are not kept (buffer stays short), the next score is accepted once",
       until(lambda: rev() == r0 + 1 and A.E("match.leg.p[1].score") == before_s - 45, 8) and buf <= 6, (buf, rev() - r0))
    # (2) guest question survives a scoreboard reload
    to_b_turn(); ok(G, "guest bust opens 'darts at double' on the guest only", bust_b() and not A.pg.locator('.ov [data-dd]').count())
    until(lambda: admin("GET", f"games/{code}/prompts/1", NS), 8)
    rejoin(A); until(lambda: A.E("online && online.host"), 15)
    r0 = rev(); B.click('.ov [data-dd="2"]')
    ok(G, "after a scoreboard reload the guest's answer is accepted (stats kept)", until(lambda: rev() == r0 + 1 and last_dd(A) == 2, 8), last_dd(A))
    # (3) guest question survives a guest reload
    to_b_turn(); bust_b()
    until(lambda: admin("GET", f"games/{code}/prompts/1", NS), 8)
    rejoin(B)
    ok(G, "after the guest's phone reloads the question is shown again", until(lambda: B.pg.locator('.ov [data-dd]').count(), 10))
    r0 = rev(); B.click('.ov [data-dd="1"]')
    ok(G, "…and its answer is applied once", until(lambda: rev() == r0 + 1 and last_dd(A) == 1, 8))
    # (4) the scoreboard's own question survives its reload
    if A.E("match.cur") != 0: B.click('[data-score="26"]'); until(lambda: A.E("match.cur") == 0, 8)
    A.E("match.leg.p[0].score = 40; save(); render()"); A.click('[data-score="60"]')
    ok(G, "scoreboard's own question opens", until(lambda: A.pg.locator('.ov [data-dd]').count(), 6))
    until(lambda: admin("GET", f"games/{code}/prompts/h", NS), 8)
    rejoin(A)
    ok(G, "after reloading, the scoreboard shows its own question again", until(lambda: A.pg.locator('.ov [data-dd]').count(), 15))
    r0 = rev(); A.click('.ov [data-dd="3"]')
    ok(G, "…and the answer is saved", until(lambda: rev() == r0 + 1 and last_dd(A) == 3, 8))
    # (5) guest question survives a same-account takeover
    to_b_turn(); bust_b(); until(lambda: admin("GET", f"games/{code}/prompts/1", NS), 8)
    A2 = Dev(br, "A2").open().auth("c-a@example.com")
    A2.click(".home-online"); A2.pg.fill("#joincode", code); A2.click('[data-act="join"]'); until(lambda: A2.pg.locator('.ov [data-act="takeOver"]').is_visible(), 10); A2.click('[data-act="takeOver"]')
    until(lambda: A2.E("online && online.host") and A.E("online && online.host") is False, 10)
    r0 = rev(); B.click('.ov [data-dd="0"]')
    ok(G, "after a takeover the guest's answer is accepted by the new scoreboard", until(lambda: rev() == r0 + 1 and last_dd(A2) == 0, 8))
    # (6) duplicate-free recovery: three darts sent while the scoreboard is away are applied once each
    A2.E("Object.assign(settings,{game:'cricket'}); startMatch(keepOf(match.players)); match.cur=1; save(); render()")
    until(lambda: B.E("match.game") == "cricket" and B.E("isMyTurn()"), 10)
    A2.pg.close(); until(lambda: not B.E("hostPresence"), 20)
    rc = rev()
    for n, m in ((20, 3), (19, 1), (20, 1)): B.E(f"hostPresence={{dev:'x'}}; gameTap({{n:'{n}', m:'{m}'}})"); time.sleep(0.3)
    until(lambda: len(admin("GET", f"games/{code}/intents", NS) or {}) == 3, 6)
    A2.pg = A2.ctx.new_page(); A2.pg.goto(f"{h.ORIG}/new/index.html"); until(lambda: A2.pg.locator(".home-online").count(), 30); A2.pg.add_style_tag(content=h.HIDE)
    A2.click(".home-online"); A2.click('[data-act="rejoin"]')
    ok(G, "3 darts queued while the scoreboard was away: exactly 3 revisions, in order", until(lambda: rev() == rc + 3 and not admin("GET", f"games/{code}/intents", NS), 15)
       and A2.E("match.leg.p[1].marks[20]") == 3 and A2.E("match.leg.p[1].marks[19]") == 1 and A2.E("match.turn.length") == 3, A2.E("JSON.stringify(match.leg.p[1].marks)"))
    time.sleep(2); ok(G, "no duplicate applies afterwards", rev() == rc + 3 and until(lambda: B.pg.evaluate(p3.NORM) == A2.pg.evaluate(p3.NORM), 8))
    errs = A.errs + B.errs + A2.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])

def oversize(br):   # superseded by the Phase 4B archive tests (a long turn log no longer grows the state)
    G = "SIZE"
    A = Dev(br, "A").open().auth("z-a@example.com", "Ann Host")
    B = Dev(br, "B").open().auth("z-b@example.com", "Bob Guest")
    for d in (A, B): d.E("prefs.anim=false; prefs.finAsk=true; prefs.ddAsk=true; savePrefs()")
    code = host_game(A, ["Ann Host", "Bob Guest"], legs=5)
    join(B, A, code, 1)
    rev = lambda: admin("GET", f"games/{code}/state/rev", NS)
    # just under the limit: still synced
    A.E("snapshot(); const e=match.tlog; while(JSON.stringify(match).length < 395000) match.tlog.unshift({k:'01',p:0,v:26,start:501,left:475,s:1,l:-1}); save(); render()")
    ok(G, "a 395 KB match still syncs", until(lambda: B.E("match.tlog.length") == A.E("match.tlog.length"), 15)); time.sleep(1); r0 = rev()
    # the host's own visit pushes it over 400 KB: plain message, no misleading error, no write
    A.E("snapshot(); while(JSON.stringify(match).length < 399990) match.tlog.unshift({k:'01',p:0,v:26,start:501,left:475,s:1,l:-1}); match.tlog.unshift({k:'01',p:0,v:26,start:501,left:475,s:1,l:-1,pad:'x'.repeat(40)}); save(); render()")
    time.sleep(1.5)
    ok(G, "over 400 KB: the scoreboard says the match is too long to send online", "too long to send online" in A.toasts() and "isn't the scoreboard" not in A.toasts(), A.toasts())
    ok(G, "…and writes nothing the database would refuse", rev() == r0)
    errs = A.errs + B.errs
    ok(G, "no JavaScript errors", not errs, errs[:3])
    for d in (A, B): d.ctx.close()

def local_400(br):
    L = Dev(br, "L").open(); L.pg.wait_for_selector("#authform", timeout=30000)
    L.E("dialog=null; match=null; Object.assign(settings,{game:'cricket',players:['A','B'],firstThrow:'0',teams:'0',bot:0,sets:1,legs:15,links:[]}); settings.pids=[]; startMatch(); screen='game'; render()")
    L.E("for(let i=0;i<450;i++){ throwDart(0,1); if(match.turn.length>=3) endCricketTurn(); }")
    n = L.E("hist.length"); first = L.E("hist.slice(0,1)[0]")
    for _ in range(399): L.E("undo()")
    ok("LOCAL", "local play keeps 400 undo steps (unchanged)", n == 400 and L.E("hist.length") == 1, (n, L.E("hist.length")))
    L.ctx.close()

def main():
    site = os.path.join(OUT, "site"); h.build_site(os.path.join(site, "new"), h.wt_src, NS); srv = h.serve(site)
    h.set_rules(NS, "final")
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        h.Dev.__init__.__defaults__ = ("new", True)
        parts = [x for x in (local_400, undo_persistence, prompts_and_accounts) if not os.environ.get("P4_ONLY") or x.__name__ == os.environ["P4_ONLY"]]
        for part in parts:
            try: part(br)
            except Exception as e:
                import traceback; traceback.print_exc(); ok(part.__name__, f"{part.__name__} completed", False, e)
                for i, c in enumerate(br.contexts):
                    for j, pg in enumerate(c.pages):
                        try: pg.screenshot(path=os.path.join(OUT, f"fail_{part.__name__}_{i}_{j}.png"))
                        except Exception: pass
        br.close()
    srv.shutdown()
    json.dump(h.R, open(os.path.join(OUT, "phase4_results.json"), "w"), indent=1)
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
