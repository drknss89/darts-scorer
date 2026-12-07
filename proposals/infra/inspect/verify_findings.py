#!/usr/bin/env python3
"""Owner-only, READ-ONLY verification of the blocking IAM findings (revision 11 proposal). Safe to paste.

  python3 proposals/infra/inspect/verify_findings.py --audit    # recommended: provenance and history need --audit
  python3 proposals/infra/inspect/verify_findings.py            # without the audit log (provenance criteria NOT MET)
  python3 proposals/infra/inspect/verify_findings.py --help

For each finding it prints the facts behind the acceptance criteria in IMPLEMENTATION-PLAN.md sections 26-27:
  Token Creator findings: principal kind (Google-managed service agent vs project service account vs other), its
  classification and home project, every project-level role compared with the Firebase-provisioned set AND who granted
  each role (audit log), conditions, user-managed keys (count/age), workloads that run as it (Cloud Run, Cloud
  Functions; only where those APIs are already enabled), who can act as it (by capability, using Google's role
  metadata for roles not in the built-in table), whether it appears in another Darts project, and which service
  accounts its Token Creator role reaches (escalation targets: this plan's github-* accounts and any other privileged one).
  Privileged-users finding: each user as a label (U1, U2), whether it is the gcloud account running this, its domain
  type, roles here (incl. Admin/Writer), conditions, roles in STG/SEC, and whether the audit history explains its
  current privileged roles.
  --audit: every SetIamPolicy event of the last 400 days in the Admin Activity log (any service), oldest first, with
  actors and members only as labels, and a reconciliation of the logged history against the current policy.
Each criterion prints MET, NOT MET or OWNER (needs your own check). The tool NEVER accepts a finding and changes
nothing. Output is masked (no e-mail addresses, key ids or tokens). Exit 0 data complete, 2 inventory, role metadata,
workload listing or audit log incomplete, or gcloud failed. Nothing here reads production user data.
"""
import argparse, contextlib, io, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL, review_findings as RF

# The four findings reported in revision 9. Any other finding present now is shown too (marked NEW).
FINDINGS = {"4e536c0332cf": "stg", "c9c55a8da437": "sec", "9ab5540199f4": "prod", "4863c61ea10d": "prod"}
ENV = {"stg": "STG", "sec": "SEC", "prod": "LIVE"}
PID = {"stg": D.PROJECTS["stg"][0], "sec": D.PROJECTS["sec"][0], "prod": D.PROD[0]}
TC = "roles/iam.serviceAccountTokenCreator"
# Revision 11. Google does not publish the Admin SDK account's role list; this set is what the owner's revision-10 audit
# log showed Google-managed service agents granting to it in all three projects. Membership alone is NOT enough: each
# role must ALSO be shown by the audit log as granted by a Google-managed service agent (criterion T3b).
FIREBASE_PROVISIONED = {"roles/firebase.sdkAdminServiceAgent", "roles/firebaseauth.admin", "roles/firebasedatabase.admin", TC}
AUDIT_LIMIT = 1000

def roles_of(P, member):
    return sorted({b["role"] + (" (conditional)" if b.get("condition") else "") for b in (P.get("iam") or {}).get("bindings", [])
                   if member in b.get("members", [])})

def days_since(ts, now):
    from datetime import datetime
    try: return (now - datetime.fromisoformat(ts.replace("Z", "+00:00"))).days
    except Exception: return None

def crit(lines, state, text): lines.append("  [%s] %s" % (state, text)); return state

def agent_label(email):
    m = re.search(r"@(gcp-sa-[a-z0-9-]+)\.iam\.gserviceaccount\.com$", email)
    return "Google agent " + (m.group(1) if m else "(other)")

def kind_label(member, labels):
    if member in labels: return labels[member]
    if D.GOOGLE_AGENT.match(member): return agent_label(member.split(":", 1)[1])
    k = D.kind_of(member)
    if member.startswith("serviceAccount:"):
        e = member.split(":", 1)[1]
        if e.startswith("github-"): return e.split("@")[0]
        cls, home = RF.classify_sa(e)
        return "%s (%s)" % (cls.split(" (")[0], ENV.get(home, "non-Darts" if home == "other" else "?"))
    return "another " + k

# ---------------------------------------------------------------------------------------------- audit history
TS_RX = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?(Z|[+-]\d{2}:\d{2})$")

