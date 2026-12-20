import asyncio, sys
sys.path.insert(0, "/tmp/g01tools"); import harness as H
async def main():
    async with H.async_playwright() as pw:
        b, ctx, pg, errs, info = await H.setup(pw, 8712, 412); E = H.ev(pg)
        print(await E('__qa.start({game:"501"})'))
        ov = "() => { const o = document.querySelector('.ov'); return o ? o.innerText.replace(/\\n/g,' | ').slice(0,300) : null }"
        print("after start ov:", await pg.evaluate(ov), "dialog:", await E("dialog"))
        for v in (180, 180):
            for ch in str(v): await pg.click('.dock button.k[data-digit="%s"]' % ch, timeout=3000)
            await pg.click('.dock button[data-act="enter"]', timeout=3000)
            print("after", v, "score", await E("match.leg.p[0].score"), "ov:", await pg.evaluate(ov), "dialog:", await E("dialog"))
        await b.close()
H.asyncio.run(main())
