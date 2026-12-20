import asyncio, sys
sys.path.insert(0, "/tmp/g01tools"); import harness as H
async def main():
    async with H.async_playwright() as pw:
        b, ctx, pg, errs, info = await H.setup(pw, 8712, 412); E = H.ev(pg)
        ov = "() => { const o = document.querySelector('.ov'); return o ? o.innerText.replace(/\\n/g,' | ').slice(0,400) : null }"
        await E('__qa.start({game:"501"})')
        for t in (171, 170, 169, 131, 125, 99, 41, 40):
            v = await H.plan_to(pg, E, t); print(t, v, "score", await E("match.leg.p[0].score"), "ov:", await pg.evaluate(ov))
        for ch in "20": await pg.click('.dock button.k[data-digit="%s"]' % ch, timeout=3000)
        await pg.click('.dock button[data-act="enter"]', timeout=3000)
        print("after 20: score", await E("match.leg.p[0].score"), "ov:", await pg.evaluate(ov), "dialog", await E("dialog"))
        await b.close()
H.asyncio.run(main())