def ts_key(ts):
    """Exact ordering key (UTC seconds, nanoseconds) from an RFC 3339 timestamp; None if not parseable.
    Revision 14: fractional seconds of different lengths compare correctly (string order did not)."""
    from datetime import datetime
    m = TS_RX.match(ts or "")
    if not m: return None
    base = datetime.fromisoformat(m.group(1) + ("+00:00" if m.group(3) == "Z" else m.group(3)))
    return (int(base.timestamp()), int((m.group(2) or "0").ljust(9, "0")))

def to_events(entries, pid, num, watch):
    """Raw log entries -> events (oldest first) with deltas, recorded policy and ownership evidence.
    Returns (events, notes, complete). An entry without a parseable timestamp makes the evidence incomplete."""
    entries = [e for e in entries if isinstance(e, dict)]
    bad = [e for e in entries if ts_key(e.get("timestamp")) is None]
    good = sorted((e for e in entries if ts_key(e.get("timestamp")) is not None), key=lambda e: ts_key(e["timestamp"]))
    own, notes = ownership_evidence(good, pid, num, watch)
    out = []
    for i, e in enumerate(good):
        pp = e.get("protoPayload") or {}
        rn = pp.get("resourceName") or ""
        out.append({"ts": e["timestamp"], "tk": ts_key(e["timestamp"]),
                    "actor": (pp.get("authenticationInfo") or {}).get("principalEmail") or "",
                    "service": pp.get("serviceName") or "?", "scope": "account" if "serviceAccounts/" in rn else "project",
                    "deltas": entry_deltas(pp), "policy": entry_policy(pp), "own": own.get(i, []),
                    "method": pp.get("methodName") or "?", "ok": _succeeded(e)})
    if bad: notes.append("%d entries without a valid timestamp (evidence incomplete)" % len(bad))
    return out, notes, not bad

def read_audit(g, labels):
    """{key: {"events": [...] oldest first, "ok": bool, "note": str, "notes": [...]}}; printed only as labels."""
    res = {}
    for key in ("stg", "sec", "prod"):
        flt = ('logName="projects/%s/logs/cloudaudit.googleapis.com%%2Factivity" AND '
               '(protoPayload.methodName:"SetIamPolicy" OR protoPayload.methodName:"SetIAMPolicy" OR '
               'protoPayload.methodName:"ProjectOwnership")' % PID[key])
        code, txt, _err = g.runner(["logging", "read", flt, "--project", PID[key], "--freshness=400d",
                                    "--limit=%d" % AUDIT_LIMIT, "--format=json"])
        try: ev = json.loads(txt or "[]") if code == 0 else None
        except ValueError: ev = None
        if not isinstance(ev, list) or not all(isinstance(e, dict) for e in ev):
            res[key] = {"events": [], "ok": False, "note": "log not readable (exit %d)" % code, "notes": []}; continue
        num = (D.PROJECTS.get(key) or D.PROD)[1]
        watch = {norm(m) for m in labels if m.startswith("user:")}
        out, notes, complete = to_events(ev, PID[key], num, watch)
        full = len(ev) >= AUDIT_LIMIT
        res[key] = {"events": out, "ok": complete and not full, "notes": notes,
                    "note": "; ".join(x for x in ("limit reached: older events missing" if full else "",
                                                  "" if complete else "entries without valid timestamps") if x)}
    return res

def norm(member):
    """Member key for matching log entries with the policy (revision 12): case-insensitive, without the 'deleted:'
    prefix and '?uid=' suffix that IAM uses for deleted principals."""
    m = (member or "").strip().lower()
    if m.startswith("deleted:"): m = m[len("deleted:"):]
    return m.split("?uid=")[0]

def entry_deltas(pp):
    """Binding deltas from either documented location of IAM AuditData (serviceData or metadata)."""
    out = []
    for holder in (pp.get("serviceData"), pp.get("metadata")):
        if isinstance(holder, dict):
            for d in ((holder.get("policyDelta") or {}).get("bindingDeltas") or []):
                if isinstance(d, dict): out.append((d.get("action", "?"), d.get("role", ""), d.get("member", "")))
    return out

def role_map(bindings):
    """{role: set(norm member)}; a role may appear in several bindings (e.g. with different conditions): union them."""
    out = {}
    for b in bindings or []:
        if isinstance(b, dict): out.setdefault(b.get("role"), set()).update(norm(m) for m in b.get("members", []))
    return out

