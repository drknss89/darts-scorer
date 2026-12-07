#!/usr/bin/env python3
"""Owner-only, READ-ONLY history of the privileged users' roles on one project (revision 12/13 proposal). Safe to paste.

  python3 proposals/infra/inspect/ownership_history.py                 # LIVE, events since 2026-11-01
  python3 proposals/infra/inspect/ownership_history.py --since 2026-10-01 --project live|stg|sec
  python3 proposals/infra/inspect/ownership_history.py --help

Why: the revision-11 verifier could not explain how U1 regained Owner after U2 removed it on 2026-11-06. This tool
looks beyond SetIamPolicy:
  * EVERY Admin Activity and System Event entry of the project since --since (no method filter), oldest first;
    an entry is shown when it names U1 or U2 anywhere (request, response, metadata; matched case-insensitively),
    mentions roles/owner or roles/admin, or its method looks IAM/membership related (policy, member, invite, owner,
    role). Ownership invitations and their acceptance are shown this way if they are logged at all (Google does not
    document how an invitation acceptance is logged for projects without an organisation).
  * policy deltas from both documented AuditData locations (serviceData, metadata), and any FULL policy recorded with
    an entry (response / request.policy): "after: U1 owner=yes" is direct evidence of the state at that moment.
  * Cloud Asset Inventory IAM-policy history (35 days) ONLY if cloudasset.googleapis.com is ALREADY enabled; this tool
    never enables it.
  * revision 13: ownership invitations and acceptances are reconciled strictly (rules in verify_findings.py,
    ownership_evidence): a successful AcceptProjectOwnership by the invitee on THIS project, after a successful
    InsertProjectOwnershipInvite* naming exactly that invitee, counts as "ACCEPT" (Owner from then on). Failed,
    other-project, unmatched, cancelled or unrecognised ownership events never explain anything; ambiguous ones make
    the result UNEXPLAINED. --structure prints the field layout (no values) of those entries.
Users are shown only as U1/U2 (same labels as verify_findings.py; "(you)" = the gcloud account). Method and service
names are printed; e-mail addresses, ids and tokens are not. Ends with, per privileged role of U1/U2, EXPLAINED (the
last evidence matches the current policy) or UNEXPLAINED. Exit 0 complete, 2 a log was unreadable or the limit was hit.
Changes nothing; no production user data is read.
"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL, verify_findings as VF

PROJ = {"live": D.PROD[0], "stg": D.PROJECTS["stg"][0], "sec": D.PROJECTS["sec"][0]}
LIMIT = 2000
WATCH_ROLES = ("roles/owner", "roles/admin")
METHOD_RX = re.compile(r"polic|member|invit|owner|role|grant|accept", re.I)

def labels_for(policy, me):
    users = sorted({m for b in policy.get("bindings", []) if b.get("role") in D.PRIV_ROLES for m in b.get("members", [])
                    if m.startswith("user:")})
    lab = {VF.norm(m): "U%d" % i for i, m in enumerate(users, 1)}
    if me and VF.norm("user:" + me) in lab: lab[VF.norm("user:" + me)] += " (you)"
    return lab, users

def read_log(g, pid, kind, since):
    flt = 'logName="projects/%s/logs/cloudaudit.googleapis.com%%2F%s" AND timestamp>="%sT00:00:00Z"' % (pid, kind, since)
    code, out, _ = g.runner(["logging", "read", flt, "--project", pid, "--order=asc", "--limit=%d" % LIMIT, "--format=json"])
    try: ev = json.loads(out or "[]") if code == 0 else None
    except ValueError: ev = None
    if not isinstance(ev, list) or not all(isinstance(e, dict) for e in ev): return None, "unreadable (exit %d)" % code
    return ev, ("limit %d reached: later events missing" % LIMIT if len(ev) >= LIMIT else "")

def asset_history(g, pid, since, lab):
    code, out, _ = g.runner(["services", "list", "--enabled", "--project", pid, "--format=json"])
    try: apis = {x["config"]["name"] for x in json.loads(out)} if code == 0 else None
    except (ValueError, KeyError, TypeError): apis = None
    if apis is None: return ["Asset Inventory history: UNKNOWN (enabled-API list unreadable)"], False
    if "cloudasset.googleapis.com" not in apis:
        return ["Asset Inventory history: not available (cloudasset.googleapis.com is not enabled; this tool does not enable it)"], True
    code, out, _ = g.runner(["asset", "get-history", "--project", pid, "--asset-names=//cloudresourcemanager.googleapis.com/projects/" + pid,
                             "--content-type=iam-policy", "--start-time=%sT00:00:00Z" % since, "--format=json"])
    try: win = json.loads(out) if code == 0 else None
    except ValueError: win = None
    if not isinstance(win, list): return ["Asset Inventory history: UNKNOWN (unreadable, exit %d)" % code], False
    lines = ["Asset Inventory IAM-policy history (35 days max): %d windows" % len(win)]
    for w in win:
        pol = ((w.get("asset") or {}).get("iamPolicy") or {}) if isinstance(w, dict) else {}
        roles = VF.role_map(pol.get("bindings", []))
        st = "; ".join("%s %s=%s" % (l, r.split("/")[1], "yes" if n in roles.get(r, set()) else "no") for n, l in lab.items() for r in WATCH_ROLES)
        lines.append("  from %s: %s" % (((w.get("window") or {}).get("startTime") or "?")[:19] if isinstance(w, dict) else "?", st))
    return lines, True

SAFE_KEY = re.compile(r"^[A-Za-z@_][A-Za-z0-9_.@-]{0,60}$")

def shape(entry, lab, pid, num):
    """Key paths of an entry with value CLASSES only: <U1>/<U2>, <project-id>, <project-number>, <owner-role>, <string>,
    number, boolean, null. Never a value."""
    out = []
    emails = {n.split(":", 1)[1]: l.split(" ")[0] for n, l in lab.items()}
    def cls(v):
        if isinstance(v, bool): return "boolean"
        if isinstance(v, (int, float)): return "number"
        if v is None: return "null"
        s = str(v).lower(); s2 = s.split(":", 1)[1] if ":" in s and "@" in s else s
        if s2 in emails: return "<%s>" % emails[s2]
        if s in (pid, "projects/" + pid): return "<project-id>"
        if s in (num, "projects/" + num): return "<project-number>"
        if s == "roles/owner": return "<owner-role>"
        return "<string>"
    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items(): walk(v, p + "." + (k if SAFE_KEY.match(str(k)) else "<key>"))
        elif isinstance(o, list):
            if not o: out.append(p + "[]=empty")
            for v in o[:5]: walk(v, p + "[]")
        else: out.append("%s=%s" % (p.lstrip("."), cls(o)))
    walk({k: entry.get(k) for k in ("protoPayload", "resource", "severity") if k in entry}, "")
    return "; ".join(sorted(set(out)))

def run(g, key="live", since="2026-11-01", me=None, structure=False):
    pid = PROJ[key]
    res = g.read("projects", "get-iam-policy", pid, kind="obj")
    if not res.ok: return "DATA: INCOMPLETE (current policy unreadable)", 2
    lab, users = labels_for(res.data, me)
    cur = VF.role_map(res.data.get("bindings", []))
    lines = ["Project %s; privileged users now: %s" % (key.upper(), ", ".join(
        "%s holds %s" % (lab[VF.norm(u)], ", ".join(sorted(r for r, ms in cur.items() if VF.norm(u) in ms and r in D.PRIV_ROLES))) for u in users))]
    complete, evidence, struct = True, {}, []
    num = {"live": D.PROD[1], "stg": D.PROJECTS["stg"][1], "sec": D.PROJECTS["sec"][1]}[key]
    for kind in ("activity", "system_event"):
        ev, note = read_log(g, pid, kind, since)
        if ev is None: lines.append("%s log: %s" % (kind, note)); complete = False; continue
        if note: complete = False
        ev = sorted(ev, key=lambda x: x.get("timestamp") or "")
        own, own_notes = VF.ownership_evidence(ev, pid, num, set(lab))
        shown = 0
        for i, e in enumerate(ev):
            pp = e.get("protoPayload") or {}
            text = json.dumps(e).lower()
            who = [l for n, l in lab.items() if n.split(":", 1)[1] in text]
            method, svc = pp.get("methodName") or "?", pp.get("serviceName") or "?"
            if not (who or any(r in text for r in WATCH_ROLES) or METHOD_RX.search(method)): continue
            shown += 1
            actor = (pp.get("authenticationInfo") or {}).get("principalEmail") or ""
            al = lab.get(VF.norm("user:" + actor)) or VF.actor_label(actor, {})
            parts = []
            for act, r, m in VF.entry_deltas(pp):
                if r in WATCH_ROLES and VF.norm(m) in lab:
                    parts.append("%s %s %s" % (act, r, lab[VF.norm(m)])); evidence.setdefault((VF.norm(m), r), []).append((e.get("timestamp", ""), act))
            for m, act, n in own.get(i, []):
                parts.append("%s Owner %s (%s)" % (act, lab[m], n)); evidence.setdefault((m, "roles/owner"), []).append((e.get("timestamp", ""), act))
            if structure and (VF.OWN_RX.search(method) or "invit" in method.lower()):
                struct.append("  %s %s: %s" % ((e.get("timestamp") or "")[:19], method, shape(e, lab, pid, num)))
            pol = VF.entry_policy(pp)
            if pol is not None:
                for n, l in lab.items():
                    for r in WATCH_ROLES:
                        has = n in pol.get(r, set()); parts.append("after: %s %s=%s" % (l, r.split("/")[1], "yes" if has else "no"))
                        evidence.setdefault((n, r), []).append((e.get("timestamp", ""), "PRESENT" if has else "ABSENT"))
            lines.append("  %s  %-12s %-36s %-50s actor=%s%s%s" % ((e.get("timestamp") or "")[:19], kind, svc, method[:50], al,
                         ("; names " + ",".join(who)) if who else "", ("; " + "; ".join(parts)) if parts else ""))
        lines.insert(len(lines) - shown, "%s log since %s: %d entries, %d shown%s" % (kind, since, len(ev), shown, ("; " + note) if note else ""))
        lines += ["  note: " + n for n in own_notes]
    a_lines, a_ok = asset_history(g, pid, since, lab); lines += a_lines; complete = complete and a_ok
    lines.append("RECONCILIATION (current policy vs last evidence in this window):")
    for u in users:
        n = VF.norm(u)
        for r in WATCH_ROLES:
            held = n in cur.get(r, set()); evs = sorted(evidence.get((n, r), []))
            last = evs[-1] if evs else None
            same = {a for t, a in evs if last and t == last[0]}
            plus, minus = {"ADD", "PRESENT", "ACCEPT"}, {"REMOVE", "ABSENT"}
            if last is None: st = "NO EVIDENCE in window (granted earlier, or by a path not logged)"
            elif "?" in same or (same & plus and same & minus):
                st = "UNEXPLAINED (ambiguous evidence at %s: %s)" % (last[0][:19], ",".join(sorted(same)))
            else:
                ok = (last[1] in plus) == held
                st = ("EXPLAINED" if ok else "UNEXPLAINED") + " (last evidence %s %s)" % (last[1], last[0][:19])
            lines.append("  %s %s: held now=%s; %s" % (lab[n], r, "yes" if held else "no", st))
    if structure:
        lines += ["STRUCTURE of ownership/invitation entries (key paths and value classes only):"] + (struct or ["  none found"])
    lines.append("Nothing was changed. DATA: %s" % ("complete" if complete else "INCOMPLETE (exit 2)"))
    return CL.sanitize("\n".join(lines)), (0 if complete else 2)

def main(argv=None, g=None, me=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="Read-only. Full description: the module documentation.")
    ap.add_argument("--project", choices=sorted(PROJ), default="live")
    ap.add_argument("--since", default="2026-11-01", help="YYYY-MM-DD (Admin Activity logs are kept 400 days)")
    ap.add_argument("--structure", action="store_true", help="also print the field layout (no values) of ownership/invitation entries")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.since): ap.error("--since must be YYYY-MM-DD")
    if g is None:
        def real(args):
            p = subprocess.run(["gcloud"] + args, capture_output=True, text=True, timeout=300)
            return p.returncode, p.stdout, p.stderr
        g = D.Gcloud(real)
        try: me = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True, timeout=60).stdout.strip() or None
        except (OSError, subprocess.SubprocessError): print("DATA: INCOMPLETE (gcloud could not be run)"); return 2
    try: text, code = run(g, a.project, a.since, me, a.structure)
    except (OSError, subprocess.SubprocessError) as e: print("DATA: INCOMPLETE (gcloud failed: %s)" % e.__class__.__name__); return 2
    print(text); return code

if __name__ == "__main__":
    sys.exit(main())
