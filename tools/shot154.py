import asyncio, sys
sys.path.insert(0, "/tmp/g01tools"); import harness as H
async def main():
    async with H.async_playwright() as pw:
        b, ctx, pg, errs, info = await H.setup(pw, 8712, 412); E = H.ev(pg)
        await E('__qa.start({game:"501"})'); await E("match.leg.p[0].score = 154; render()"); await pg.wait_for_timeout(300)
        await pg.locator(".dock .entry").screenshot(path="/tmp/g01ev/supp-cand-154-w412.png"); await b.close()
H.asyncio.run(main())
