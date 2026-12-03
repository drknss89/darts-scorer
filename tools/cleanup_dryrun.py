#!/usr/bin/env python3
"""Darts Scorer: administrator cleanup report (DRY RUN ONLY).

Reads a Realtime Database export (or a local emulator) and reports which online games WOULD be eligible
for removal under the proposed policy, and why every other game is protected. It never deletes, never
writes and has no code path that could: the report is for review by the owner.

  python3 tools/cleanup_dryrun.py --export darts-export.json [--backup backup.json] [--now 2026-12-03] \
          [--out report.md] [--json report.json]
  python3 tools/cleanup_dryrun.py --emulator http://127.0.0.1:9000 --ns demo-darts   (emulator only)

Policy (proposed, Phase 5):
  * Personal profiles and history (users/...) are never touched.
  * Legacy games (no meta: made by app versions before the security update) and the old top-level
    `players` data are protected until the migration decision.
  * Active or recent games are protected: scoreboard present, or any activity in the last 14 days.
  * Ended sessions become eligible 30 days after ending, ONLY if every linked participant's history for
    that session is verified present (same session id, every finished game in it).
  * Sessions never ended become eligible after 60 days without any activity, ONLY if they hold no
    finished game whose stats were never delivered (those need "End session" first).
  * Age alone is never enough. And nothing may be deleted without a verified backup of that game.
"""
import argparse, datetime, hashlib, json, sys, urllib.parse, urllib.request

DAY = 86400000
RECENT_DAYS, ENDED_DAYS, ABANDONED_DAYS = 14, 30, 60

def load_export(path):
    with open(path, encoding="utf-8") as f: return json.load(f) or {}

def load_emulator(url, ns):
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ("127.0.0.1", "localhost", "::1"):
        sys.exit("Refusing: --emulator only reads a local emulator. For the live database use an export file.")
    req = urllib.request.Request(f"{url.rstrip('/')}/.json?ns={urllib.parse.quote(ns)}", headers={"Authorization": "Bearer owner"})
    with urllib.request.urlopen(req) as r: return json.loads(r.read() or b"null") or {}

def canon(v): return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def digest(v): return hashlib.sha256(canon(v).encode()).hexdigest()
def size(v): return len(canon(v).encode())
def days(ms, now): return None if not ms else round((now - ms) / DAY, 1)

def records(game):
    out = []
    for k, s in ((game.get("session") or {}).get("games") or {}).items():
        try: out.append(json.loads(s) if isinstance(s, str) else s)
        except Exception: out.append({"id": k, "_unreadable": True})
    return sorted(out, key=lambda r: r.get("date") or 0)

def history_path(pid):
    parts = str(pid).split(":")
    if parts[0] == "u" and len(parts) == 2: return ["users", parts[1], "history"]
    if parts[0] == "g" and len(parts) == 3: return ["users", parts[1], "guests", parts[2], "history"]
    return None

def get(root, path):
    v = root
    for p in path:
        if not isinstance(v, dict) or p not in v: return None
        v = v[p]
    return v

def verify_history(root, code, recs):
    """every linked participant must have this session's history entry containing each of their finished games"""
    if not recs: return True, []
    sid = f"{code}-{recs[0].get('date')}"
    problems, seen = [], {}
    for r in recs:
        if r.get("_unreadable"): problems.append(f"record {r.get('id')} unreadable"); continue
        for p in (r.get("members") or r.get("players") or []):
            pid = p.get("pid")
            if pid: seen.setdefault(pid, 0); seen[pid] += 1
    for pid, n in seen.items():
        path = history_path(pid)
        if not path: problems.append(f"{pid}: unknown profile key"); continue
        h = get(root, path + [sid])
        games = (h or {}).get("games") or []
        games = games if isinstance(games, list) else list(games.values())
        if not h: problems.append(f"{pid}: no history for session {sid}")
        elif len(games) < n: problems.append(f"{pid}: history has {len(games)} of {n} games")
    return not problems, problems

