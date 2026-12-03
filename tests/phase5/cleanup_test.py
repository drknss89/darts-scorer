#!/usr/bin/env python3
"""Phase 5: the administrator cleanup report is a dry run that classifies every game correctly and never
writes. Seeds an emulator namespace, runs tools/cleanup_dryrun.py against it, checks each category."""
import json, os, sys, subprocess, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "phase2")); sys.path.insert(0, os.path.join(ROOT, "tools"))
import phase2_client as h, cleanup_dryrun as C
NS = "demo-darts-clean"; DAY = 86400000
NOW = 1796256000000                                     # 2026-12-03T00:00:00Z
def rec(code, gid, date, pids): return json.dumps({"id": gid, "date": date, "title": "501", "players": [{"name": f"P{i}", "pid": p, "raw": {}} for i, p in enumerate(pids)]})
def game(created, updated=None, ended=None, recs=(), pres=False, meta=True, **extra):
    g = {"state": {"match": "{}", "rev": 1, "by": "U1", "cur": 0, "phase": "over", "updated": updated or created}, "members": {"U1": {"role": "player", "name": "Ann"}}}
    if meta: g["meta"] = {"v": 2, "owner": "U1", "created": created}
    if ended: g["session"] = {"ended": ended}
    if recs: g.setdefault("session", {})["games"] = {r[0]: r[1] for r in recs}
    if pres: g["presence"] = {"host": {"dev": "d1", "t": updated or created}}
    g.update(extra); return g
D = lambda n: NOW - n * DAY
data = {
  "games": {
    "LEGA": game(D(500), meta=False),
    "ACTV": game(D(90), D(80), pres=True),
    "RECN": game(D(20), D(3)),
    "ENDR": game(D(20), D(10), D(10), [("g1", rec("ENDR", "g1", D(11), ["u:U1"]))]),
    "ENDV": game(D(50), D(40), D(40), [("g1", rec("ENDV", "g1", D(41), ["u:U1", "g:U1:G7"])), ("g2", rec("ENDV", "g2", D(40.5), ["u:U1"]))]),
    "ENDM": game(D(50), D(40), D(40), [("g1", rec("ENDM", "g1", D(41), ["u:U2"]))]),
    "ENDF": game(D(50), D(40), D(40), [("g1", rec("ENDF", "g1", D(41), ["u:U1"])), ("g2", rec("ENDF", "g2", D(40.6), ["u:U1"]))]),
    "ENDE": game(D(50), D(40), D(40)),
    "OLDX": game(D(900), D(800), D(800), [("g1", rec("OLDX", "g1", D(801), ["u:U3"]))]),
    "ABNE": game(D(90), D(70)),
    "ABNR": game(D(90), D(70), None, [("g1", rec("ABNR", "g1", D(71), ["u:U1"]))]),
    "MIDL": game(D(40), D(30)),
    "WAIT": game(D(90), D(70), intents={"i1": {"uid": "U1"}}),
  },
  "users": {
    "U1": {"name": "Ann", "history": {f"ENDV-{D(41)}": {"date": D(41), "games": [{"title": "501"}, {"title": "501"}]},
                                       f"ENDF-{D(41)}": {"date": D(41), "games": [{"title": "501"}]}},
           "guests": {"G7": {"name": "Gus", "history": {f"ENDV-{D(41)}": {"date": D(41), "games": [{"title": "501"}]}}}}},
    "U2": {"name": "Bob"}, "U3": {"name": "Cy"},
  },
  "players": {"legacy": {"name": "old"}},
  "cams": {"ENDV": {"owner": "U1"}},
}
h.admin("PUT", ".settings/rules", NS, json.dumps({"rules": {".read": False, ".write": False}}).encode())
h.admin("PUT", "", NS, json.dumps(data).encode())
before = hashlib.sha256(json.dumps(h.admin("GET", "", NS), sort_keys=True).encode()).hexdigest()
out = os.path.join(HERE, "out"); os.makedirs(out, exist_ok=True)
rep = C.main(["--emulator", "http://127.0.0.1:9000", "--ns", NS, "--now", "2026-12-03", "--out", os.path.join(out, "cleanup_report.md"), "--json", os.path.join(out, "cleanup_report.json")])
st = {r["code"]: r["status"] for r in rep["games"]}
want = {"LEGA": "PROTECTED_LEGACY", "ACTV": "PROTECTED_ACTIVE", "RECN": "PROTECTED_ACTIVE", "ENDR": "PROTECTED_RECENT_END",
        "ENDV": "ELIGIBLE_NEEDS_BACKUP", "ENDM": "BLOCKED_UNVERIFIED", "ENDF": "BLOCKED_UNVERIFIED", "ENDE": "ELIGIBLE_NEEDS_BACKUP",
        "OLDX": "BLOCKED_UNVERIFIED", "ABNE": "ELIGIBLE_NEEDS_BACKUP", "ABNR": "BLOCKED_UNVERIFIED", "MIDL": "PROTECTED_RECENT", "WAIT": "PROTECTED_ACTIVE"}
