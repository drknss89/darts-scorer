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

out = Path.home() / "darts-small-screen-v1-6-results"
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
    p.build_site(str(site), lambda f: (built / f).read_bytes(), ns)
    server = p.serve(str(site))

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("CHROME"),
                headless=True
            )

            for w,h in [(320,568),(640,360)]:
                d = p.Dev(browser, f"functional-{w}")
                d.pg.set_viewport_size({"width":w,"height":h})
                d.open(p.ORIG+"/index.html").auth(
                    f"functional-{w}@example.com",
                    "Functional Tester"
                )

                def click(selector):
                    d.pg.locator(selector).first.click(timeout=5000)

                def enter(value):
                    for digit in str(value):
                        click(f'[data-digit="{digit}"]')
                    click('[data-act="enter"]')

                def state(expr):
                    return d.E(expr)

                def check(label, condition):
                    global passed,total
                    total += 1
                    passed += int(bool(condition))
                    print("PASS" if condition else "FAIL",
                          w,h,style,label,flush=True)

                def start(game):
                    d.E(
                        "mode='local';online=null;dialog=null;"
                        f"settings.game='{game}';"
                        "settings.players=['Player A','Player B'];"
                        "settings.links=[null,null];"
                        "settings.pids=[null,null];"
                        "settings.bot=0;settings.teams='0';"
                        "settings.firstThrow='0';"
                        "settings.legs=1;settings.sets=1;"
                        "settings.inMode='straight';"
                        "settings.outMode='double';"
                        "settings.coAttempts=10;"
                        "prefs.hints=true;prefs.finAsk=false;"
                        "prefs.ddAsk=false;"
                        "startMatch();"
                    )
                    d.pg.wait_for_selector(".game .dock")

                for style in ["classic","metallic","arcade","tournament"]:
                    d.E(
                        f"prefs.keypadStyle='{style}';"
                        "prefs.textSize='xl';applyPrefs();"
                    )

                    start("501")
                    enter(60)
                    check("501 score entry",
                          state("match.leg.p[0].score===441 && match.cur===1"))

                    click('.bar [data-act="undo"]')
                    check("501 undo",
                          state("match.leg.p[0].score===501 && match.cur===0"))

                    for digit in "401":
                        click(f'[data-digit="{digit}"]')
                    click('.game [data-remainder="0"]')
                    check("501 reverse entry",
                          state("match.leg.p[0].score===401 && match.cur===1"))

                    start("c121")
                    enter(60)
                    check("121 score entry",
                          state("match.leg.p[0].left===61 && match.leg.p[0].used===3"))

                    click('.bar [data-act="undo"]')
                    check("121 undo",
                          state("match.leg.p[0].left===121 && match.leg.p[0].used===0"))

                    for digit in "81":
                        click(f'[data-digit="{digit}"]')
                    click('.reverse-left')
                    check("121 reverse entry",
                          state("match.leg.p[0].left===81 && match.leg.p[0].used===3"))

                    start("c121")
                    enter(120)
                    check("121 bust",
                          state("match.leg.p[0].left===121 && match.leg.p[0].used===3"))

                    start("c121")
                    click('[data-act="reverseZero"]')
                    click('.reverse-left')
                    check("121 checkout and banker",
                          state("match.leg.p[0].banker===121 && match.leg.p[0].best===121 && match.leg.p[0].target===122"))

                    click('.bar [data-act="undo"]')
                    check("121 checkout undo",
                          state("match.leg.p[0].target===121 && match.leg.p[0].banker===0"))

                print("JAVASCRIPT ERRORS:",d.errs,flush=True)
                if d.errs:
                    raise RuntimeError("Browser JavaScript errors")
                d.ctx.close()

            browser.close()
    finally:
        server.shutdown()

print(f"FUNCTIONAL TOTAL: {passed}/{total} PASS")
sys.exit(0 if passed==total==72 else 1)
