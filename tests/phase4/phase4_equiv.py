#!/usr/bin/env python3
"""Phase 4: expanded online equivalence (3 players x 21 games, 8 players, 2v2 teams, Medley), emulators only.
  cd tests && npx firebase emulators:exec --config firebase.json --project demo-darts --only database,auth "python3 phase4/phase4_equiv.py"
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase2"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phase3"))
import phase2_client as h, phase3_client as p3
from playwright.sync_api import sync_playwright
OUT = os.path.join(h.ROOT, "tests", "phase4", "out"); os.makedirs(OUT, exist_ok=True)
NS = "demo-darts-p4e"
CONFIGS = [
    dict(tag="EQ3", nplayers=3, games=p3.GAMES, owners={0: 0, 1: 1, 2: 2}, seed0=300, accounts=("e3a", "e3b", "e3c")),
    dict(tag="EQ8", nplayers=8, games=["501", "medley", "cricket", "cutthroat", "killer", "halveit", "bobs"],
         owners={0: 0, 1: 1, 2: 2, 3: 0, 4: 1, 5: 2, 6: 0, 7: 1}, seed0=800, accounts=("e8a", "e8b", "e8c")),
    dict(tag="EQT", nplayers=4, teams=2, games=["501", "medley", "cricket", "shanghai", "countup", "catch40"],
         owners={0: 0, 1: 1}, seed0=900, accounts=("eta", "etb", "etc")),
]
def main():
    site = os.path.join(OUT, "site_eq"); h.build_site(os.path.join(site, "new"), h.wt_src, NS); srv = h.serve(site)
    h.set_rules(NS, "final")
    only = os.environ.get("P4E_ONLY")
    with sync_playwright() as p:
        h.Dev.__init__.__defaults__ = ("new", True)
        for c in CONFIGS:
            if only and c["tag"] != only: continue
            g = os.environ.get("P4E_GAMES")
            games = g.split(",") if g else c["games"]
            # a fresh browser for every few games keeps memory low with 8 players
            for k in range(0, len(games), 4):
                br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
                try: p3.equivalence(br, NS, **dict(c, games=games[k:k + 4], seed0=c["seed0"] + k, accounts=tuple(a + str(k) for a in c["accounts"])))
                except Exception as e:
                    import traceback; traceback.print_exc(); h.ok(c["tag"], f"{c['tag']} games {games[k:k+4]} completed", False, e)
                br.close()
    srv.shutdown()
    json.dump(h.R, open(os.path.join(OUT, "phase4_equiv_results.json"), "w"), indent=1)
    fails = [r for r in h.R if r[1] != "PASS"]
    print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)
if __name__ == "__main__":
    main()
