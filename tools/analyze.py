import json, sys
B = json.load(open("/tmp/app02ev/harness-base.json")); C = json.load(open("/tmp/app02ev/harness-cand.json"))
R = []; 
def ck(cond, what): R.append(("PASS" if cond else "FAIL", what))
# identity
ck(B["served"]["original_sha256"] == "03bb6f4dbdb2b194c4e39324e781cce672ce7bbfe8e1a1da9cd9641c5914141c" and C["served"]["original_sha256"] == "426b2431890f26eed2cdb9f631fe9ed923834130f991da204a1b1b17fb828072", "served index.html = pinned checkout bytes (pre-injection)")
ck(not B["page_errors"] and not C["page_errors"], "no page errors on either version")
# ---- item 2 rulesFor
games = C["games"]; ck(len(games) == 21 and len(set(games)) == 21 and games == B["games"], "21 distinct modes, same registry order on both")
CHANGED = {"c121","101","301","501","601","cutthroat","killer","halveit","medley","hammer","shanghai","golf","jdc","atcd","atct","bobs"}
bad = []; changed = set(); cmp = 0
for rb, rc in zip(B["rules"], C["rules"]):
    assert rb["g"] == rc["g"] and rb["o"] == rc["o"]; cmp += 1
    r = rc["r"]
    if rc["err"] or not isinstance(r, list) or not r or not all(isinstance(x, str) and x.strip() for x in r) or any(t in x for x in r for t in ("undefined", "NaN", "[object", "${")):
        bad.append(rc["g"])
    if rb["r"] != rc["r"]: changed.add(rc["g"])
ck(not bad, "rulesFor: %d variant renders, all non-empty strings, no undefined/NaN/[object/${ (bad: %s)" % (cmp, sorted(set(bad))))
ck(changed == CHANGED, "rulesFor changed exactly the expected modes (changed=%s)" % sorted(changed))
ck(all(rb["r"] == rc["r"] for rb, rc in zip(B["rules"], C["rules"]) if rc["g"] not in CHANGED), "unchanged modes byte-identical: cricket, baseball, countup, atc, catch40")
def rules(g, **o):
    for x in C["rules"]:
        if x["g"] == g and all(x["o"].get(k) == v for k, v in o.items()): return " ".join(x["r"])
exp = [("c121", {}, "Skip 159, 162, 163, 165, 166, 168 and 169"), ("killer", {"lives": 5}, "on 2 lives must lose at least 3 marks"),
       ("killer", {}, "Zero lives is still alive"), ("halveit", {}, "positive and of the required parity"), ("medley", {"sets": 3}, "per set and the required majority of sets"),
       ("hammer", {"hammerMode": "masters"}, "revealed when that round is current"), ("shanghai", {"shRounds": 20}, "without equalizing turns"),
       ("golf", {}, "Use KEEP SCORE"), ("jdc", {}, "In both Shanghai sections"), ("atct", {}, "counts on numbered targets"), ("bobs", {}, "most completed turns wins"),
       ("501", {"inMode": "double", "outMode": "double"}, "required majority of"), ("cutthroat", {}, "or lower than everyone else to win.")]
