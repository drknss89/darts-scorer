#!/usr/bin/env python3
"""Owner-only, READ-ONLY review aid for the blocking cross-environment findings printed by `darts_infra.py inspect`
(revision 8). It never accepts, removes or changes anything, and it never decides for the owner.

  python3 proposals/infra/inspect/review_findings.py                         # sanitized: safe to paste
  python3 proposals/infra/inspect/review_findings.py --id 4e536c0332cf ...   # only these findings
  python3 proposals/infra/inspect/review_findings.py --private-identities    # ALSO shows e-mail addresses on an
                                                                             # interactive terminal only; never paste
Reads only IAM metadata of the three Darts projects (the same reads as `inspect`) plus `gcloud config get-value
account`. No user data, no database, no credentials.

Revision 8:
  * INCOMPLETE INVENTORY IS NEVER "NONE": every fact that depends on an unreadable policy, list or role is printed
    as UNKNOWN; the exit status is 2 when any required inventory part is missing (the review is then incomplete).
  * WHO CAN ACT AS AN ACCOUNT is derived per binding from what the role allows, not from membership:
      token     getAccessToken / signBlob / signJwt / implicitDelegation / getOpenIdToken (e.g. Token Creator,
                Workload Identity User)
      actAs     attach the account to resources (e.g. Service Account User, Editor, Owner)
      iam-admin can change who may act as it (setIamPolicy: Service Account Admin, Security Admin, Owner; at project
                scope also Project IAM Admin) -> can grant itself any of the above
      keys      can create a key for it (Key Admin, Editor, Owner)
      none      known to grant none of these (Viewer, Browser, Service Account Viewer)
      UNKNOWN   any other predefined role, or a custom role whose permissions could not be read
    Custom roles are evaluated from their permissions in the inventory. Conditional bindings are counted separately
    as "conditional (condition not evaluated)".
  * BOTH LEVELS: bindings on the account itself AND project-level bindings of its home project (which apply to every
    service account of that project) are evaluated.
  * Limits (printed): direct allow policies only - group membership, deny policies' effect, organisation policies,
    principal access boundaries, condition evaluation and Google-internal service-agent grants are not computed. A
    result of "none found" means none found in these direct policies, not proven isolation.
  * Output in the default mode passes through the same masking as the owner-check log (defence in depth).
"""
import argparse, contextlib, io, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL

NAMES = {"stg": "STG", "sec": "SEC", "prod": "LIVE"}
PIDS = {D.PROJECTS["stg"][0]: "stg", D.PROJECTS["sec"][0]: "sec", D.PROD[0]: "prod"}
NUMS = {D.PROJECTS["stg"][1]: "stg", D.PROJECTS["sec"][1]: "sec", D.PROD[1]: "prod"}

CAP_PERMS = {"token": {"iam.serviceAccounts.getAccessToken", "iam.serviceAccounts.signBlob", "iam.serviceAccounts.signJwt",
                       "iam.serviceAccounts.implicitDelegation", "iam.serviceAccounts.getOpenIdToken"},
             "actAs": {"iam.serviceAccounts.actAs"},
             "iam-admin": {"iam.serviceAccounts.setIamPolicy", "resourcemanager.projects.setIamPolicy"},
             "keys": {"iam.serviceAccountKeys.create"}}
ROLE_CAPS = {  # predefined roles: capabilities over service accounts (Google's role definitions; verify if in doubt)
    "roles/owner": {"actAs", "iam-admin", "keys"}, "roles/editor": {"actAs", "keys"},
    "roles/iam.serviceAccountTokenCreator": {"token"}, "roles/iam.serviceAccountOpenIdTokenCreator": {"token"},
    "roles/iam.workloadIdentityUser": {"token"}, "roles/iam.serviceAccountUser": {"actAs"},
    "roles/iam.serviceAccountAdmin": {"iam-admin"}, "roles/iam.serviceAccountKeyAdmin": {"keys"},
    "roles/iam.securityAdmin": {"iam-admin"}, "roles/resourcemanager.projectIamAdmin": {"iam-admin"},
    "roles/viewer": set(), "roles/browser": set(), "roles/iam.serviceAccountViewer": set(), "roles/iam.roleViewer": set(),
    "roles/firebasehosting.admin": set(), "roles/firebasehosting.viewer": set(),
}
PROJECT_ONLY = {"roles/resourcemanager.projectIamAdmin"}   # only meaningful at project scope
# Revision 11: predefined roles outside ROLE_CAPS are evaluated from Google's own role metadata
# (`gcloud iam roles describe ROLE`, includedPermissions). Unreadable metadata keeps the effect UNKNOWN.
PREDEF = {}

