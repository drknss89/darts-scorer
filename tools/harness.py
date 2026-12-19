"""APP-02.7 items 2-5 harness. Serves each pinned checkout from 127.0.0.1, blocks every other request, injects ONE identical
hook line into index.html (in memory only), runs the same deterministic driver on both versions, writes JSON evidence."""
import asyncio, json, sys, hashlib, pathlib
from playwright.async_api import async_playwright
HOOK_ANCHOR = "else render();\n})();\n</script>"
HOOK = "else render();\nwindow.__qaEval = s => eval(s);\n})();\n</script>"
INIT = """(() => { let s = 20261219; Math.random = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
  let t = 1766160000000; Date.now = () => (t += 1000); })();"""
LIB = open("/tmp/app02tools/lib.js").read()
OUT = pathlib.Path("/tmp/app02ev")
async def run(port, label, pw):
    b = await pw.chromium.launch(channel="chrome", headless=True)
    ctx = await b.new_context(service_workers="block", viewport={"width": 412, "height": 900})
    blocked, served = [], {}
    async def route(r):
        u = r.request.url
        if not u.startswith("http://127.0.0.1:%d/" % port): blocked.append(u.split("?")[0][:90]); return await r.abort()
        if u.split("?")[0].endswith("/index.html"):
            resp = await r.fetch(); body = await resp.text()
            assert body.count(HOOK_ANCHOR) == 1, "hook anchor"
            served["original_sha256"] = hashlib.sha256(body.encode()).hexdigest()
            inj = body.replace(HOOK_ANCHOR, HOOK)
            served["injected_sha256"] = hashlib.sha256(inj.encode()).hexdigest()
            return await r.fulfill(response=resp, body=inj)
        await r.continue_()
    await ctx.route("**/*", route); await ctx.add_init_script(INIT)
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    await pg.goto("http://127.0.0.1:%d/index.html" % port); await pg.wait_for_function("typeof window.__qaEval === 'function'", timeout=15000)
    ev = lambda s: pg.evaluate("s => window.__qaEval(s)", s)
    n = await ev(LIB)
    res = {"label": label, "served": served, "scenarios": n}
    res["games"] = await ev("__qa.games()")
    res["rules"] = await ev("__qa.rules()")
    res["articles"] = await ev("__qa.articles()")
    res["search"] = await ev("__qa.search()")
    res["parity"] = {}
    for k in await ev("Object.keys(__qa.scen)"):
        try: res["parity"][k] = await ev("__qa.scen.%s()" % k)
        except Exception as e: res["parity"][k] = {"ERROR": str(e)[:300]}
    res["prompts"] = {}
    for w in (320, 360, 412, 768):
        for tgt in (61, 99):
            c2 = await b.new_context(service_workers="block", viewport={"width": w, "height": 800})
            await c2.route("**/*", route); await c2.add_init_script(INIT)
            p2 = await c2.new_page(); e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)[:300]))
            await p2.goto("http://127.0.0.1:%d/index.html" % port); await p2.wait_for_function("typeof window.__qaEval === 'function'", timeout=15000)
            ev2 = lambda s: p2.evaluate("s => window.__qaEval(s)", s)
            await ev2(LIB); info = await ev2("__qa.prompt(%d)" % tgt)
            settled = False
            for _ in range(60):                                   # wait (<= 15 s) for every animation overlay to finish
                busy = await p2.evaluate("() => !!document.querySelector('.rpov, .rpflash') || document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().iterations !== Infinity)")
                if not busy: settled = True; break
                await p2.wait_for_timeout(250)
            await p2.wait_for_timeout(300)
            lay = await p2.evaluate("""() => { const s = document.querySelector('.ov .sheet'); if(!s) return null; const r = s.getBoundingClientRect();
              const vis = el => { const q = el.getBoundingClientRect(); const x = q.left + q.width/2, y = q.top + q.height/2; const hit = document.elementFromPoint(x, y); return !!hit && (el === hit || el.contains(hit) || s.contains(hit)); };
              const over = [...s.querySelectorAll('*')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible').length;
              const btn = [...s.querySelectorAll('button')].map(b => { const q = b.getBoundingClientRect(); return [b.textContent.trim(), b.disabled, q.left >= 0 && q.right <= innerWidth && q.top >= 0 && q.bottom <= innerHeight && q.width > 0, vis(b)]; });
              return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, vw: innerWidth, vh: innerHeight, docOverflow: document.documentElement.scrollWidth > innerWidth,
                       clipped: over, buttons: btn, hintVisible: vis(s.querySelector('.hint')), h2Visible: vis(s.querySelector('h2')) }; }""")
            shot = OUT / ("prompt-%s-%d-w%d.png" % (label, tgt, w)); await p2.screenshot(path=str(shot))
            res["prompts"]["%d@%d" % (tgt, w)] = {"info": info, "layout": lay, "settled": settled, "errors": e2, "png_sha256": hashlib.sha256(shot.read_bytes()).hexdigest()}
            await c2.close()
    res["page_errors"] = errs; res["blocked"] = sorted(set(blocked))
    res["browser"] = b.version
    await b.close(); return res
async def main():
    async with async_playwright() as pw:
        for port, label in ((8701, "base"), (8702, "cand")):
            r = await run(port, label, pw)
            (OUT / ("harness-%s.json" % label)).write_text(json.dumps(r, indent=1, sort_keys=True))
            print(label, "scenarios", r["scenarios"], "errors", r["page_errors"][:2], "blocked", r["blocked"], r["browser"], r["served"])
asyncio.run(main())
