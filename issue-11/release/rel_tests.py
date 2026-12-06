import sys, json; sys.path.insert(0,'.'); from harness import *
site, out = sys.argv[1], sys.argv[2]
GAMES = ["601","501","301","101","medley","cricket","cutthroat","hammer","killer","halveit","shanghai","baseball","golf","atc","atcd","atct","bobs","countup","jdc","c121","catch40"]
STYLES = ["classic","metallic","arcade","tournament"]
STATE = r"""(()=>{ const m=JSON.parse(JSON.stringify(match)); delete m.id; delete m.started; const strip=o=>{ if(o&&typeof o==='object'){ for(const k of Object.keys(o)){ if(['t','at','time','started','ended','ts'].includes(k)) delete o[k]; else strip(o[k]); } } }; strip(m); return JSON.stringify(m); })()"""
ALIGNJ = r"""(()=>[...document.querySelectorAll('.game .side')].map(sd=>{const bg=sd.querySelector('.big > span')||sd.querySelector('.big'), st=sd.querySelector('.scorebox.lt:not(.lt-stack) > .stk');
 const r=document.createRange(); r.selectNodeContents(bg); const a=r.getBoundingClientRect(); const nr=document.createRange(); nr.selectNodeContents(sd.querySelector('.nmbar')); const n=nr.getBoundingClientRect();
 const probe=e=>{const m=document.createElement('span'); m.style.cssText='display:inline-block;width:0;height:0;vertical-align:baseline'; e.appendChild(m); const y=m.getBoundingClientRect().top; m.remove(); return y};
 let base=0, gap=99; if(st&&st.textContent.trim()){ base=Math.abs(probe(st)-probe(bg)); const t=st.getBoundingClientRect(); gap=t.left>a.left?t.left-a.right:a.left-t.right; }
 const over=(n.width>sd.querySelector('.nmbar').clientWidth+1);
 return {off: over?0:Math.abs((a.left+a.width/2)-(n.left+n.width/2)), base, gap}}))()"""
