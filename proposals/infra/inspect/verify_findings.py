#!/usr/bin/env python3
"""Owner-only, READ-ONLY verification of the four blocking IAM findings (revision 10 proposal). Safe to paste.

  python3 proposals/infra/inspect/verify_findings.py            # all four findings
  python3 proposals/infra/inspect/verify_findings.py --audit    # + who granted/changed the bindings (Admin Activity log)
  python3 proposals/infra/inspect/verify_findings.py --help

For each finding it prints the facts behind the acceptance criteria in IMPLEMENTATION-PLAN.md section 26:
  Token Creator findings: principal kind (Google-managed service agent vs project service account vs other), its
  classification and home project, EVERY project-level role it holds compared with the Firebase Admin SDK baseline,
  conditions, disabled state, user-managed keys (count and age only), who can act as it (by capability, account and
  project level), whether it appears in another Darts project, and what Token Creator lets it reach here.
  Privileged-users finding: each user as a label (U1, U2), whether it is the gcloud account running this, its domain
  type, its privileged and other roles here, conditions, and whether it also holds roles in STG/SEC.
  --audit: SetIamPolicy events from the last 400 days that touched these principals or privileged roles, with actors
  and members shown only as labels (you / U1 / U2 / '<ENV> Admin SDK' / kind).
Each criterion prints MET, NOT MET or OWNER (needs your own check). The tool NEVER accepts a finding and changes
nothing. Output is masked (no e-mail addresses, key ids or tokens). Exit 0 data complete, 2 inventory incomplete or
gcloud failed. Nothing here reads production user data.
"""
import argparse, contextlib, io, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL, review_findings as RF

# The four findings reported in revision 9. Any other finding present now is shown too (marked NEW).
FINDINGS = {"4e536c0332cf": "stg", "c9c55a8da437": "sec", "9ab5540199f4": "prod", "4863c61ea10d": "prod"}
ENV = {"stg": "STG", "sec": "SEC", "prod": "LIVE"}
PID = {"stg": D.PROJECTS["stg"][0], "sec": D.PROJECTS["sec"][0], "prod": D.PROD[0]}
TC = "roles/iam.serviceAccountTokenCreator"
# What Firebase grants its Admin SDK account at project level. Anything else is NOT the baseline and needs a reason.
ADMIN_SDK_BASELINE = {"roles/firebase.sdkAdminServiceAgent", TC}

def roles_of(P, member):
    return sorted({b["role"] + (" (conditional)" if b.get("condition") else "") for b in (P.get("iam") or {}).get("bindings", [])
                   if member in b.get("members", [])})

def days_since(ts, now):
    from datetime import datetime
    try: return (now - datetime.fromisoformat(ts.replace("Z", "+00:00"))).days
    except Exception: return None

def crit(lines, state, text): lines.append("  [%s] %s" % (state, text)); return state

def token_finding(key, fid, det, snap, now):
    P = snap["projects"][key]; lines = []
    scope, role, member, cond = det
    kind = D.kind_of(member)
    lines.append("  principal kind: %s" % kind)
    states = []
    if not member.startswith("serviceAccount:"):
        states.append(crit(lines, "NOT MET", "principal is a service account (it is a %s)" % kind)); return lines, states
    email = member.split(":", 1)[1]
    cls, home_by_name = RF.classify_sa(email)
    home, res = RF.who_can_act_as(snap, email)
    home = home or home_by_name
    lines.append("  classification: %s; home project: %s" % (cls, ENV.get(home, "non-Darts project" if home == "other" else "UNKNOWN")))
    states.append(crit(lines, "MET" if kind != "google-managed service agent" else "NOT MET",
                       "not a Google-managed service agent (those are excluded by the gate; one here would be a gate error)"))
    states.append(crit(lines, "MET" if cls.startswith("Firebase Admin SDK") and home == key else "NOT MET",
                       "it is the Firebase Admin SDK account of THIS project (%s)" % ENV[key]))
    rl = roles_of(P, member)
    extra = [r for r in rl if r not in ADMIN_SDK_BASELINE]
    lines.append("  project-level roles here: %s" % ", ".join(rl))
    states.append(crit(lines, "MET" if not extra else "NOT MET", "project roles are only the Admin SDK baseline (%s)%s" % (
        ", ".join(sorted(ADMIN_SDK_BASELINE)), ("; extra: " + ", ".join(extra)) if extra else "")))
    states.append(crit(lines, "MET" if cond is None else "NOT MET", "the Token Creator binding is unconditional (a condition is not evaluated)"))
    acct = (snap["projects"].get(home) or {}).get("sas", {}).get(email) if home in snap["projects"] else None
    if acct is None:
        states.append(crit(lines, "NOT MET", "account facts readable (account is not in the Darts inventories)"))
    else:
        keys = acct.get("keys")
        if keys is None: states.append(crit(lines, "NOT MET", "user-managed keys readable"))
        else:
            ages = sorted(d for d in (days_since(k.get("created") or "", now) for k in keys) if d is not None)
            lines.append("  account: disabled=%s; user-managed keys: %d%s" % (acct.get("disabled"), len(keys),
                         (" (ages in days: %s)" % ", ".join(map(str, ages))) if ages else ""))
            states.append(crit(lines, "MET" if not keys else "OWNER",
                               "no user-managed keys" if not keys else "every key is accounted for: you know where each is stored, it is in no CI secret and no other environment"))
        lines += ["  can act as it - " + x for x in RF.fmt_levels(res)]
        clean = res is not None and not res["foreign"] and not res["unknown"] and not res["conditional"]
        states.append(crit(lines, "MET" if clean else "NOT MET", "nobody from another project, no UNKNOWN-effect role and no conditional binding can act as it"))
    pr = RF.presence(snap, member, key)
    lines.append("  roles in other Darts projects: " + ("; ".join(pr) if pr else "none found"))
    states.append(crit(lines, "MET" if not pr else "NOT MET", "it holds no role in another Darts project (no cross-environment path)"))
    sas = sorted((P.get("sas") or {}))
    gh = [e for e in sas if e.startswith("github-")]
    lines.append("  reach of Token Creator on this project: tokens for all %d service accounts here (%d other; github-* accounts: %s)%s" % (
        len(sas), len(sas) - len(gh) - (1 if email in sas else 0), ", ".join(gh) or "none yet",
        "; LIVE: the Admin SDK role also means full access to production Firebase data" if key == "prod" else
        "; the github-* accounts this plan creates here would be reachable too"))
    states.append(crit(lines, "OWNER", "the account matches Firebase console > Project settings > Service accounts for %s, and you want Firebase's default grant kept" % ENV[key]))
    return lines, states