def load_role_metadata(g, snap):
    """Read includedPermissions of every predefined role bound anywhere in the inventory that ROLE_CAPS does not cover.
    Returns {role: permission count or None (unreadable)}."""
    PREDEF.clear(); roles = set()
    for P in snap["projects"].values():
        for b in (P.get("iam") or {}).get("bindings", []): roles.add(b["role"])
        for s_ in (P.get("sas") or {}).values():
            for b in ((s_ or {}).get("iam") or {}).get("bindings", []): roles.add(b["role"])
    out = {}
    for r in sorted(x for x in roles if x.startswith("roles/") and x not in ROLE_CAPS):
        if True:
            res = g.read("iam", "roles", "describe", r, kind="obj")
            perms = res.data.get("includedPermissions") if res.ok else None
            PREDEF[r] = set(perms) if isinstance(perms, list) and all(isinstance(p, str) for p in perms) else None
        out[r] = None if PREDEF[r] is None else len(PREDEF[r])
    return out

def caps_from_perms(perms, scope):
    c = {cap for cap, ps in CAP_PERMS.items() if perms & ps}
    if scope != "project" and "iam-admin" in c and "iam.serviceAccounts.setIamPolicy" not in perms: c.discard("iam-admin")
    return c

def classify_sa(email):
    m = re.match(r"^firebase-adminsdk-[a-z0-9]+@([a-z0-9-]+)\.iam\.gserviceaccount\.com$", email)
    if m: return "Firebase Admin SDK service account (created by Firebase for the Admin SDK)", PIDS.get(m.group(1), "other")
    m = re.match(r"^([a-z0-9-]+)@appspot\.gserviceaccount\.com$", email)
    if m: return "App Engine default service account", PIDS.get(m.group(1), "other")
    m = re.match(r"^(\d+)-compute@developer\.gserviceaccount\.com$", email)
    if m: return "Compute Engine default service account", NUMS.get(m.group(1), "other")
    if D.GOOGLE_AGENT.match("serviceAccount:" + email):
        n = re.search(r"(\d{6,})", email); return "Google-managed service agent", NUMS.get(n.group(1), "other") if n else None
    m = re.match(r"^[a-z0-9-]+@([a-z0-9-]+)\.iam\.gserviceaccount\.com$", email)
    if m: return "user-created service account", PIDS.get(m.group(1), "other")
    return "service account of an unrecognized form", None

def role_caps(role, P, scope):
    """set of capabilities, or None = UNKNOWN."""
    if role in ROLE_CAPS:
        c = set(ROLE_CAPS[role])
        if scope != "project" and role in PROJECT_ONLY: c = set()
        return c
    if role.startswith("roles/") and PREDEF.get(role) is not None:     # predefined, from Google's metadata (revision 11)
        return caps_from_perms(PREDEF[role], scope)
    if "/roles/" in role:                      # custom role: evaluate from its permissions if the inventory has them
        d = (P.get("roles") or {}).get(role.rsplit("/", 1)[1]) if role.startswith("projects/") else None
        if not d or "_status" in d or "includedPermissions" not in d: return None
        perms = set(d["includedPermissions"])
        return caps_from_perms(perms, "project" if scope == "project" else "account")
    return None

def member_home(m):
    if m.startswith("serviceAccount:"): return classify_sa(m.split(":", 1)[1])[1]
    if m.startswith("principal"):
        n = re.search(r"/projects/(\d+)/", m); return NUMS.get(n.group(1), "other") if n else None
    return None

def completeness(snap):
    """Missing required inventory parts (each makes dependent facts UNKNOWN)."""
    miss = []
    for k, P in snap["projects"].items():
        for part in ("iam", "sas", "roles"):
            if part not in P: miss.append("%s %s" % (NAMES[k], part))
        if P.get("status", {}).get("malformed"): miss.append("%s inventory malformed" % NAMES[k])
        if P.get("parent") not in (None, {}): miss.append("%s has a parent (inherited policies not read)" % NAMES[k])
        for e, s_ in (P.get("sas") or {}).items():
            if s_.get("iam") is None: miss.append("%s policy of one service account" % NAMES[k])
            if s_.get("keys") is None: miss.append("%s keys of one service account" % NAMES[k])
    return miss