def entry_policy(pp):
    """Full policy recorded with the entry (response, else request.policy), as {role: set(norm member)}, or None."""
    for pol in ((pp.get("response") or {}), ((pp.get("request") or {}).get("policy") or {})):
        if isinstance(pol, dict) and isinstance(pol.get("bindings"), list):
            return role_map(pol["bindings"])
    return None

# ---------------------------------------------------------------------------------------------- ownership invitations
# Revision 13/14. For projects without an organisation, Owner is granted through a console invitation that the
# invitee accepts. Google does not document the entry layout; the CIS GCP benchmark filter matches "ProjectOwnership
# OR projectOwnerInvitee". Revision 14 also reads the field the owner's real entries use: protoPayload.request.member.
# Rules (strict, fail closed):
#   invite  = method starting with InsertProjectOwnershipInvite (incl. ...ForPantheon, the console), successful, for
#             THIS project, naming exactly one user invitee (request.member and/or any key containing "invitee",
#             all agreeing). The ACTOR (who sends the invite) is never treated as the invitee.
#   accept  = method AcceptProjectOwnership, successful, for THIS project, actor = invitee (an invitee field on the
#             acceptance, if any, must agree), STRICTLY after (exact timestamp order) an unconsumed successful invite
#             for that principal with no cancellation in between; one acceptance consumes every earlier pending
#             invite of that principal (the console logs one invitation twice: ...ForPantheon and plain).
#   cancel  = an ownership method mentioning Delete/Revoke/Cancel/Reject/Decline: clears that invitee's pending
#             invites, or ALL pending invites if the invitee cannot be identified.
#   unusable invite (0 or several invitees) = no state for anyone (not attributed to the sender).
#   read-only checks (CheckInvitationRequired, Get*/List*) carry no state.
# A matched acceptance is evidence ACCEPT (Owner held from then on; an invitation alone never is). An acceptance
# without a matching invite, or any other ownership method naming a principal in its request/response (not merely as
# the actor), is "?" evidence for that principal's Owner role -> ambiguous -> NOT MET. Failed entries count for nothing.
OWN_RX = re.compile(r"ProjectOwnership", re.I)
CANCEL_RX = re.compile(r"delete|revoke|cancel|reject|decline", re.I)
NOSTATE_RX = re.compile(r"^(CheckInvitationRequired|Get|List)", re.I)

def _as_member(v): return norm(v if ":" in v else "user:" + v)

def _invitees(pp):
    """Identified invitees of an ownership entry: request.member plus every string field whose key contains 'invitee'."""
    out = set()
    req = pp.get("request")
    if isinstance(req, dict) and isinstance(req.get("member"), str): out.add(_as_member(req["member"]))
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if "invitee" in str(k).lower():
                    if isinstance(v, str): out.add(_as_member(v))
                    elif isinstance(v, list): out.update(_as_member(x) for x in v if isinstance(x, str))
                else: walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk({k: v for k, v in pp.items() if k != "authenticationInfo"})
    return out

def _this_project(entry, pid, num):
    pp = entry.get("protoPayload") or {}
    lab = ((entry.get("resource") or {}).get("labels") or {}).get("project_id")
    rn = pp.get("resourceName") or ""
    ok_rn = rn in ("projects/%s" % pid, "projects/%s" % num)
    if lab is not None and lab not in (pid, num): return False
    if rn and not ok_rn: return False
    return bool(ok_rn or lab in (pid, num))

def _succeeded(entry):
    st = (entry.get("protoPayload") or {}).get("status")
    if st in (None, {}): return entry.get("severity") not in ("ERROR", "CRITICAL", "ALERT", "EMERGENCY")
    return isinstance(st, dict) and st.get("code", 0) in (0, None)