def users_finding(key, fid, det, snap, me, labels):
    P = snap["projects"][key]; lines, states = [], []
    users = det[2]
    lines.append("  privileged users: %d" % len(users))
    for m in users:
        email = m.split(":", 1)[1]; dom = email.rsplit("@", 1)[-1].lower()
        rl = roles_of(P, m)
        priv = [r for r in rl if r.split(" ")[0] in D.PRIV_ROLES]
        pr = RF.presence(snap, m, key)
        lines.append("  %s: you (gcloud account): %s; domain: %s; privileged roles: %s; other roles: %s; in STG/SEC: %s" % (
            labels[m], "UNKNOWN" if not me else ("YES" if email.lower() == me.lower() else "no"),
            "consumer Google (gmail.com)" if dom in ("gmail.com", "googlemail.com") else "other domain",
            ", ".join(priv), ", ".join(r for r in rl if r not in priv) or "none", "; ".join(pr) if pr else "none"))
    states.append(crit(lines, "MET" if len(users) == 2 else "NOT MET", "exactly the two users reported in revision 9"))
    conds = any("(conditional)" in r for m in users for r in roles_of(P, m))
    states.append(crit(lines, "MET" if not conds else "NOT MET", "no conditional privileged binding"))
    mine = None if not me else any(m.split(":", 1)[1].lower() == me.lower() for m in users)
    states.append(crit(lines, {None: "OWNER", True: "MET", False: "NOT MET"}[mine], "one of them is the account running this check"))
    states.append(crit(lines, "OWNER", "you recognise the other user (your own second account or a named person you trust) and its role is still needed"))
    states.append(crit(lines, "OWNER", "both accounts have 2-Step Verification on (myaccount.google.com > Security, for each)"))
    states.append(crit(lines, "OWNER", "--audit shows no grant of a privileged role by an actor you do not recognise"))
    return lines, states

def audit(g, snap, labels):
    """Admin Activity SetIamPolicy events (400 days), members and actors as labels only."""
    out = ["", "=== Admin Activity log: SetIamPolicy, last 400 days (read-only) ==="]
    flt = 'protoPayload.methodName="SetIamPolicy" AND protoPayload.serviceName="cloudresourcemanager.googleapis.com"'
    complete = True
    for key in ("stg", "sec", "prod"):
        code, txt, err = g.runner(["logging", "read", flt, "--project", PID[key], "--freshness=400d", "--limit=500", "--format=json"])
        try: ev = json.loads(txt or "[]") if code == 0 else None
        except ValueError: ev = None
        if not isinstance(ev, list):
            out.append("%s: UNKNOWN (log not readable: exit %d)" % (ENV[key], code)); complete = False; continue
        rows = []
        for e in ev:
            pp = (e or {}).get("protoPayload") or {}
            actor = labels.get("user:" + ((pp.get("authenticationInfo") or {}).get("principalEmail") or ""), None)
            if actor is None:
                a = (pp.get("authenticationInfo") or {}).get("principalEmail") or ""
                actor = labels.get("serviceAccount:" + a) or ("a Google-managed service agent" if D.GOOGLE_AGENT.match("serviceAccount:" + a)
                        else "a service account" if a.endswith("gserviceaccount.com") else "another user" if "@" in a else "unknown actor")
            for d in ((pp.get("serviceData") or {}).get("policyDelta") or {}).get("bindingDeltas") or []:
                r, m = d.get("role", ""), d.get("member", "")
                if r in D.PRIV_ROLES or m in labels:
                    rows.append("  %s  %-28s %-6s %s -> %s" % ((e.get("timestamp") or "")[:10], actor, d.get("action", "?"), r,
                                labels.get(m) or D.kind_of(m)))
        out.append("%s: %d SetIamPolicy events, %d relevant%s" % (ENV[key], len(ev), len(rows), " (limit reached; older events not shown)" if len(ev) >= 500 else ""))
        out += rows
    out.append("Grants older than 400 days are not in the log: their origin stays UNKNOWN (Firebase creates the Admin SDK grant when the project is set up).")
    return out, complete

