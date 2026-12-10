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

games = [
    ("501", "501"),
    ("cricket", "Cricket"),
    ("shanghai", "Shanghai"),
    ("halveit", "Halve-It"),
    ("killer", "Killer"),
    ("c121", "121 Ladder"),
]

sizes = [(320,568), (360,640), (412,915), (640,360), (800,1280), (1280,800), (1920,1080)]

out = Path.home() / "darts-small-screen-baseline-results"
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

                    good = (
                        not result.get("error")
                        and result.get("buttons", 0) > 0
                        and not result.get("clipped")
                        and result.get("gameBottom", 9999) <= h+1
                        and result.get("bannerHeight") == 0
                    )

                    passed += int(good)

                    print(
                        "PASS" if good else "FAIL",
                        f"{w}x{h}", name, result,
                        flush=True
                    )

                    d.pg.screenshot(
                        path=str(out / f"{w}x{h}-{game}.png")
                    )

                print("JAVASCRIPT ERRORS:", d.errs, flush=True)
                if d.errs:
                    raise RuntimeError("Browser JavaScript errors")

                d.ctx.close()

            browser.close()
    finally:
        server.shutdown()

print(f"KEYPAD TOTAL: {passed}/{total} PASS")
sys.exit(0 if passed == total == 42 else 1)