def ownership_evidence(entries, pid, num, watch):
    """entries: raw log entries sorted by ts_key. watch: set of norm members of interest.
    Returns ({index: [(norm member, 'ACCEPT'|'?', note)]}, [notes])."""
    ev, notes, pending = {}, [], {}
    for i, e in enumerate(entries):
        pp = e.get("protoPayload") or {}
        method = pp.get("methodName") or ""
        if not OWN_RX.search(method) and not method.startswith("InsertProjectOwnershipInvite"): continue
        if NOSTATE_RX.search(method): continue
        actor = norm("user:" + ((pp.get("authenticationInfo") or {}).get("principalEmail") or ""))
        inv = _invitees(pp)
        body = json.dumps({k: v for k, v in pp.items() if k != "authenticationInfo"}).lower()
        named = {m for m in watch if m.split(":", 1)[1] in body}
        ts, tk = e.get("timestamp") or "", ts_key(e.get("timestamp"))
        if not _succeeded(e): notes.append("%s %s: failed (status/severity) - ignored" % (ts, method)); continue
        if not _this_project(e, pid, num): notes.append("%s %s: other or unknown project - ignored" % (ts, method)); continue
        if method.startswith("InsertProjectOwnershipInvite"):
            if len(inv) != 1: notes.append("%s %s: unusable invite (%d identifiable invitees) - no state" % (ts, method, len(inv))); continue
            pending.setdefault(next(iter(inv)), []).append((tk, ts))
        elif method.lower() == "acceptprojectownership":
            who = actor if not inv else (actor if inv == {actor} else None)
            if who is None:
                for m in ({actor} | inv) & watch: ev.setdefault(i, []).append((m, "?", "acceptance: invitee and actor disagree"))
                continue
            before = [t for t in pending.get(who, []) if t[0] < tk]
            if before:
                pending[who] = [t for t in pending[who] if t[0] >= tk]
                if who in watch: ev.setdefault(i, []).append((who, "ACCEPT", "accepted invite of %s" % max(before)[1]))
            elif who in watch: ev.setdefault(i, []).append((who, "?", "acceptance without an earlier successful invite"))
        elif CANCEL_RX.search(method):
            if len(inv) == 1: pending.pop(next(iter(inv)), None)
            else: pending.clear()
            notes.append("%s %s: invite(s) cancelled" % (ts, method))
        else:
            for m in named: ev.setdefault(i, []).append((m, "?", "unrecognised ownership method " + method))
    return ev, notes

def actor_label(a, labels):
    if not a: return "unknown actor"
    if "user:" + a in labels: return labels["user:" + a]
    if norm("user:" + a) in {norm(k): k for k in labels}: return labels[{norm(k): k for k in labels}[norm("user:" + a)]]
    if D.GOOGLE_AGENT.match("serviceAccount:" + a): return agent_label(a)
    if a.endswith("gserviceaccount.com"): return kind_label("serviceAccount:" + a, labels)
    return "another user"

# ---------------------------------------------------------------------------------------------- evidence model
def role_history(events, member, role):
    """Revision 14: separate CHANGES from OBSERVATIONS for one (member, project role).
      changes      = ADD / REMOVE policy deltas, ACCEPT (ownership acceptance) or '?' (ambiguous ownership event);
      observations = PRESENT / ABSENT from a full policy recorded with an entry (state at that moment).
    Grant provenance comes ONLY from changes: an observation never attributes a grant to the actor of the entry that
    recorded it. Observations are checked against the state the changes imply; a disagreement is a problem
    (an unlogged removal or re-grant). Entries are grouped by exact timestamp: opposite changes, or changes by
    different actors, at the same instant are a problem (order unknown). Returns
    {"state": True/False/None, "last_change": (action, ts, actor) or None, "observed": n, "problems": [...]}."""
    key, state, last, problems, observed = norm(member), None, None, [], 0
    groups = {}
    for e in events:
        if e["scope"] != "project" or not e.get("ok", True): continue
        ch = [(a, e["actor"]) for a, r, m in e["deltas"] if norm(m) == key and r == role and a in ("ADD", "REMOVE")]
        if role == "roles/owner": ch += [(a, e["actor"]) for m, a, _n in e.get("own", []) if m == key]
        ob = None if e.get("policy") is None else (key in e["policy"].get(role, set()))
        if ch or ob is not None: groups.setdefault(e["tk"], []).append((e["ts"], ch, ob))
    for tk in sorted(groups):
        items = groups[tk]; ts = items[0][0]
        ch = [c for _t, cs, _o in items for c in cs]
        obs = {o for _t, _c, o in items if o is not None}
        if any(a == "?" for a, _ in ch): problems.append("ambiguous ownership event at %s" % ts); continue
        if ch:
            signs = {a in ("ADD", "ACCEPT") for a, _ in ch}
            if len(signs) > 1: problems.append("opposite changes at the same instant %s" % ts); continue
            actors = {act for _a, act in ch}
            if len(actors) > 1: problems.append("changes by different actors at the same instant %s" % ts)
            new = signs.pop()
            if len(obs) > 1 or (obs and obs != {new}): problems.append("recorded policy contradicts the change at %s" % ts)
            state = new; last = (sorted({a for a, _ in ch})[0], ts, sorted(actors)[0])
        elif obs:
            observed += 1
            if len(obs) > 1: problems.append("contradicting policies recorded at %s" % ts); continue
            o = obs.pop()
            if state is None: state = o                       # state before any logged change (predates the window)
            elif o != state:
                problems.append("policy at %s shows %s but the last logged change %s" % (
                    ts, "PRESENT" if o else "ABSENT", ("%s %s" % (last[0], last[1])) if last else "established the opposite"))
                state = o
    return {"state": state, "last_change": last, "observed": observed, "problems": problems}