G = "CLEAN"
for k, v in want.items(): h.ok(G, f"{k}: {v}", st.get(k) == v, (st.get(k), next(r["reason"] for r in rep["games"] if r["code"] == k)))
h.ok(G, "age alone is not enough: a 800-day-old ended session without verified history stays blocked", st["OLDX"] == "BLOCKED_UNVERIFIED")
h.ok(G, "without a backup nothing is marked deletable", not any(s == "WOULD_BE_ELIGIBLE" for s in st.values()) and rep["would_free_bytes_if_approved"] == 0)
# with a backup of exactly ENDV (and a stale backup of ABNE), only ENDV becomes 'would be eligible'
bk = {"games": {"ENDV": data["games"]["ENDV"], "ABNE": dict(data["games"]["ABNE"], extra=1)}}
bp = os.path.join(out, "backup.json"); json.dump(bk, open(bp, "w"))
rep2 = C.main(["--emulator", "http://127.0.0.1:9000", "--ns", NS, "--now", "2026-12-03", "--backup", bp, "--out", os.path.join(out, "cleanup_report_backup.md")])
st2 = {r["code"]: r["status"] for r in rep2["games"]}
h.ok(G, "with a verified backup: only the verified game is 'would be eligible'; a stale backup doesn't count", st2["ENDV"] == "WOULD_BE_ELIGIBLE" and st2["ABNE"] == "ELIGIBLE_NEEDS_BACKUP", (st2["ENDV"], st2["ABNE"]))
h.ok(G, "profiles, history and the legacy players data are reported as never touched", rep["protected_never_touched"] == {"users_profiles": 3, "legacy_players_node": True})
after = hashlib.sha256(json.dumps(h.admin("GET", "", NS), sort_keys=True).encode()).hexdigest()
h.ok(G, "dry run: the database is byte-for-byte unchanged, 0 deletes", before == after and rep["deletes_performed"] == 0 and rep["dry_run"])
src = open(os.path.join(ROOT, "tools", "cleanup_dryrun.py")).read()
h.ok(G, "the tool has no write or delete code path (no DELETE/PUT/PATCH/POST, no .remove/.set)", not any(w in src for w in ('"DELETE"', '"PUT"', '"PATCH"', '"POST"', "method=", ".remove(", ".set(")))
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "cleanup_dryrun.py"), "--emulator", "https://darts-scorer-c9db4-default-rtdb.firebaseio.com", "--ns", "x"], capture_output=True, text=True)
h.ok(G, "refuses to read anything but a local emulator (live data only via an export file)", r.returncode != 0 and "Refusing" in (r.stderr + r.stdout))
fails = [x for x in h.R if x[1] != "PASS"]
print(f"TOTAL {len(h.R)-len(fails)}/{len(h.R)} PASS"); sys.exit(1 if fails else 0)
