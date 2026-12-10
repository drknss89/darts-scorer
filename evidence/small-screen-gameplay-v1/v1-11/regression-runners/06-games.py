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
                        "settings.coAttempts=10;settings.points=true;settings.lives=3;settings.shRounds=20;"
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


                    start("cricket")
                    click('[data-n="20"][data-m="1"]')
                    check("Cricket single",
                          state("match.turnMarks===1 && match.turn.length===1"))

                    click('[data-n="20"][data-m="2"]')
                    check("Cricket close 20",
                          state("match.turnMarks===3"))

                    click('[data-n="20"][data-m="3"]')
                    check("Cricket scoring",
                          state("match.leg.p[0].points===60"))

                    click('.dock [data-act="undo"]')
                    check("Cricket undo",
                          state("match.leg.p[0].points===0 && match.turn.length===2"))

                    click('[data-n="20"][data-m="3"]')
                    click('[data-act="crest"]')
                    check("Cricket turn progression",
                          state("match.cur===1 && match.turn.length===0"))

                    start("shanghai")
                    click('[data-rg="1"][data-m="3"]')
                    click('[data-rg="1"][data-m="3"]')
                    click('[data-act="crest"]')
                    check("Shanghai scoring",
                          state("match.leg.p[0].total===6 && match.cur===1"))

                    click('[data-act="crest"]')
                    check("Shanghai miss and next round",
                          state("match.leg.p[1].total===0 && match.leg.round===1"))

                    check("Shanghai target update",
                          d.pg.locator(".bt-val").inner_text()=="2")

                    click('[data-rg="2"][data-m="1"]')
                    click('[data-rg="2"][data-m="2"]')
                    click('[data-rg="2"][data-m="3"]')
                    click('[data-act="crest"]')
                    check("Shanghai instant win",
                          state("!!match.over && match.over.winner===0 && match.over.instant===true"))

                    start("halveit")
                    initial = state("match.leg.p[0].total")
                    click('[data-hd="20"][data-hmm="3"]')
                    click('[data-hd="20"][data-hmm="1"]')
                    click('[data-act="crest"]')
                    check("Halve-It scoring",
                          state("match.leg.p[0].total") == initial+80)

                    click('[data-act="crest"]')
                    check("Halve-It missed target",
                          state("match.leg.p[1].total") == (initial+1)//2)

                    check("Halve-It EVEN target",
                          d.pg.locator(".bt-val").inner_text()=="EVEN")

                    enter(60)
                    check("Halve-It even score",
                          state("match.leg.p[0].total") == initial+140)

                    enter(61)
                    check("Halve-It invalid odd total",
                          state("match.leg.p[1].total") == (((initial+1)//2)+1)//2)

                    check("Halve-It next target",
                          d.pg.locator(".bt-val").inner_text()=="19")

                    start("killer")
                    click('[data-pick="20"]')
                    check("Killer first number",
                          state("match.leg.p[0].num===20"))

                    check("Killer duplicate prevention",
                          d.pg.locator('[data-pick="20"]').is_disabled())

                    click('[data-pick="19"]')
                    check("Killer number selection complete",
                          state("match.leg.p[1].num===19 && match.leg.phase!=='pick'"))

                    before = state("match.leg.p[match.cur].lives")
                    who = state("match.cur")
                    number = state("match.leg.p[match.cur].num")
                    click(f'[data-kn="{number}"][data-m="1"]')
                    check("Killer gain life",
                          state(f"match.leg.p[{who}].lives") == before+1)

                    click('.dock [data-act="undo"]')
                    check("Killer undo",
                          state(f"match.leg.p[{who}].lives") == before)

                    click('[data-act="crest"]')
                    check("Killer turn progression",
                          state("match.cur") != who)

                print("JAVASCRIPT ERRORS:",d.errs,flush=True)
                if d.errs:
                    raise RuntimeError("Browser JavaScript errors")
                d.ctx.close()

            browser.close()
    finally:
        server.shutdown()

print(f"FUNCTIONAL TOTAL: {passed}/{total} PASS")
sys.exit(0 if passed==total==168 else 1)