def reconcile(P, events, member):
    """Compare logged history with the current project policy for one member. Returns [(role, state, text)]."""
    cur = {b["role"] for b in (P.get("iam") or {}).get("bindings", []) if norm(member) in {norm(m) for m in b.get("members", [])}}
    logged = {r for e in events if e["scope"] == "project" for _a, r, m in e["deltas"] if norm(m) == norm(member)}
    if any(m == norm(member) for e in events for m, _a, _n in e.get("own", [])): logged.add("roles/owner")
    out = []
    for r in sorted(cur | logged):
        h = role_history(events, member, r); held = r in cur
        lc = h["last_change"]
        cite = ("last logged change %s %s" % (lc[0], lc[1])) if lc else "no logged change; %d recorded policies" % h["observed"]
        if h["problems"]: out.append((r, "MISMATCH", "; ".join(h["problems"])))
        elif h["state"] is None: out.append((r, "PREDATES" if held else "OK", ("held now; " if held else "not held; ") + "no change logged in the window"))
        elif h["state"] == held: out.append((r, "OK", ("held now; " if held else "not held now; ") + cite))
        else: out.append((r, "MISMATCH", ("held now, but " if held else "not held now, but ") + cite +
                         (" (%d later recorded policies)" % h["observed"] if h["observed"] else "")))
    return out

def provenance(events, member, role, labels=None):
    """T3b for one role: (ok, text). ok only if the LAST CHANGE is an ADD by a Google-managed service agent, the
    implied state is 'held', and no problem (contradicting observation, same-instant conflict) exists."""
    h = role_history(events, member, role); lc = h["last_change"]
    if h["problems"]: return False, "%s: %s" % (role, "; ".join(h["problems"]))
    if lc is None: return False, "%s: no grant logged (older than 400 days or log incomplete)" % role
    agent = D.GOOGLE_AGENT.match("serviceAccount:" + lc[2])
    txt = "%s: %s %s by %s; %d later recorded policies consistent" % (role, lc[0], lc[1], actor_label(lc[2], labels or {}), h["observed"])
    return (lc[0] == "ADD" and bool(agent) and h["state"] is True), txt

# ---------------------------------------------------------------------------------------------- workloads
def workloads_as(g, key, email, apis_cache):
    """Count Cloud Run services / Cloud Functions running as `email`, only where the API is already enabled.
    Returns (count or None if unknown, text)."""
    pid = PID[key]
    if pid not in apis_cache:
        code, out, _ = g.runner(["services", "list", "--enabled", "--project", pid, "--format=json"])
        try: apis_cache[pid] = {x["config"]["name"] for x in json.loads(out)} if code == 0 else None
        except (ValueError, KeyError, TypeError): apis_cache[pid] = None
    apis = apis_cache[pid]
    if apis is None: return None, "enabled-API list unreadable"
    n, parts = 0, []
    for api, args, field in (("run.googleapis.com", ["run", "services", "list", "--project", pid, "--platform=managed"], "run"),
                             ("cloudfunctions.googleapis.com", ["functions", "list", "--project", pid], "functions")):
        if api not in apis: parts.append("%s: API not enabled (none possible)" % field); continue
        code, out, _ = g.runner(args + ["--format=json"])
        try: items = json.loads(out) if code == 0 else None
        except ValueError: items = None
        if not isinstance(items, list): return None, "%s list unreadable" % field
        k = sum(1 for x in items if isinstance(x, dict) and email in json.dumps(x))
        n += k; parts.append("%s: %d of %d" % (field, k, len(items)))
    return n, "; ".join(parts)

