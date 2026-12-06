import os, sys, json, subprocess, time, functools, http.server, threading
from playwright.sync_api import sync_playwright
def serve(root, port=0):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    class Q(h.func):
        def log_message(self,*a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Q, directory=root))
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s
def browser(p):
    px = os.environ.get("HTTPS_PROXY")
    return p.chromium.launch(executable_path="/usr/bin/google-chrome", proxy={"server": px, "bypass":"127.0.0.1,localhost"} if px else None, args=["--ignore-certificate-errors"])
def page(br, url, w, h, style="classic", dpr=1, mobile=False):
    ctx = br.new_context(viewport={"width":w,"height":h}, device_scale_factor=dpr, is_mobile=mobile, has_touch=mobile, ignore_https_errors=True)
    ctx.route("**/firebasejs/**", lambda r: r.abort())
    ctx.add_init_script(f"""try{{localStorage.setItem('dartsScorer.prefs', JSON.stringify({{keypadStyle:'{style}', anim:false}}));}}catch(e){{}}""")
    pg = ctx.new_page(); pg.goto(url); pg.wait_for_timeout(600)
    return ctx, pg
START = """([game, players, opts]) => { settings.game = game; settings.players = players; settings.teams="0"; Object.assign(settings, opts||{});
  startMatch(); screen = "game"; render(); return [screen, match && match.game, match && match.players.length]; }"""
import shutil
def prepare(src_repo, dst):
    if os.path.exists(dst): shutil.rmtree(dst)
    shutil.copytree(src_repo, dst, ignore=shutil.ignore_patterns('.git','tests','node_modules'))
    p = os.path.join(dst,'index.html'); s = open(p).read()
    k = s.rfind("})();\n</script>"); assert k>0
    s = s[:k] + "window.__ev=function(__s){return eval(__s)};\n" + s[k:]
    open(p,'w').write(s); return dst
def ev(pg, code, arg=None):
    return pg.evaluate("([c,a])=>{window.__arg=a; return window.__ev(c)}", [code, arg])
START_JS = """(()=>{const [game, players, opts] = window.__arg; settings.game = game; settings.players = players; settings.teams="0"; Object.assign(settings, opts||{});
  startMatch(); screen = "game"; render(); return [screen, match.game, match.players.length];})()"""
MEASURE = r"""(()=>{const b=document.getElementById('board'); if(!b) return null; const br=b.getBoundingClientRect();
 const vv=window.visualViewport; let top=Math.max(br.top, vv?vv.offsetTop:0); const bt=b.querySelector('.bigtarget');
 if(bt){const r=bt.getBoundingClientRect(); if(r.bottom>top) top=Math.max(top,r.bottom);}
 const th=b.querySelector('table.ht tr:first-child th'); let headVisible=false;
 if(th){const r=th.getBoundingClientRect(); headVisible = r.top>=top-1 && r.bottom<=br.bottom; if(r.top<=top+1 && r.bottom>top) top=Math.max(top,r.bottom);}
 let bot=Math.min(br.bottom, vv?vv.offsetTop+vv.height:innerHeight);
 const gm=document.querySelector('.game'); if(gm) bot=Math.min(bot, gm.getBoundingClientRect().bottom);
 const dock=document.querySelector('.game .dock'); if(dock){const r=dock.getBoundingClientRect(); if(r.top<bot && r.bottom>top && r.left<br.right && r.right>br.left) bot=Math.min(bot,r.top);}
 const c=document.getElementById('hcur')||b.querySelector('.atc .pr.on, .kr.active'); const n=c&&c.nextElementSibling; const pv=c&&c.previousElementSibling;
 const vis=e=>{if(!e) return null; const r=e.getBoundingClientRect(); return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1), full: r.top>=top-0.6 && r.bottom<=bot+0.6, frac:+(Math.max(0,Math.min(r.bottom,bot)-Math.max(r.top,top))/r.height).toFixed(2)}};
 return {view:[+top.toFixed(1),+bot.toFixed(1)], room: bot-top, cur:vis(c), next:(n&&(n.tagName==='TR'||n.classList.contains('pr')||n.classList.contains('kr')))?vis(n):null, prev:(pv&&pv.tagName==='TR'&&!pv.querySelector('th'))?vis(pv):null, headVisible, st:b.scrollTop, page:document.scrollingElement.scrollTop, round:match.leg.round, cur_p:match.cur};})()"""
