import os
import sys
import tempfile
from pathlib import Path

root = Path.home() / "darts-security-testing"
script = root / "tests/phase2/phase2_client.py"
sys.path.insert(0, str(script.parent))

import phase2_client as p
from playwright.sync_api import sync_playwright

built = Path.home() / "darts-small-screen-testing"
html = (built / "index.html").read_text()

assert "--sec-dialog-zoom" not in html
assert "SEC dialog sizing trial" not in html

games = [("c121", "121 Ladder")]

sizes = [(320,568), (360,640)]
styles = ["classic", "metallic", "arcade", "tournament"]
text_sizes = ["normal", "large", "xl"]

out = Path.home() / "darts-small-screen-v1-7-targeted-results"
out.mkdir(parents=True, exist_ok=True)

ns = "demo-darts"
p.set_rules(ns, "final")

measure = """() => {
    const game = document.querySelector(".game");
    const dock = game?.querySelector(".dock");
    const banner = document.querySelector(
        "#sec-environment-banner"
    );

    if (!game || !dock) {
        return {error: "Missing gameplay, dock or banner"};
    }

    const gr = game.getBoundingClientRect();
    const br = banner ? banner.getBoundingClientRect() : {bottom: 0, height: 0};
    const buttons = [...dock.querySelectorAll("button")]
        .filter(b => b.getBoundingClientRect().width > 0
                  && b.getBoundingClientRect().height > 0);

    const clipped = [];

    for (const b of buttons) {
        const r = b.getBoundingClientRect();
        let top = Math.max(br.bottom, gr.top, 0);
        let bottom = Math.min(innerHeight, gr.bottom);
        let left = Math.max(0, gr.left);
        let right = Math.min(innerWidth, gr.right);

        for (let a = b.parentElement; a; a = a.parentElement) {
            const c = getComputedStyle(a);
            const ar = a.getBoundingClientRect();

            if (/hidden|clip|auto|scroll/.test(c.overflowY)) {
                top = Math.max(top, ar.top);
                bottom = Math.min(bottom, ar.bottom);
            }
            if (/hidden|clip|auto|scroll/.test(c.overflowX)) {
                left = Math.max(left, ar.left);
                right = Math.min(right, ar.right);
            }
        }

        const loss = Math.max(
            0, top-r.top, r.bottom-bottom,
            left-r.left, r.right-right
        );

        if (loss > 1) {
            clipped.push({
                button: b.textContent.trim(),
                pixels: Math.round(loss*10)/10
            });
        }
    }

    return {
        zoom: getComputedStyle(game).zoom,
        gameBottom: gr.bottom,
        viewportHeight: innerHeight,
        bannerHeight: br.height,
        buttons: buttons.length,
        gameHeight: gr.height,
        dockHeight: dock.getBoundingClientRect().height,
        sections: [...game.children].map(el => ({
            name: el.className,
            height: Math.round(el.getBoundingClientRect().height),
            scrollHeight: el.scrollHeight,
            clientHeight: el.clientHeight
        })),
        minButtonHeight: buttons.length
            ? Math.round(Math.min(...buttons.map(
                b => b.getBoundingClientRect().height)))
            : 0,
        clipped: clipped
    };
}"""

extra_measure = '\n() => {\n    const game = document.querySelector(".game");\n    const dock = game.querySelector(".dock");\n    const problems = [];\n    const targets = [...game.querySelectorAll(".board .cnum, .board .cmod")];\n    const buttons = [...dock.querySelectorAll("button")];\n\n    function visible(b) {\n        const r = b.getBoundingClientRect();\n        const c = getComputedStyle(b);\n        return r.width > 0 && r.height > 0\n            && c.visibility !== "hidden"\n            && c.display !== "none";\n    }\n\n    function inspect(b, minimum, group) {\n        const r = b.getBoundingClientRect();\n        const label = b.textContent.trim();\n        if (r.width < minimum-0.5 || r.height < minimum-0.5) {\n            problems.push({\n                type:"small-target", group, label,\n                width:Math.round(r.width*10)/10,\n                height:Math.round(r.height*10)/10\n            });\n        }\n\n        if (!b.disabled) {\n            const hit = document.elementFromPoint(\n                r.left+r.width/2,\n                r.top+r.height/2\n            );\n            if (!hit || !b.contains(hit)) {\n                problems.push({\n                    type:"obstructed", group, label\n                });\n            }\n        }\n    }\n\n    for (const b of buttons.filter(visible)) {\n        inspect(b,44,"dock");\n    }\n\n    const board = game.querySelector(".board");\n    const originalScroll = board.scrollTop;\n\n    for (const b of targets.filter(visible)) {\n        b.scrollIntoView({block:"nearest",inline:"nearest"});\n        inspect(b,44,"cricket");\n    }\n\n    board.scrollTop = originalScroll;\n\n    return {\n        style:document.documentElement.dataset.keypad,\n        textScale:document.documentElement.style.getPropertyValue("--ts"),\n        cricketTargets:targets.length,\n        problems\n    };\n}\n'

passed = 0
total = 0