# ---------------------------------------------------------------------------------------------- findings
def escalation_targets(P, email):
    """Service accounts in this project (except `email`) that Token Creator reaches, with their privileged project roles."""
    out = []
    for e in sorted(P.get("sas") or {}):
        if e == email: continue
        rl = sorted({b["role"] for b in (P.get("iam") or {}).get("bindings", []) if "serviceAccount:" + e in b.get("members", [])})
        priv = [r for r in rl if r in D.PRIV_ROLES or r in D.BROAD_ROLES or (RF.role_caps(r, P, "project") or set())
                or (r.startswith("projects/") and "/roles/" in r)]
        out.append((e, priv))
    return out

def token_finding(key, fid, det, snap, now, audit, g, apis_cache, labels):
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
                       "T1 not a Google-managed service agent (those are excluded by the gate; one here would be a gate error)"))
    states.append(crit(lines, "MET" if cls.startswith("Firebase Admin SDK") and home == key else "NOT MET",
                       "T2 it is the Firebase Admin SDK account of THIS project (%s)" % ENV[key]))
    rl = roles_of(P, member)
    extra = [r for r in rl if r not in FIREBASE_PROVISIONED]
    lines.append("  project-level roles here: %s" % ", ".join(rl))
    states.append(crit(lines, "MET" if not extra else "NOT MET", "T3a every project role is in the Firebase-provisioned set (%s)%s" % (
        ", ".join(sorted(FIREBASE_PROVISIONED)), ("; outside it: " + ", ".join(extra)) if extra else "")))
    if audit is None:
        states.append(crit(lines, "NOT MET", "T3b each role was granted by a Google-managed service agent (needs --audit)"))
    else:
        ev = audit[key]["events"]; prov, bad = [], False
        for r in (x.split(" ")[0] for x in rl):
            ok, txt = provenance(ev, member, r, labels); prov.append(txt); bad = bad or not ok
        lines += ["  provenance: " + p for p in prov]
        states.append(crit(lines, "NOT MET" if bad or not audit[key]["ok"] else "MET",
                           "T3b each role was last granted by a Google-managed service agent (audit log)"))
        states.append(crit(lines, "OWNER", "T3c you recognise the grant date(s) above as when Firebase or a Firebase product "
                           "(e.g. Realtime Database) was set up in %s" % ENV[key]))
    states.append(crit(lines, "MET" if cond is None else "NOT MET", "T4 the Token Creator binding is unconditional (a condition is not evaluated)"))
    acct = (snap["projects"].get(home) or {}).get("sas", {}).get(email) if home in snap["projects"] else None
    if acct is None:
        states.append(crit(lines, "NOT MET", "T5 account facts readable (account is not in the Darts inventories)"))
    else:
        keys = acct.get("keys")
        if keys is None: states.append(crit(lines, "NOT MET", "T5 user-managed keys readable"))
        else:
            ages = sorted(d for d in (days_since(k.get("created") or "", now) for k in keys) if d is not None)
            lines.append("  account: disabled=%s; user-managed keys: %d%s" % (acct.get("disabled"), len(keys),
                         (" (ages in days: %s)" % ", ".join(map(str, ages))) if ages else ""))
            states.append(crit(lines, "MET" if not keys else "OWNER",
                               "T5 no user-managed keys" if not keys else "T5 every key is accounted for: you know where each is stored, it is in no CI secret and no other environment"))
        lines += ["  can act as it - " + x for x in RF.fmt_levels(res)]
        clean = res is not None and not res["foreign"] and not res["unknown"] and not res["conditional"]
        states.append(crit(lines, "MET" if clean else "NOT MET", "T6 nobody from another project, no UNKNOWN-effect role and no conditional binding can act as it"))
    pr = RF.presence(snap, member, key)
    lines.append("  roles in other Darts projects: " + ("; ".join(pr) if pr else "none found"))
    states.append(crit(lines, "MET" if not pr else "NOT MET", "T7 it holds no role in another Darts project (no direct cross-environment path)"))
    states.append(crit(lines, "OWNER", "T8 the account matches Firebase console > Project settings > Service accounts for %s" % ENV[key]))
    tg = escalation_targets(P, email)
    planned = sorted(n for n, v in D.SAS.items() if v[0] == key)
    lines.append("  Token Creator reaches every service account here (%d): %s" % (len(tg), "; ".join(
        "%s [%s]" % (kind_label("serviceAccount:" + e, {}), ", ".join(p) or "no privileged project role") for e, p in tg) or "none"))
    if planned: lines.append("  ... and the accounts this plan would create here: %s" % ", ".join(planned))
    other_priv = [(e, p) for e, p in tg if p and not e.startswith("github-")]
    states.append(crit(lines, "MET" if not other_priv else "NOT MET",
                       "T9 the only privileged accounts it reaches are this plan's github-* accounts (no escalation to another privileged account)"))
    n, txt = workloads_as(g, key, email, apis_cache)
    lines.append("  workloads running as it: " + txt)
    states.append(crit(lines, "MET" if n == 0 else "NOT MET", "T10 no Cloud Run service or Cloud Function runs as it (else its runtime can use the role)"))
    return lines, states