def classify(root, code, g, now, backup):
    meta, st, sess = g.get("meta") or {}, g.get("state") or {}, g.get("session") or {}
    pres = (g.get("presence") or {}).get("host") or None
    created, updated, ended = meta.get("created"), st.get("updated"), sess.get("ended")
    last = max([x for x in (created, updated, ended, (pres or {}).get("t")) if isinstance(x, (int, float))] or [0])
    recs = records(g)
    row = dict(code=code, bytes=size(g), owner=meta.get("owner"), last_activity_days=days(last, now), ended_days=days(ended, now),
               finished_games=len(recs), blocks=sum(len(v or {}) for v in (g.get("arc") or {}).values()))
    backed = bool(backup) and isinstance(backup.get("games"), dict) and code in backup["games"] and digest(backup["games"][code]) == digest(g)
    row["backup_verified"] = backed
    if not meta:
        return dict(row, status="PROTECTED_LEGACY", reason="made by an older app version (no meta): kept until the migration decision")
    if pres:
        return dict(row, status="PROTECTED_ACTIVE", reason="a scoreboard is connected")
    if ended and now - ended < ENDED_DAYS * DAY:
        return dict(row, status="PROTECTED_RECENT_END", reason=f"ended {days(ended, now)} days ago (eligible after {ENDED_DAYS})")
    if last and now - last < RECENT_DAYS * DAY:
        return dict(row, status="PROTECTED_ACTIVE", reason=f"activity in the last {RECENT_DAYS} days")
    if g.get("intents") or g.get("requests"):
        return dict(row, status="PROTECTED_ACTIVE", reason="moves or join requests still waiting")
    if ended:
        if now - ended < ENDED_DAYS * DAY:
            return dict(row, status="PROTECTED_RECENT_END", reason=f"ended {days(ended, now)} days ago (eligible after {ENDED_DAYS})")
        okh, probs = verify_history(root, code, recs)
        if not okh:
            return dict(row, status="BLOCKED_UNVERIFIED", reason="participant history not verified: " + "; ".join(probs[:5]))
        return dict(row, status="WOULD_BE_ELIGIBLE" if backed else "ELIGIBLE_NEEDS_BACKUP",
                    reason=f"ended {days(ended, now)} days ago; every linked participant's history verified" + ("" if backed else "; no verified backup of this game"))
    if not last or now - last < ABANDONED_DAYS * DAY:
        return dict(row, status="PROTECTED_RECENT", reason=f"not ended, last activity {days(last, now)} days ago (abandoned after {ABANDONED_DAYS})")
    if recs:
        return dict(row, status="BLOCKED_UNVERIFIED", reason=f"never ended but holds {len(recs)} finished game(s) whose stats were never delivered: the owner should end the session first")
    return dict(row, status="WOULD_BE_ELIGIBLE" if backed else "ELIGIBLE_NEEDS_BACKUP",
                reason=f"abandoned: no activity for {days(last, now)} days and no finished games" + ("" if backed else "; no verified backup of this game"))

def report(root, now, backup):
    games = root.get("games") or {}
    rows = [classify(root, code, g or {}, now, backup) for code, g in sorted(games.items())]
    cams = sorted((root.get("cams") or {}).keys())
    counts = {}
    for r in rows: counts[r["status"]] = counts.get(r["status"], 0) + 1
    users = root.get("users") or {}
    return {
        "dry_run": True, "deletes_performed": 0, "generated": datetime.datetime.fromtimestamp(now / 1000, tz=datetime.timezone.utc).isoformat(),
        "policy": {"recent_days": RECENT_DAYS, "ended_days": ENDED_DAYS, "abandoned_days": ABANDONED_DAYS},
        "backup_provided": bool(backup),
        "protected_never_touched": {"users_profiles": len(users), "legacy_players_node": "players" in root},
        "counts": counts, "camera_links": cams,
        "would_free_bytes_if_approved": sum(r["bytes"] for r in rows if r["status"] == "WOULD_BE_ELIGIBLE"),
        "games": rows,
    }

def markdown(rep):
    L = ["# Darts Scorer cleanup report (DRY RUN: nothing was deleted)", "",
         f"Generated {rep['generated']}. Policy: active/recent {rep['policy']['recent_days']} days, ended {rep['policy']['ended_days']} days, abandoned {rep['policy']['abandoned_days']} days.",
         f"Backup provided: {'yes' if rep['backup_provided'] else 'NO: nothing may be deleted without a verified backup'}.",
         f"Never touched: {rep['protected_never_touched']['users_profiles']} user profiles with their history" + ("; the legacy `players` data" if rep['protected_never_touched']['legacy_players_node'] else "") + ".", "",
         "| Status | Games |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(rep["counts"].items())] + ["",
         "| Game | Status | Last activity (days) | Ended (days) | Finished games | Blocks | Size | Reason |", "|---|---|---|---|---|---|---|---|"]
    for r in rep["games"]:
        L.append(f"| {r['code']} | {r['status']} | {r['last_activity_days']} | {r['ended_days']} | {r['finished_games']} | {r['blocks']} | {r['bytes']:,} B | {r['reason']} |")
    L += ["", f"Would free if approved: {rep['would_free_bytes_if_approved']:,} B (games marked WOULD_BE_ELIGIBLE only).",
          "This tool has no delete function. Removal needs the owner's approval, a verified backup and a separate, reviewed step."]
    return "\n".join(L)

def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = a.add_mutually_exclusive_group(required=True)
    src.add_argument("--export"); src.add_argument("--emulator")
    a.add_argument("--ns", default="demo-darts"); a.add_argument("--backup"); a.add_argument("--now")
    a.add_argument("--out"); a.add_argument("--json")
    o = a.parse_args(argv)
    root = load_export(o.export) if o.export else load_emulator(o.emulator, o.ns)
    backup = load_export(o.backup) if o.backup else None
    now = int(datetime.datetime.fromisoformat(o.now).replace(tzinfo=datetime.timezone.utc).timestamp() * 1000) if o.now else int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)
    rep = report(root, now, backup)
    md = markdown(rep)
    if o.out: open(o.out, "w").write(md)
    else: print(md)
    if o.json: json.dump(rep, open(o.json, "w"), indent=1)
    return rep

if __name__ == "__main__":
    main()