def run(g, me=None, with_audit=False, now=None):
    from datetime import datetime, timezone
    now = now or datetime.now(timezone.utc)
    rep = D.Report()
    with contextlib.redirect_stdout(io.StringIO()): snap = D.snapshot(g, rep)
    miss = RF.completeness(snap) + ["inventory check %s: %s" % (l, w) for l, w, _d, req in rep.rows if req and l in ("UNVERIFIED", "FAIL")]
    lines = []
    if miss: lines += ["INVENTORY INCOMPLETE - criteria depending on it are NOT MET:"] + ["  - " + m for m in sorted(set(miss))]
    labels, found = {}, []
    for key in ("stg", "sec", "prod"):
        for _c, fid, _w, det in D.finding_details(key, PID[key], snap["projects"].get(key) or {}):
            found.append((key, fid, det))
            if det and det[1] == "privileged":
                for i, m in enumerate(det[2], 1): labels[m] = "U%d" % i
            elif det and isinstance(det[2], str) and det[2].startswith("serviceAccount:"):
                labels[det[2]] = "%s %s" % (ENV[key], "Admin SDK" if "firebase-adminsdk-" in det[2] else "Token Creator principal")
    if me:
        m = "user:" + me; labels[m] = (labels[m] + " (you)") if m in labels else "you"
    verdicts = {}
    for key, fid, det in found:
        lines += ["", "Finding %s  %s (%s)%s" % (fid, ENV[key], PID[key], "" if fid in FINDINGS else "  NEW (not reported in revision 9)")]
        if det is None: lines.append("  detail UNKNOWN"); verdicts[(key, fid)] = "INCOMPLETE"; continue
        body, states = (users_finding(key, fid, det, snap, me, labels) if det[1] == "privileged"
                        else token_finding(key, fid, det, snap, now))
        lines += body
        verdicts[(key, fid)] = ("NOT ELIGIBLE (a data criterion is NOT MET)" if "NOT MET" in states or miss else
                                "data criteria MET; eligible for YOUR decision after the OWNER items")
        lines.append("  => " + verdicts[(key, fid)])
    for fid, key in FINDINGS.items():
        if not any(f == fid for _k, f, _d in found):
            verdicts[(key, fid)] = "NOT FOUND now (binding changed -> new id, or inventory incomplete; re-run owner_checks.sh)"
    audit_ok = True
    if with_audit:
        a, audit_ok = audit(g, snap, labels); lines += a
    lines += ["", "SUMMARY"] + ["  %s %s: %s" % (fid, ENV[key], v) for (key, fid), v in verdicts.items()]
    lines += ["Nothing was accepted or changed. To accept, follow IMPLEMENTATION-PLAN.md section 26 (ACCEPT_BINDINGS)."]
    code = 2 if (miss or not audit_ok) else 0
    lines.append("DATA: %s" % ("complete" if code == 0 else "INCOMPLETE (exit 2)"))
    return CL.sanitize("\n".join(lines)), code

def main(argv=None, g=None, me=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="Read-only. Full description: the module documentation.")
    ap.add_argument("--audit", action="store_true", help="also read SetIamPolicy events (Admin Activity audit log, 400 days)")
    a = ap.parse_args(argv)
    if g is None:
        def real(args):
            p = subprocess.run(["gcloud"] + args, capture_output=True, text=True, timeout=180)
            return p.returncode, p.stdout, p.stderr
        g = D.Gcloud(real)
        try: me = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True, timeout=60).stdout.strip() or None
        except (OSError, subprocess.SubprocessError): print("DATA: INCOMPLETE (gcloud could not be run)"); return 2
    try: text, code = run(g, me, a.audit)
    except (OSError, subprocess.SubprocessError) as e: print("DATA: INCOMPLETE (gcloud could not be run: %s)" % e.__class__.__name__); return 2
    print(text); return code

if __name__ == "__main__":
    sys.exit(main())