def users_finding(key, fid, det, snap, me, labels, audit):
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
    states.append(crit(lines, "MET" if len(users) == 2 else "NOT MET", "U-a exactly two users"))
    conds = any("(conditional)" in r for m in users for r in roles_of(P, m))
    states.append(crit(lines, "MET" if not conds else "NOT MET", "U-b no conditional privileged binding"))
    mine = None if not me else any(m.split(":", 1)[1].lower() == me.lower() for m in users)
    states.append(crit(lines, {None: "OWNER", True: "MET", False: "NOT MET"}[mine], "U-c one of them is the account running this check"))
    states.append(crit(lines, "OWNER", "U-d you recognise the other user (your own second account or a named person you trust) and its role is still needed"))
    states.append(crit(lines, "OWNER", "U-e both accounts have 2-Step Verification on (myaccount.google.com > Security, for each)"))
    if audit is None:
        states.append(crit(lines, "NOT MET", "U-g the logged history explains every current privileged role (needs --audit)"))
    else:
        bad = not audit[key]["ok"]
        for m in users:
            for r, st, txt in reconcile(P, audit[key]["events"], m):
                if r in D.PRIV_ROLES or st == "MISMATCH":
                    lines.append("  history %s %s: %s - %s" % (labels[m], r, st, txt))
                    if st == "MISMATCH": bad = True
        states.append(crit(lines, "NOT MET" if bad else "MET",
                           "U-g the logged history explains every current privileged role (no MISMATCH; PREDATES = granted before the 400-day window)"))
        states.append(crit(lines, "OWNER", "U-f every privileged grant in the history below was made by an actor you recognise"))
    return lines, states

def audit_section(audit, snap, labels):
    out = ["", "=== Admin Activity log: SetIamPolicy (any service), last 400 days, oldest first (read-only) ==="]
    for key in ("stg", "sec", "prod"):
        a = audit[key]
        if not a["ok"] and not a["events"]: out.append("%s: UNKNOWN (%s)" % (ENV[key], a["note"])); continue
        rel = []
        for e in a["events"]:
            for act, r, m in e["deltas"]:
                if r in D.PRIV_ROLES or r in FIREBASE_PROVISIONED or m in labels:
                    rel.append("  %s  %-24s %-6s %-40s -> %s  [%s, %s]" % (e["ts"][:10], actor_label(e["actor"], labels), act, r,
                               kind_label(m, labels), e["service"], e["scope"]))
            for m, act, note in e.get("own", []):
                rel.append("  %s  %-24s %-6s %-40s -> %s  [%s: %s]" % (e["ts"][:10], actor_label(e["actor"], labels), act, "roles/owner (invitation)",
                           kind_label(m, labels), e["method"], note))
        out.append("%s: %d events, %d relevant%s" % (ENV[key], len(a["events"]), len(rel), ("; " + a["note"]) if a["note"] else ""))
        out += rel
    out.append("Grants older than 400 days are not in the log (PREDATES). A MISMATCH means the current policy differs from the last "
               "logged change: a change not recorded as SetIamPolicy, or outside the window or limit. It is not explained away by this tool.")
    return out

# Finding ids reported to the owner before revision 11 (the rule change that made Admin/Writer privileged).
PREVIOUS_IDS = {"4863c61ea10d": "prod"}
RULE_R10_PRIV = D.PRIV_ROLES - {"roles/admin", "roles/writer"}