def who_can_act_as(snap, email):
    """(home key, summary dict) for every principal that can act as `email` via its own policy or its home project."""
    home = None; acct = None
    for k, P in snap["projects"].items():
        if email in (P.get("sas") or {}): home, acct = k, P["sas"][email]
    if home is None: return None, None
    P = snap["projects"][home]
    res = {"levels": {}, "unknown": [], "conditional": 0, "foreign": 0}
    def add(level, bindings, scope):
        # revision 12: count DISTINCT principals per capability (one user holding Owner and Admin is one user);
        # the number of bindings is shown separately when it differs.
        caps_count, who, nb = {}, {}, {}
        for b in bindings:
            caps = role_caps(b["role"], P, scope)
            for m in b.get("members", []):
                if m == "serviceAccount:" + email: continue
                if D.kind_of(m) == "google-managed service agent": caps_count["google agent"] = caps_count.get("google agent", 0) + 1; continue
                if caps is None: res["unknown"].append(b["role"]); continue
                if not caps: continue
                if b.get("condition"): res["conditional"] += 1
                h = member_home(m)
                if h and h != home: res["foreign"] += 1
                for c in caps:
                    k = "%s %s" % (c, D.kind_of(m)); who.setdefault(k, set()).add(m.lower()); nb[k] = nb.get(k, 0) + 1
        for k, ms in who.items(): caps_count[k + ("" if nb[k] == len(ms) else " (%d bindings)" % nb[k])] = len(ms)
        res["levels"][level] = caps_count
    if acct.get("iam") is None: res["levels"]["account policy"] = None
    else: add("account policy", acct["iam"].get("bindings", []), "account")
    if P.get("iam") is None: res["levels"]["project policy (applies to all accounts)"] = None
    else: add("project policy (applies to all accounts)", P["iam"].get("bindings", []), "project")
    return home, res

def fmt_levels(res):
    out = []
    for lvl, d in res["levels"].items():
        if d is None: out.append("%s: UNKNOWN (unreadable)" % lvl)
        else: out.append("%s: %s" % (lvl, ", ".join("%d %s" % (n, k) for k, n in sorted(d.items())) or "none found"))
    if res["unknown"]: out.append("bindings with UNKNOWN effect: %d (roles: %s)" % (len(res["unknown"]), ", ".join(sorted(set(res["unknown"])))))
    out.append("conditional (condition not evaluated): %d; principals from other projects: %d" % (res["conditional"], res["foreign"]))
    return out

def presence(snap, member, exclude_key):
    out = []
    for k, P in snap["projects"].items():
        if k == exclude_key: continue
        if "iam" not in P: out.append("%s: UNKNOWN (policy unreadable)" % NAMES[k]); continue
        roles = sorted({b["role"] for b in P["iam"].get("bindings", []) if member in b.get("members", [])})
        if roles: out.append("%s: %s" % (NAMES[k], ", ".join(roles)))
    return out

QUESTIONS_SA = [
    "Is this the account you expect (e.g. the Firebase Admin SDK account of THIS project) and do you still use it?",
    "If it has user-managed keys: where are those key files, and could any of them be used from another environment?",
    "Review everyone who can act as it (both levels above): each can, through this finding, act as every service account "
    "of the project - including the github-* accounts this plan would create there.",
    "Is the project-level Token Creator role needed? Removing it is a separate decision; this review changes nothing.",
]
QUESTIONS_USERS = [
    "Do you recognise every listed user, and is each one supposed to hold that role on this project?",
    "If one is not you: who is it, since when, and is that access still needed? (Audit-log command: IMPLEMENTATION-PLAN.md section 22.)",
    "Removing access is a separate decision; this review changes nothing.",
]
LIMITS = ("Limits: direct allow policies only. Group membership, the effect of deny policies, organisation policies, principal "
          "access boundaries, IAM conditions and Google-internal service-agent grants are not computed. 'none found' means none "
          "found in these policies, not proven isolation. Interactive-terminal checks do not prevent screen recording, "
          "terminal scrollback or session logging.")

