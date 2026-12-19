import asyncio, json, sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome", headless=True)
        for port in (8701, 8702):
            ctx = await b.new_context(service_workers="block")
            blocked = []
            async def route(r):
                u = r.request.url
                if u.startswith("http://127.0.0.1:%d/" % port): await r.continue_()
                else: blocked.append(u.split("?")[0][:80]); await r.abort()
            await ctx.route("**/*", route)
            pg = await ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
            await pg.goto("http://127.0.0.1:%d/index.html" % port); await pg.wait_for_timeout(2500)
            info = await pg.evaluate("""() => ({rulesFor: typeof rulesFor, articles: typeof instructionArticles, n: typeof instructionArticles==='object' ? Object.keys(instructionArticles).length : null,
              startMatch: typeof startMatch, settings: typeof settings, CATS: typeof CATS, screen: typeof screen==='string'?screen:null, gameIds: typeof CATS!=='undefined' ? CATS.map(c=>c[2]).flat() : null})""")
            print(port, json.dumps(info), "blocked:", sorted(set(blocked))[:6], "errors:", errs[:3])
            await ctx.close()
        await b.close()
asyncio.run(main())