def id_transitions(snap, found, labels):
    """Revision 14: explain finding-id changes. The privileged-users id is a fingerprint of every (user, privileged
    role, condition) row. Recompute it under the revision-10 rule; if that reproduces the previously reported id from
    the SAME current policy, the change is the rule change (expected), not an inventory omission."""
    out = ["", "=== Id transitions (fingerprints) ==="]
    for key in ("stg", "sec", "prod"):
        P = snap["projects"].get(key) or {}
        if "iam" not in P: out.append("%s: policy unreadable - ids not verifiable" % ENV[key]); continue
        ids = [f for k, f, d in found if k == key]
        out.append("%s current ids: %s" % (ENV[key], ", ".join(ids) or "none"))
        cur = [f for k, f, d in found if k == key and d and d[1] == "privileged"]
        old = D.finding_id(PID[key], "project", "privileged-users", D.privileged_user_set(P, RULE_R10_PRIV), None)
        users_r10 = {m for b in P["iam"].get("bindings", []) if b["role"] in RULE_R10_PRIV for m in b.get("members", []) if m.startswith("user:")}
        added = sorted("%s %s" % (labels.get(m, "a user"), b["role"]) for b in P["iam"].get("bindings", [])
                       if b["role"] in D.PRIV_ROLES - RULE_R10_PRIV for m in b.get("members", []) if m.startswith("user:"))
        prev = [i for i, k in PREVIOUS_IDS.items() if k == key]
        if cur or prev:
            r10 = old if len(users_r10) > 1 else "none (fewer than 2 privileged users under that rule)"
            out.append("  privileged users: current id %s; the same policy under the revision-10 rule gives %s; rows added by the "
                       "rule change: %s" % (cur[0] if cur else "none", r10, ", ".join(added) or "none"))
            for p in prev:
                out.append("  previous id %s: %s" % (p, "EXPECTED fingerprint change (rule change only; same users, nothing missing)"
                           if r10 == p else "NOT reproduced - the users or roles themselves changed, or the inventory differs; review"))
    return out

def run(g, me=None, with_audit=False, now=None):
    from datetime import datetime, timezone
    now = now or datetime.now(timezone.utc)
    rep = D.Report()
    with contextlib.redirect_stdout(io.StringIO()): snap = D.snapshot(g, rep)
    meta = RF.load_role_metadata(g, snap)
    miss = RF.completeness(snap) + ["inventory check %s: %s" % (l, w) for l, w, _d, req in rep.rows if req and l in ("UNVERIFIED", "FAIL")]
    lines = []
    if miss: lines += ["INVENTORY INCOMPLETE - criteria depending on it are NOT MET:"] + ["  - " + m for m in sorted(set(miss))]
    if meta: lines.append("Role metadata read from Google for roles outside the built-in table: " + "; ".join(
        "%s: %s" % (r, "UNREADABLE (effect stays UNKNOWN)" if n is None else "%d permissions, capabilities over service accounts: %s" % (
            n, ", ".join(sorted(RF.caps_from_perms(RF.PREDEF[r], "project"))) or "none")) for r, n in meta.items()))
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
    audit = read_audit(g, labels) if with_audit else None
    verdicts, apis_cache, work_ok = {}, {}, True
    for key, fid, det in found:
        lines += ["", "Finding %s  %s (%s)%s" % (fid, ENV[key], PID[key], "" if fid in FINDINGS else "  NEW (not reported in revision 9)")]
        if det is None: lines.append("  detail UNKNOWN"); verdicts[(key, fid)] = "INCOMPLETE"; continue
        body, states = (users_finding(key, fid, det, snap, me, labels, audit) if det[1] == "privileged"
                        else token_finding(key, fid, det, snap, now, audit, g, apis_cache, labels))
        if any(l.startswith("  workloads running as it:") and "unreadable" in l for l in body): work_ok = False
        lines += body
        verdicts[(key, fid)] = ("NOT ELIGIBLE (a data criterion is NOT MET)" if "NOT MET" in states or miss else
                                "data criteria MET; eligible for YOUR decision after the OWNER items")
        lines.append("  => " + verdicts[(key, fid)])
    for fid, key in FINDINGS.items():
        if not any(f == fid for _k, f, _d in found):
            verdicts[(key, fid)] = "NOT FOUND now (binding changed -> new id, or inventory incomplete; re-run owner_checks.sh)"
    lines += id_transitions(snap, found, labels)
    if audit is not None: lines += audit_section(audit, snap, labels)
    lines += ["", "SUMMARY"] + ["  %s %s: %s" % (fid, ENV[key], v) for (key, fid), v in verdicts.items()]
    lines += ["Nothing was accepted or changed. To accept, follow IMPLEMENTATION-PLAN.md sections 26-27 (ACCEPT_BINDINGS)."]
    incomplete = bool(miss) or any(n is None for n in meta.values()) or not work_ok or (
        audit is not None and not all(a["ok"] for a in audit.values()))
    code = 2 if incomplete else 0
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