def review(g, ids=None, private=False, me=None):
    rep = D.Report()
    with contextlib.redirect_stdout(io.StringIO()): snap = D.snapshot(g, rep)
    meta = load_role_metadata(g, snap)
    miss = completeness(snap)
    # revision 9: every required inventory check that did not PASS (UNVERIFIED deny listing, unreadable parts, FAIL) makes
    # the review incomplete; nothing unreadable is silently treated as "none".
    miss += ["inventory check %s: %s" % (lvl, what) for lvl, what, _d, req in rep.rows if req and lvl in ("UNVERIFIED", "FAIL")]
    lines, seen = [], set()
    if miss: lines += ["INVENTORY INCOMPLETE - dependent facts are UNKNOWN and this review is not complete:"] + ["  - " + m for m in sorted(set(miss))]
    if meta: lines.append("Role metadata read from Google (revision 11): " + "; ".join("%s %s" % (r, "UNREADABLE -> effect UNKNOWN" if n is None else "%d permissions" % n) for r, n in meta.items()))
    for key, P in snap["projects"].items():
        pid = (D.PROJECTS.get(key) or D.PROD)[0]
        for cat, fid, why, det in D.finding_details(key, pid, P):
            if ids and fid not in ids: continue
            seen.add(fid)
            lines += ["", "Finding %s  [%s]  %s (%s)" % (fid, cat, NAMES[key], pid), "  what: " + why]
            if det is None: lines.append("  detail: UNKNOWN (re-run inspect)"); continue
            scope, role, member, cond = det
            caps = role_caps(role, P, "project" if scope == "project" else "account") if role != "privileged" else None
            lines.append("  binding: %s on %s; condition: %s; effect over service accounts: %s" % (
                role, "the project" if scope == "project" else "a service account of this project",
                "none" if not cond else "present (not evaluated)",
                "n/a" if role == "privileged" else ("UNKNOWN" if caps is None else (", ".join(sorted(caps)) or "none known"))))
            if isinstance(member, list):        # privileged users
                for i, m in enumerate(member, 1):
                    email = m.split(":", 1)[1]
                    rl = sorted({b["role"] + (" (conditional)" if b.get("condition") else "") for b in P["iam"].get("bindings", [])
                                 if m in b.get("members", []) and b["role"] in D.PRIV_ROLES})
                    dom = email.rsplit("@", 1)[-1].lower()
                    lines.append("  user #%d: you (gcloud account): %s; roles: %s; domain: %s%s" % (
                        i, "UNKNOWN" if not me else ("YES" if email.lower() == me.lower() else "no"), ", ".join(rl),
                        "consumer Google (gmail.com)" if dom in ("gmail.com", "googlemail.com") else "other domain",
                        ("; identity: " + email) if private else ""))
                lines += ["  review:"] + ["    - " + q for q in QUESTIONS_USERS]
                continue
            kind = D.kind_of(member); lines.append("  principal type: " + kind + ((" (" + member.split(":", 1)[1] + ")") if private else ""))
            if member.startswith("serviceAccount:"):
                email = member.split(":", 1)[1]
                cls, home_by_name = classify_sa(email)
                lines.append("  classification: " + cls)
                home, res = who_can_act_as(snap, email)
                h = home or home_by_name
                lines.append("  home project: %s; cross-environment (home differs from this project): %s" % (
                    NAMES.get(h, "non-Darts project" if h == "other" else "UNKNOWN"), "UNKNOWN" if h is None else ("NO" if h == key else "YES")))
                if res is None:
                    lines.append("  account facts: not in the three Darts inventories -> external or unreadable; treat as cross-environment, UNKNOWN who controls it")
                else:
                    acct = snap["projects"][home]["sas"][email]
                    lines.append("  account (%s): disabled=%s; user-managed keys=%s" % (NAMES[home], acct.get("disabled"),
                                 "UNKNOWN" if acct.get("keys") is None else len(acct["keys"])))
                    lines += ["  can act as it - " + x for x in fmt_levels(res)]
            pr = presence(snap, member, key)
            lines.append("  roles in other Darts projects: " + ("; ".join(pr) if pr else "none found"))
            lines += ["  review:"] + ["    - " + q for q in (QUESTIONS_SA if member.startswith("serviceAccount:") else
                                                         ["Who controls this principal, and can it reach another environment?"])]
    missing = sorted(set(ids or []) - seen)
    if missing: lines += ["", "Not found now (binding changed, id wrong, or inventory incomplete): " + ", ".join(missing)]
    lines += ["", LIMITS, "", "Nothing was accepted or changed. Accept a finding only after answering its questions, by passing its id",
              "to inspect/plan (--accept-binding) or owner_checks.sh (ACCEPT_BINDINGS)."]
    code = 2 if miss else (1 if missing else 0)
    lines.append("REVIEW DATA: %s" % {0: "complete for the listed findings", 1: "some requested ids not found", 2: "INCOMPLETE (exit 2)"}[code])
    return "\n".join(lines), code

def main(argv=None, g=None, isatty=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--id", action="append", default=[]); ap.add_argument("--private-identities", action="store_true")
    a = ap.parse_args(argv)
    for i in a.id:
        if not re.fullmatch(r"[0-9a-f]{12}", i): ap.error("ids are 12 hex characters")
    tty = sys.stdout.isatty() if isatty is None else isatty
    if a.private_identities and not tty:
        print("STOP: --private-identities prints e-mail addresses and only runs on an interactive terminal (not into a file or pipe)."); return 2
    me = None
    if g is None:
        try: me = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True, timeout=60).stdout.strip() or None
        except (OSError, subprocess.SubprocessError): me = None
    else: me = os.environ.get("REVIEW_TEST_ACCOUNT")
    text, code = review(g or D.Gcloud(), set(a.id) or None, a.private_identities, me)
    if a.private_identities:
        print("PRIVATE OUTPUT: contains e-mail addresses. Do not paste, screenshot or save it. This check cannot stop screen\n"
              "recording, terminal scrollback or session logging; clear the screen afterwards (clear && printf '\\033[3J').")
        print(text)
    else:
        print(CL.sanitize(text))
    return code

if __name__ == "__main__":
    sys.exit(main())