ALIGN = r"""(()=>{return [...document.querySelectorAll('.game .side')].map(s=>{const n=s.querySelector('.nmbar'), bg=s.querySelector('.big'); const c=e=>{const r=e.getBoundingClientRect(); return r.left+r.width/2};
 let t=bg; const sp=bg&&bg.querySelector(':scope > span'); 
 // centre of the visible digits: use a Range over the text
 const rng=document.createRange(); rng.selectNodeContents(sp||bg); const rr=rng.getBoundingClientRect();
 const nr=document.createRange(); nr.selectNodeContents(n); const nrr=nr.getBoundingClientRect();
 const sr=s.getBoundingClientRect();
 return {i:+s.dataset.si, active:s.classList.contains('active'), side:sr.left+sr.width/2, name:c(n), nameText:nrr.left+nrr.width/2, score:rr.left+rr.width/2, w:sr.width, h:sr.height, stk:(s.querySelector('.stk')||{}).textContent}})})()"""
def turn_rg(pg, hits=(1,)):
    for m in hits:
        btn = pg.query_selector(f'.dock [data-rg][data-m="{m}"]:not([disabled])')
        if btn: btn.click()
    pg.click('.dock [data-act="crest"]')
    pg.wait_for_timeout(40)
def turn_any(pg):
    if pg.query_selector('.dock [data-ch]'): pg.click('.dock [data-ch="20"]'); pg.wait_for_timeout(20)
    if pg.query_selector('.dock [data-hd]:not([disabled])'):
        pg.click('.dock [data-hd]:not([disabled])'); pg.click('.dock [data-act="crest"]')
    elif pg.query_selector('.dock [data-digit]'):
        odd = 'ODD' in (pg.inner_text('.dock .throwing') or '')
        pg.click(f'.dock [data-digit="{5 if odd else 4}"]'); pg.click('.dock [data-act="enter"]')
    elif pg.query_selector('.dock [data-rg]:not([disabled])'):
        pg.click('.dock [data-rg]:not([disabled])'); pg.click('.dock [data-act="crest"]')
    else: return False
    pg.wait_for_timeout(30); return True
VIEWS = {"phone-412x915":(412,915,2.6,True),"phone-360x640":(360,640,3,True),"fold-cover-344x882":(344,882,3,True),
 "phone-land-915x412":(915,412,2.6,True),"fold-inner-884x1104":(884,1104,2,True),"tab-s4-port-712x1138":(712,1138,2.25,True),
 "tab-s4-land-1138x712":(1138,712,2.25,True),"fold-cover-land-882x344":(882,344,3,True),"small-tablet-port-600x960":(600,960,2,True)}
TURN_JS = r"""(()=>{const q=s=>document.querySelector('.dock '+s); const c=s=>{const e=q(s); if(e){e.click(); return true} return false};
 if(document.querySelector('.ht.co')){ return c('[data-score="0"]') }
 if(q('[data-bobs]')){ return c('[data-bobs="1"]') }
 if(q('[data-pick]:not([disabled])')){ return c('[data-pick]:not([disabled])') }
 const kn=document.querySelector('#board .kr.active [data-kn][data-m="1"]:not([disabled])')||document.querySelector('#board [data-kn][data-m="1"]:not([disabled])'); if(kn){ kn.click(); c('[data-act="crest"]'); return true }
 const cn=document.querySelector('#board .cnum[data-n]:not([disabled])'); if(cn){ cn.click(); c('[data-act="crest"]'); return true }
 if(document.querySelector('#board table.hist') && q('[data-digit]')){ c('[data-digit="4"]'); c('[data-act="enter"]'); return true }
 if(q('[data-ch]')) c('[data-ch="20"]');
 if(q('[data-hd]:not([disabled])')){ c('[data-hd]:not([disabled])'); c('[data-act="crest"]'); return true }
 if(q('[data-digit]')){ const odd=/ODD/.test((q('.throwing')||{}).textContent||''); c(`[data-digit="${odd?5:4}"]`); c('[data-act="enter"]'); return true }
 if(q('[data-rg]:not([disabled])')){ const hit=q('[data-rg]:not([data-rg="0"]):not([disabled])')||q('[data-rg]:not([disabled])'); hit.click(); c('[data-act="crest"]'); return true }
 if(q('[data-co]')||q('[data-digit]')) return false;
 return false})()"""
def turn_fast(pg):
    r = pg.evaluate(TURN_JS); return r
