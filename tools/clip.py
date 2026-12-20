"""Supplementary measurement: visible text extent (Range rect) vs the hint box's content box, both versions."""
import asyncio, json, sys
sys.path.insert(0, "/tmp/g01tools"); import harness as H
M = """() => { const e = document.querySelector('.dock .disp'); const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
  const rg = document.createRange(); rg.selectNodeContents(e); const t = rg.getBoundingClientRect();
  const l = r.left + parseFloat(cs.borderLeftWidth), rr = r.right - parseFloat(cs.borderRightWidth);   // overflow:hidden clips at the padding box
  return { text: e.textContent.trim(), textW: +t.width.toFixed(1), boxW: +(rr - l).toFixed(1), clippedL: +(l - t.left).toFixed(1), clippedR: +(t.right - rr).toFixed(1),
           overflow: cs.overflow, whiteSpace: cs.whiteSpace, fontSize: cs.fontSize }; }"""
async def main():
    res = {}
    async with H.async_playwright() as pw:
        for port, lab in ((8711, "base"), (8712, "cand")):
            for w in (320, 412):
                b, ctx, pg, errs, info = await H.setup(pw, port, w); E = H.ev(pg)
                await E('__qa.start({game:"501"})'); out = {}
                for s in range(170, 40, -1):
                    await E("match.leg.p[0].score = %d; render()" % s)
                    m = await pg.evaluate(M)
                    if m["text"] and "to throw" not in m["text"] and "Straight" not in m["text"]: out[s] = m
                res["%s@%d" % (lab, w)] = out; await b.close()
    summ = {}
    for k, out in res.items():
        clipped = {s: m["text"] for s, m in out.items() if m["clippedL"] > 0.5 or m["clippedR"] > 0.5}
        summ[k] = {"hints": len(out), "visibly_clipped": len(clipped), "examples": dict(list(clipped.items())[:6]),
                   "style": {x: list(out.values())[0][x] for x in ("overflow", "whiteSpace", "fontSize")}}
    json.dump({"summary": summ, "raw": res}, open("/tmp/g01ev/clip-measure.json", "w"), indent=1, sort_keys=True)
    print(json.dumps(summ, indent=1))
H.asyncio.run(main())
