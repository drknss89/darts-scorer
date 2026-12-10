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



                    def visibility(game,round_index):
                        result = d.pg.evaluate("""
                            () => {
                                const b=document.querySelector(".game .board");
                                const cur=b.querySelector("#hcur");
                                const next=cur?.nextElementSibling;
                                const target=b.querySelector(".bigtarget");
                                const br=b.getBoundingClientRect();
                                const tr=target?.getBoundingClientRect();

                                function visible(el,row=false){
                                    if(!el) return null;
                                    const r=el.getBoundingClientRect();
                                    let top=Math.max(br.top,0);
                                    if(row){
                                        const th=b.querySelector("tr:first-child th");
                                        if(th){
                                            const hr=th.getBoundingClientRect();
                                            if(hr.top<=r.top) top=Math.max(top,hr.bottom);
                                        }
                                        if(tr && tr.top<=r.top)
                                            top=Math.max(top,tr.bottom);
                                    }
                                    return r.top>=top-1 &&
                                           r.bottom<=Math.min(br.bottom,innerHeight)+1;
                                }

                                return {
                                    target:visible(target),
                                    current:visible(cur,true),
                                    next:visible(next,true),
                                    
boardHeight:b.clientHeight,
dimensions:(()=>{
    const th=b.querySelector("tr:first-child th");
    const cell=cur?.querySelector("td:not(.rt)");
    const label=cur?.querySelector(".rt");
    const height=el=>el
        ? Math.round(el.getBoundingClientRect().height*10)/10
        : 0;

    const available=b.clientHeight-height(target)-height(th);
    const required=height(cur);

    return {
        board: b.clientHeight,
        target: height(target),
        header: height(th),
        current: required,
        next: height(next),
        available: Math.round(available*10)/10,
        deficit: Math.round(
            Math.max(0,required+2-available)*10
        )/10,
        cellFont: cell
            ? getComputedStyle(cell).fontSize : null,
        labelFont: label
            ? getComputedStyle(label).fontSize : null,
        cellPadding: cell
            ? getComputedStyle(cell).padding : null,
        emptyBefore: cell
            ? getComputedStyle(cell,"::before").content : null,
        emptyAfter: cell
            ? getComputedStyle(cell,"::after").content : null,
        sticky: !b.classList.contains("bt-free")
    };
})(),

                                    scrollTop:b.scrollTop
                                };
                            }
                        """)
                        print("TARGET VISIBILITY",game,round_index,
                              result,flush=True)


                    def inspect_history(label, populated=False):
                        result = d.pg.evaluate("""
                            () => {
                                const b=document.querySelector(".game .board");
                                const cur=b.querySelector("#hcur");
                                const target=b.querySelector(".bigtarget");
                                const th=b.querySelector("tr:first-child th");
                                const br=b.getBoundingClientRect();
                                const tr=target.getBoundingClientRect();
                                const hr=th.getBoundingClientRect();
                                const cr=cur.getBoundingClientRect();
                                const top=Math.max(br.top,tr.bottom,hr.bottom);
                                const bottom=Math.min(br.bottom,innerHeight);
                                const overflow=[];
                                for(const cell of cur.querySelectorAll("td")){
                                    const r=cell.getBoundingClientRect();
                                    const walker=document.createTreeWalker(
                                        cell,NodeFilter.SHOW_TEXT
                                    );
                                    while(walker.nextNode()){
                                        const node=walker.currentNode;
                                        if(!node.textContent.trim()) continue;
                                        const range=document.createRange();
                                        range.selectNodeContents(node);
                                        for(const q of range.getClientRects()){
                                            if(q.left<r.left-1 ||
                                               q.right>r.right+1 ||
                                               q.top<r.top-1 ||
                                               q.bottom>r.bottom+1){
                                                overflow.push(node.textContent);
                                            }
                                        }
                                    }
                                }
                                return {
                                    current:cr.top>=top-1 &&
                                            cr.bottom<=bottom+1,
                                    target:tr.top>=br.top-1 &&
                                           tr.bottom<=bottom+1,
                                    rowHeight:cr.height,
                                    available:bottom-top,
                                    cells:[...cur.querySelectorAll("td")]
                                        .map(c=>c.innerText.trim()),
                                    overflow
                                };
                            }
                        """)
                        print("HISTORY DETAIL",label,result,flush=True)
                        check(label+" current visible",result["current"])
                        check(label+" target visible",result["target"])
                        check(label+" cell text contained",not result["overflow"])

                        geometry=d.pg.evaluate(measure)
                        touch=d.pg.evaluate(extra_measure)

                        check(label+" controls not clipped",
                              not geometry.get("error") and
                              geometry["buttons"]>0 and
                              not geometry["clipped"])

                        check(label+" touch targets",
                              not touch["problems"])

                        if touch["problems"]:
                            print("TOUCH PROBLEMS",touch,flush=True)

                        if populated:
                            folder=Path.home()/"darts-v1-11-populated"
                            folder.mkdir(exist_ok=True)
                            d.pg.screenshot(path=str(
                                folder/f"{w}x{h}-{style}-{label}.png"
                            ))

                    def inspect_scroll(label):
                        board=d.pg.locator(".game .board")
                        before=state("JSON.stringify(match)")
                        original=board.evaluate("b=>b.scrollTop")
                        box=board.bounding_box()

                        def position():
                            return board.evaluate("""
                                b=>({
                                    top:b.scrollTop,
                                    max:b.scrollHeight-b.clientHeight
                                })
                            """)

                        def target_visible():
                            return board.evaluate("""
                                b=>{
                                    const r=b.getBoundingClientRect();
                                    const t=b.querySelector(".bigtarget")
                                        .getBoundingClientRect();
                                    return t.top>=r.top-1 &&
                                           t.bottom<=r.bottom+1;
                                }
                            """)

                        d.pg.mouse.move(
                            box["x"]+box["width"]/2,
                            box["y"]+box["height"]/2
                        )

                        d.pg.mouse.wheel(0,-5000)
                        d.pg.wait_for_timeout(350)
                        top=position()

                        check(label+" scroll to previous rounds",
                              top["top"]<=2 and top["max"]>0)
                        check(label+" target at top",target_visible())

                        d.pg.mouse.wheel(0,5000)
                        d.pg.wait_for_timeout(350)
                        bottom=position()

                        check(label+" scroll to upcoming rounds",
                              bottom["max"]>0 and
                              abs(bottom["top"]-bottom["max"])<=2)
                        check(label+" target at bottom",target_visible())

                        board.evaluate("(b,y)=>b.scrollTop=y",original)
                        d.pg.wait_for_timeout(150)

                        check(label+" return to original position",
                              abs(position()["top"]-original)<=2)
                        check(label+" scrolling preserves state",
                              before==state("JSON.stringify(match)"))

                        inspect_history(label+" restored")

                    start("halveit")

                    rounds = [
                        20,"EVEN",19,"ODD",18,"TRIPLE",
                        17,"DOUBLE",16,"CHOICE",15,"BULL"
                    ]

                    for r,t in enumerate(rounds):
                        check(f"Halve-It round {r+1} target",
                              state("match.leg.round")==r and
                              d.pg.locator(".bt-val").inner_text()==str(t))

                        visibility("halveit",r+1)
                        inspect_history(f"Halve-It {t} start")
                        if t in ("EVEN","ODD","DOUBLE","CHOICE"):
                            inspect_scroll(f"Halve-It {t}")
                        if t in (20,"EVEN","ODD","TRIPLE","DOUBLE","CHOICE","BULL"):
                            folder = Path.home() / "darts-small-screen-v1-11-extended-visuals"
                            folder.mkdir(exist_ok=True)
                            d.pg.screenshot(path=str(
                                folder / f"{w}x{h}-{style}-{t}.png"
                            ))


                        for player in range(2):
                            who = state("match.cur")
                            before = state(f"match.leg.p[{who}].total")

                            if t=="EVEN":
                                enter(60)
                                score=60
                            elif t=="ODD":
                                enter(45)
                                score=45
                            else:
                                if t=="TRIPLE":
                                    n,m=20,3
                                elif t=="DOUBLE":
                                    n,m=20,2
                                elif t=="CHOICE":
                                    click('[data-ch="20"]')
                                    n,m=20,3
                                elif t=="BULL":
                                    n,m=25,2
                                else:
                                    n,m=t,3

                                click(f'[data-hd="{n}"][data-hmm="{m}"]')
                                click('[data-act="crest"]')
                                score=n*m

                            check(f"Halve-It {t} player {who+1} scoring",
                                  state(f"match.leg.p[{who}].total")==before+score)
                            if player==0:
                                check(f"Halve-It {t} turn transfer",
                                      state("match.cur")!=who)
                                inspect_history(
                                    f"Halve-It {t} populated",
                                    populated=t in ("EVEN","ODD","DOUBLE","CHOICE")
                                )

                    check("Halve-It full game completion",
                          state("!!match.over && match.over.type==='match'"))

                    start("shanghai")

                    for r in range(20):
                        check(f"Shanghai round {r+1} target",
                              state("match.leg.round")==r and
                              d.pg.locator(".bt-val").inner_text()==str(r+1))

                        visibility("shanghai",r+1)
                        inspect_history(f"Shanghai {r+1} start")
                        if r in (5,10,15):
                            inspect_scroll(f"Shanghai {r+1}")

                        for player in range(2):
                            who=state("match.cur")
                            before=state(f"match.leg.p[{who}].total")

                            click(f'[data-rg="{r+1}"][data-m="3"]')
                            click('[data-act="crest"]')

                            check(f"Shanghai round {r+1} player {who+1}",
                                  state(f"match.leg.p[{who}].total")==before+3*(r+1))
                            if player==0:
                                check(f"Shanghai {r+1} turn transfer",
                                      state("match.cur")!=who)
                                inspect_history(
                                    f"Shanghai {r+1} populated",
                                    populated=r in (5,10,15)
                                )

                    check("Shanghai full game completion",
                          state("!!match.over && match.over.type==='match'"))

                print("JAVASCRIPT ERRORS:",d.errs,flush=True)
                if d.errs:
                    raise RuntimeError("Browser JavaScript errors")
                d.ctx.close()

            browser.close()
    finally:
        server.shutdown()

print(f"FUNCTIONAL TOTAL: {passed}/{total} PASS")
sys.exit(0 if passed==total==4216 else 1)