res = {"cases":[], "errors":[]}
s = serve(site); url = f"http://127.0.0.1:{s.server_address[1]}/index.html"
with sync_playwright() as p:
    br = browser(p)
    for st in STYLES:
        for (w,h) in [(412,915),(712,1138)]:
            ctx, pg = page(br, url, w, h, st, 1, True); pg.wait_for_load_state("load")
            errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
            for g in GAMES:
                counts = [2,4] if g!="c121" else [1,3]
                if g in ("501","shanghai","halveit","cricket"): counts=[1,2,3,4,6] if g!="cricket" else [2,3,4]
                if g=="killer": counts=[2,4]
                for n in counts:
                    for teams in (["0","2"] if g in ("501","cricket","shanghai") and n==4 else ["0"]):
                        opts={"shRounds":20,"cuRounds":8,"legs":3,"teams":teams}
                        if teams=="2": opts["teamOf"]=[0,1,0,1]
                        ev(pg, """(()=>{const [game,players,o]=window.__arg; settings.game=game; settings.players=players; Object.assign(settings,o); if(o.teams==='0') settings.teams='0'; startMatch(); screen='game'; render(); return 1})()""", [g,[f"P{i+1}" for i in range(n)],opts])
                        pg.wait_for_timeout(20)
                        worst={"off":0,"base":0,"gap":99}; hidden=0; noroom=0; turns=0
                        for k in range(14):
                            if ev(pg,"!!match.over"): break
                            if not turn_fast(pg): break
                            turns+=1; pg.wait_for_timeout(10)
                            for a in ev(pg, ALIGNJ):
                                worst["off"]=max(worst["off"],a["off"]); worst["base"]=max(worst["base"],a["base"]); worst["gap"]=min(worst["gap"],a["gap"])
                            m=ev(pg, MEASURE)
                            if m and m.get("cur") and not m["cur"]["full"]:
                                if m["room"] < m["cur"]["bottom"]-m["cur"]["top"]-0.6: noroom+=1
                                else: hidden+=1
                        res["cases"].append({"style":st,"view":f"{w}x{h}","game":g,"players":n,"teams":teams,"turns":turns,"state":ev(pg,STATE),
                            "max_offset":round(worst["off"],2),"max_baseline_diff":round(worst["base"],2),"min_gap":round(worst["gap"],1),"cur_hidden":hidden,"no_room":noroom})
            res["errors"] += [f"{st} {w}: {e}" for e in errs]
            ctx.close()
    # Tap-to-Set
    ctx, pg = page(br, url, 412, 915, "metallic", 1, True); pg.wait_for_load_state("load")
    TTS = {}
    def start(g,n=2,o={}):
        ev(pg, """(()=>{const [game,n,o]=window.__arg; settings.game=game; settings.players=[...Array(n)].map((_,i)=>'P'+(i+1)); settings.teams='0'; Object.assign(settings,o); startMatch(); screen='game'; render(); return 1})()""", [g,n,o]); pg.wait_for_timeout(20)
    def typ(digits):
        for d in digits: pg.click(f'.dock [data-digit="{d}"]')
    start("501"); typ("463"); pg.click('[data-remainder]'); pg.wait_for_timeout(50); TTS["x01 remaining 463"]=ev(pg,"[match.leg.p[0].score, match.cur]")
    start("countup",2,{"cuRounds":8}); typ("60"); pg.click('[data-remainder]'); pg.wait_for_timeout(50); TTS["countup new total 60"]=ev(pg,"[match.leg.p[0].total, match.cur]")
    start("halveit"); turn_fast(pg); turn_fast(pg); pg.wait_for_timeout(30); typ("40"); pg.click('[data-remainder]'); pg.wait_for_timeout(50); TTS["halveit EVEN new total 40"]=ev(pg,"[match.leg.p[0].total, match.cur]")
    start("catch40",1); btn=pg.query_selector('[data-remainder]'); TTS["catch40 tap-left present"]=bool(btn)
    res["tap_to_set"]=TTS
    # animations (master switch on)
    ctx.close()
    ctx = br.new_context(viewport={"width":412,"height":915}, ignore_https_errors=True); ctx.route("**/firebasejs/**", lambda r: r.abort())
    ctx.add_init_script("localStorage.setItem('dartsScorer.prefs', JSON.stringify({keypadStyle:'metallic', anim:true, deaths:true, halveFx:true}))")
    pg = ctx.new_page(); aerr=[]; pg.on("pageerror", lambda e: aerr.append(str(e))); pg.goto(url); pg.wait_for_load_state("load")
    AN={}
    ev(pg, "(()=>{settings.game='501'; settings.players=['A','B']; settings.teams='0'; startMatch(); screen='game'; render(); return 1})()")
    pg.click('.dock [data-score="180"]') if pg.query_selector('.dock [data-score="180"]') else None
    pg.wait_for_timeout(700); AN["x01 180 animation layer shown"]=ev(pg,"document.querySelectorAll('body > *').length")
    ev(pg, "(()=>{settings.game='halveit'; settings.players=['A','B']; startMatch(); screen='game'; render(); return 1})()")
    turn_fast(pg); pg.wait_for_timeout(50)
    for k in range(3): pg.evaluate("document.querySelector('.dock [data-act=\"crest\"]') && document.querySelector('.dock [data-act=\"crest\"]').click()"); pg.wait_for_timeout(50)
    pg.wait_for_timeout(1500); AN["halve-it run without errors"]=True
    ev(pg, "(()=>{settings.game='killer'; settings.players=['A','B','C']; settings.lives=3; startMatch(); screen='game'; render(); return 1})()")
    for k in range(40):
        if ev(pg,"!!match.over"): break
        if not turn_fast(pg): break
        pg.wait_for_timeout(30)
        sk=pg.query_selector('.rpskip');
        if sk: AN["killer death animation played"]=True; sk.click(); pg.wait_for_timeout(100)
    AN["errors"]=aerr; res["animations"]=AN
    br.close()
json.dump(res, open(out,"w"), indent=1)
print("cases", len(res["cases"]), "errors", res["errors"][:5]); print("tap", res["tap_to_set"]); print("anim", res["animations"])