with tempfile.TemporaryDirectory() as tmp:
    site = Path(tmp)
    p.build_site(
        str(site),
        lambda f: (built / f).read_bytes(),
        ns
    )
    server = p.serve(str(site))

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("CHROME"),
                headless=True
            )

            for w, h in sizes:
                d = p.Dev(browser, f"tablet-{w}x{h}")
                d.pg.set_viewport_size({
                    "width": w, "height": h
                })

                d.open(p.ORIG + "/index.html").auth(
                    f"tablet-{w}@example.com",
                    "Tablet Tester"
                )

                for style in styles:
                    for text_size in text_sizes:
                        d.E(
                            f"prefs.keypadStyle='{style}';"
                            f"prefs.textSize='{text_size}';"
                            "applyPrefs();"
                        )
                        for game, name in games:
                            total += 1

                            d.E(
                                "mode='local'; online=null; dialog=null;"
                                f"settings.game='{game}';"
                                "settings.players=['Player A','Player B'];"
                                "settings.links=[null,null];"
                                "settings.pids=[null,null];"
                                "settings.bot=0; settings.teams='0';"
                                "settings.firstThrow='0';"
                                "settings.legs=1; settings.sets=1;"
                                "startMatch();"
                            )

                            d.pg.wait_for_selector(".game .dock")
                            d.pg.wait_for_timeout(400)

                            result = d.pg.evaluate(measure)
                            extra = d.pg.evaluate(extra_measure)
                            result["expanded"] = extra
                            result['scrollDiagnostic'] = d.pg.evaluate('\n() => {\n    const b = document.querySelector("#board");\n    const bt = b.querySelector(".bigtarget");\n    const c = b.querySelector("#hcur");\n    const head = b.querySelector("table tr:first-child th");\n\n    function inspect(el) {\n        if (!el) return null;\n        const r = el.getBoundingClientRect();\n        const br = b.getBoundingClientRect();\n        const top = br.top + b.clientTop;\n        const bottom = top + b.clientHeight;\n\n        return {\n            height: Math.round(r.height),\n            visible: Math.round(Math.max(\n                0,\n                Math.min(r.bottom, bottom)\n                - Math.max(r.top, top)\n            )),\n            position: getComputedStyle(el).position\n        };\n    }\n\n    function snapshot() {\n        return {\n            scrollTop: b.scrollTop,\n            boardHeight: b.clientHeight,\n            scrollHeight: b.scrollHeight,\n            targetFree: b.classList.contains("bt-free"),\n            target: inspect(bt),\n            header: inspect(head),\n            current: inspect(c)\n        };\n    }\n\n    const initial = snapshot();\n    const original = b.scrollTop;\n\n    b.scrollTop = 0;\n    const atTop = snapshot();\n\n    b.scrollTop = original;\n\n    return {initial, atTop};\n}\n')
                            result['checkoutDiagnostic'] = d.pg.evaluate('\n() => {\n    const box = document.querySelector(".game .entry .disp");\n\n    if (!box) return {found:false};\n\n    const bounds = box.getBoundingClientRect();\n    const overflow = [];\n    const walker = document.createTreeWalker(\n        box, NodeFilter.SHOW_TEXT\n    );\n\n    let node;\n\n    while ((node = walker.nextNode())) {\n        if (!node.textContent.trim()) continue;\n\n        const range = document.createRange();\n        range.selectNodeContents(node);\n\n        for (const r of range.getClientRects()) {\n            if (\n                r.left < bounds.left - 1 ||\n                r.right > bounds.right + 1 ||\n                r.top < bounds.top - 1 ||\n                r.bottom > bounds.bottom + 1\n            ) {\n                overflow.push({\n                    text:node.textContent.trim(),\n                    left:Math.round(r.left-bounds.left),\n                    right:Math.round(bounds.right-r.right),\n                    top:Math.round(r.top-bounds.top),\n                    bottom:Math.round(bounds.bottom-r.bottom)\n                });\n            }\n        }\n    }\n\n    return {\n        found:true,\n        text:box.innerText,\n        width:Math.round(bounds.width),\n        height:Math.round(bounds.height),\n        overflow,\n        pass:overflow.length === 0\n    };\n}\n')
                            expected_scale = {
                                "normal":"1",
                                "large":"1.15",
                                "xl":"1.3"
                            }[text_size]

                            good = (
                                not result.get("error")
                                and result.get("buttons", 0) > 0
                                and not result.get("clipped")
                                and result.get("gameBottom", 9999) <= h+1
                                and result.get("bannerHeight") == 0
                                and not extra["problems"]
                                and extra["style"] == style
                                and extra["textScale"] == expected_scale
                                and (game != "cricket" or extra["cricketTargets"] > 0)
                            )

                            passed += int(good)

                            print(
                                "PASS" if good else "FAIL",
                                f"{w}x{h}", name, style, text_size, result,
                                flush=True
                            )

                            d.pg.screenshot(
                                path=str(out / f"{w}x{h}-{game}-{style}-{text_size}.png")
                            )

                print("JAVASCRIPT ERRORS:", d.errs, flush=True)
                if d.errs:
                    raise RuntimeError("Browser JavaScript errors")

                d.ctx.close()

            browser.close()
    finally:
        server.shutdown()

print(f"EXPANDED TOTAL: {passed}/{total} PASS")
sys.exit(0 if passed == total == 24 else 1)
