import asyncio, sys
sys.path.insert(0, "/tmp/g01tools"); import harness as H
async def main():
    async with H.async_playwright() as pw:
        b, ctx, pg, errs, info = await H.setup(pw, 8712, 412); E = H.ev(pg)
        await E('__qa.start({game:"501"})'); await H.type_score(pg, 180); await E("save()")
        await pg.reload(); await pg.wait_for_function("typeof window.__qaEval === 'function'"); await H.E_lib(pg); await pg.wait_for_timeout(500)
        print("after reload screen:", await E("screen"), "match?", await E("!!match"), "buttons:", [await x.get_attribute("data-act") for x in await pg.query_selector_all("button[data-act]")][:25])
        await b.close()
H.asyncio.run(main())
