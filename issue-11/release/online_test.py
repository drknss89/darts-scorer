import sys, json, re, time; sys.path.insert(0,'.'); from harness import *; from mockdb import DB, serve as dbserve, MOCK_JS
site = sys.argv[1]
def run(game, opts, turns, players=("Host","Guest"), width=412, height=915, style="classic"):
    db = DB(); ds = dbserve(db); base = f"http://127.0.0.1:{ds.server_address[1]}/db"
    s = serve(site); url = f"http://127.0.0.1:{s.server_address[1]}/index.html"
    errs=[]
    with sync_playwright() as p:
        br = browser(p); pages=[]
        for who in ("host","guest"):
            ctx = br.new_context(viewport={"width":width,"height":height}, ignore_https_errors=True)
            ctx.route("**/firebasejs/**", lambda r: r.fulfill(status=200, content_type="application/javascript", body=MOCK_JS))
            ctx.add_init_script(f"window.__dbBase='{base}'; window.__who='{who}'; window.__uid='uid-{who}'; try{{ if(!sessionStorage.getItem('x')){{ localStorage.clear(); sessionStorage.setItem('x','1'); }} localStorage.setItem('dartsScorer.prefs', JSON.stringify({{keypadStyle:'{style}', anim:false}})); }}catch(e){{}}")
            pg = ctx.new_page(); pg.on("pageerror", lambda e, w=who: errs.append(f"{w}: {e}")); pg.goto(url); pg.wait_for_load_state("load")
            pages.append(pg)
        host, guest = pages
        for pg in pages:
            for _ in range(50):
                if ev(pg, "screen") in ("home","setup"): break
                pg.wait_for_timeout(100)
        ev(host, "(async()=>{ settings.game=window.__arg[0]; settings.players=window.__arg[1]; settings.teams='0'; Object.assign(settings, window.__arg[2]); await hostOnline(); dialog=null; screen='game'; render(); return online.code })()", [game, list(players), opts])
        code = ev(host, "online.code")
        ev(guest, "(async()=>{ await lookupGame(window.__arg); joinState.pick=[1]; await confirmJoin(); return online.code })()", code)
        guest.wait_for_timeout(300)
        done=0
        for t in range(turns):
            for _ in range(60):
                a = ev(host, "match.tlog.length"); b = ev(guest, "match.tlog.length")
                if a==b and ev(host,"match.cur")==ev(guest,"match.cur"): break
                host.wait_for_timeout(50)
            if ev(host, "!!match.over"): break
            pg = host if ev(host, "isMyTurn()") else guest if ev(guest, "isMyTurn()") else None
            if pg is None:
                errs.append(f"nobody's turn at {t}: " + json.dumps([ev(x,"[match.cur, JSON.stringify(remoteClaims), match.tlog.length, online&&online.rev, deviceId, match.over?1:0, !!match.cork]") for x in pages])); break
            turn_fast(pg); done+=1; pg.wait_for_timeout(120)
        for _ in range(60):
            if ev(host,"JSON.stringify(match)")==ev(guest,"JSON.stringify(match)"): break
            host.wait_for_timeout(50)
        same = ev(host,"JSON.stringify(match)")==ev(guest,"JSON.stringify(match)")
        st = {"host":ev(host,"(()=>{const m=match;return {tlog:m.tlog.map(e=>[e.k,e.p,e.pts,e.v,e.left,e.d]),cur:m.cur,scores:m.leg.p.map(q=>q.score??q.total??q.points)}})()")}
        scrollok = []
        for pg in pages:
            m = ev(pg, MEASURE)
            if m and m.get("cur"): scrollok.append(bool(m["cur"]["full"]))
        br.close()
    ds.shutdown(); s.shutdown()
    # normalise the DB operation log
    ids = {}
    def norm(x):
        if x is None: return x
        x = x.replace(code, "CODE")
        x = re.sub(r'"(updated|started|t|time|at)": \d{10,}', r'"\1": T', x)
        x = re.sub(r'\b1\d{12}\b', 'T', x)
        x = re.sub(r'-M[0-9a-z]{6,}', 'PUSHID', x)
        return x
    log = [(w,k,norm(pth),norm(v)) for (w,k,pth,v) in db.log]
    return {"turns":done, "host_guest_identical":same, "ops":log, "state":st, "errors":errs, "scroll_full":scrollok}
res = {}
for name,(g,o,t) in {"501":("501",{"legs":1},10),"shanghai":("shanghai",{"shRounds":7},14),"halveit":("halveit",{},24),"cricket":("cricket",{},8)}.items():
    r = run(g,o,t); res[name]=r
    print(name, "turns", r["turns"], "identical", r["host_guest_identical"], "db ops", len(r["ops"]), "errors", r["errors"][:3], "scroll", r["scroll_full"], flush=True)
json.dump(res, open(sys.argv[2],"w"), indent=1, default=str)