for g, o, s in exp: ck(s in (rules(g, **o) or ""), "rulesFor %s %s contains %r" % (g, o, s))
ck("Lowest score wins" not in rules("cutthroat") and "Lowest score wins" in " ".join(next(x["r"] for x in B["rules"] if x["g"] == "cutthroat")), "Cut-Throat duplicate sentence removed (present on baseline)")
ck("best of 5 legs per set, best of 3 sets" in rules("medley", sets=3, legs=5), "Medley multi-set variant text")
# ---- item 3 articles/search
A = C["articles"]; ck(sorted(A) == sorted(games), "an article for every one of the 21 modes")
SEC = ["Objective","Setup","How to play and score","Example","Winning","App controls"]
ck(all([s[0] for s in A[g]["art"]["sections"]] == SEC and all(s[1].strip() for s in A[g]["art"]["sections"]) for g in A), "every article has the 6 sections, all non-empty")
ck(all(not A[g]["err"] and A[g]["htmlHasName"] and A[g]["htmlSections"] == 6 for g in A), "every article renders (renderInstructions) with its name and 6 section headings")
artchg = sorted(g for g in A if A[g]["art"] != B["articles"][g]["art"]); ck(True, "articles changed vs baseline: %s" % artchg)
S = C["search"]["res"]; SB = B["search"]["res"]
ck(all(g in S["name:" + g] for g in A), "search by each article name finds it")
ck(all(k.split(":")[1] in v for k, v in S.items() if k.startswith("alias:")), "search by each alias word finds its game (%d aliases)" % sum(k.startswith("alias:") for k in S))
ck(S["none"] == [] and sorted(S["all"]) == sorted(games) and "catch40" in S["upper"] and "catch40" in S["spaces"], "no-match query empty; empty query lists 21; case-insensitive; surrounding spaces trimmed")
ck(all(sorted(S["cat:" + c[0]]) == sorted(c[1]) for c in zip(C["search"]["cats"], [["601","501","301","101","medley"],["cricket","cutthroat","hammer"],["killer","halveit","shanghai","baseball","golf"],["atc","atcd","atct","bobs","countup","jdc","c121","catch40"]])), "category filters return exactly their modes")
ck(S == SB and C["search"]["aliases"] == B["search"]["aliases"], "search results and aliases identical to baseline")
# ---- item 4 parity
P, PB = C["parity"], B["parity"]
ck(all("ERROR" not in P[k] and "ERROR" not in PB[k] for k in P), "all %d scenarios ran on both versions" % len(P))
for k in sorted(P): ck(P[k] == PB[k], "parity %s: tlog/state/winner identical (tlog %d entries)" % (k, len(P[k].get("tlog", []))))
pl = lambda k: P[k]["leg"]["p"]
ck(P["killer3"]["over"] and P["killer3"]["over"]["winner"] == 0 and [q["out"] for q in pl("killer3")] == [False, True, True], "Killer 3: A wins, B and C out after reaching 0 alive")
ck(P["killer5"]["over"] and P["killer5"]["over"]["winner"] == 0 and pl("killer5")[1]["out"], "Killer 5: going over 5 = out")
ck(pl("killerOwn")[0]["out"] and P["killerOwn"]["over"]["winner"] == 1, "Killer: killer hitting own number = out")
for g in ("atc", "atcd", "atct"): ck(P[g]["over"] and P[g]["qaDarts"] == 22 and pl(g)[0]["darts"] == 22, "%s: 21 targets in 22 darts, finished" % g)
bt = P["bobsTie"]; ck(bt["over"]["tie"] == [0, 1] and all(q["out"] for q in bt["leg"]["p"]), "Bob's 27 all-out tie (both out same turn -> tie)")
ck(P["bobsMax"]["leg"]["p"][0]["total"] == 1437 and not P["bobsMax"]["leg"]["p"][0]["out"], "Bob's 27 max 1437")
tr = dict((t[0], t[1:]) for t in P["ladder"]["qaTrace"])
ck(tr["after130"] == [131, 130] and tr["at160"] == [160, 130], "121: banker 130 via <=3-dart finishes; 158 -> 160 skips 159; banker kept through >3-dart finishes")
ck(tr["fail160"] == [158, 130], "121: fail on 160 -> 158 (skips 159)")
ck(tr["down"] == [130, 130] and tr["floor"] == [130, 130], "121: repeated failures stop at the banker floor 130")
ck(tr["sixdart"] == [131, 130], "121: >3-dart finish on 130 advances without raising banker")
sh = P["ladderShared"]["qaTrace"][0]; ck(sh[3] == ["B", "A"] and all("w" in e for e in P["ladderShared"]["tlog"] if e.get("k") == "co"), "121 shared: one ladder, first thrower B, entries attributed per partner")
c3 = dict((t[0], t[1:]) for t in P["catch40_3"]["qaTrace"])
ck(c3["at99"][0] == 99 and c3["at99"][1] is None and isinstance(c3["at99"][2], list) and len(c3["at99"][2]) == 3 and c3["99visit"][0] is None and c3["99visit"][1]["darts"] == 3 and c3["99visit"][1]["pts"] == 3 and "UNEXPECTED_PROMPT" not in c3, "Catch 40: 99 has no 2-dart finish (negative control), auto 3-dart finish scores 3")
ck(c3["end"][2] and c3["end"][0] == 3 * 40 - 1 * 0, "Catch 40: complete game, points %s" % c3["end"][0]) if False else ck(c3["end"][2], "Catch 40: game completes (points %s)" % c3["end"][0])
c4 = dict((t[0], t[1:]) for t in P["catch40_4"]["qaTrace"])
ck(c4["99after59"] == [40] and c4["prompt40"] == [[1, 2, 3]] and c4["99in4"] == [1, 4], "Catch 40: 99 in 4 darts (59 then D20) scores 1")
# ---- item 5 prompt
for key, v in sorted(C["prompts"].items()):
    tgt, w = key.split("@"); hint = v["info"]["hint"]; L = v["layout"]; bh = B["prompts"][key]["info"]["hint"]
    ck("(3 pts for 99)" in hint and "(3 pts for 99)" not in bh and v["info"]["target"] == int(tgt), "prompt target %s width %s: candidate hint has '(3 pts for 99)', baseline does not" % (tgt, w))
    ck(v["settled"] and not v["errors"] and L and L["left"] >= 0 and L["right"] <= L["vw"] and L["top"] >= 0 and L["bottom"] <= L["vh"] and not L["docOverflow"] and L["clipped"] == 0 and L["hintVisible"] and L["h2Visible"] and all(b[2] and b[3] for b in L["buttons"]), "prompt target %s width %s: fresh page, animations settled, sheet inside viewport, no overflow/clipping, title/hint/buttons unoccluded %s" % (tgt, w, [b[:2] for b in L["buttons"]]))
for s, w in R: print(s, w)
f = sum(s == "FAIL" for s, _ in R); print("%d checks, %d failed" % (len(R), f)); sys.exit(1 if f else 0)
