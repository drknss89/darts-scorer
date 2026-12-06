import sys, json; sys.path.insert(0,'.'); from harness import *
STATE = r"""(()=>{ const m=JSON.parse(JSON.stringify(match)); delete m.id; delete m.started; delete m.by; return JSON.stringify(m); })()"""
out={}
for site in ["site_main","site_new"]:
    s = serve(site); url = f"http://127.0.0.1:{s.server_address[1]}/index.html"
    with sync_playwright() as p:
        br = browser(p)
        for stl in ["classic","metallic"]:
            for g,n in [("hammer",2),("hammer",4),("killer",2),("killer",4)]:
                ctx = br.new_context(viewport={"width":412,"height":915}, ignore_https_errors=True); ctx.route("**/firebasejs/**", lambda r: r.abort())
                ctx.add_init_script("(()=>{let a=42; Math.random=function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};})(); localStorage.setItem('dartsScorer.prefs', JSON.stringify({keypadStyle:'%s', anim:false}))" % stl)
                pg = ctx.new_page(); pg.goto(url); pg.wait_for_load_state("load")
                ev(pg, START_JS, [g,[f"P{i+1}" for i in range(n)],{"lives":3}])
                for k in range(14):
                    if ev(pg,"!!match.over"): break
                    turn_fast(pg); pg.wait_for_timeout(10)
                out.setdefault((stl,g,n),[]).append(ev(pg,STATE)); ctx.close()
for k,v in out.items(): print(k, "identical" if v[0]==v[1] else "DIFFERENT")
