#!/usr/bin/env python3
"""Owner-only, READ-ONLY review aid for the blocking cross-environment findings printed by `darts_infra.py inspect`
(revision 7). It never accepts, removes or changes anything, and it never decides for the owner.

  python3 proposals/infra/inspect/review_findings.py                         # sanitized: safe to paste
  python3 proposals/infra/inspect/review_findings.py --id 4e536c0332cf ...   # only these findings
  python3 proposals/infra/inspect/review_findings.py --private-identities    # ALSO shows e-mail addresses, on the
                                                                             # terminal only (refuses to write to a file
                                                                             # or pipe); never paste that output
Reads only IAM metadata (project and service-account IAM policies, service-account list, key metadata) of the three
Darts projects - the same reads as `inspect` - plus `gcloud config get-value account`. No user data, no database.

For every finding it reports, WITHOUT identities by default:
  * principal type and a CLASSIFICATION of service accounts by their e-mail form:
      Firebase Admin SDK account (firebase-adminsdk-*@<project>.iam), App Engine default, Compute default,
      other account of the same project, Google-managed service agent, or an account of ANOTHER project;
  * its home project (STG / SEC / LIVE / non-Darts) and whether that differs from the binding's project
    (= a cross-environment path);
  * roles the same principal holds in the OTHER Darts projects;
  * for a service account of a Darts project: disabled or not, number of user-managed keys, and who can act as it
    (counts by principal type, and whether any of them belongs to another project);
  * for the "privileged users" finding: one line per user - whether it is the account you are signed in as in
    gcloud, its roles, and whether the domain is a consumer Google domain;
  * the questions the owner must answer before accepting the id. Acceptance stays a manual, explicit owner act.
"""
import argparse, contextlib, io, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "setup"))
import darts_infra as D

NAMES = {"stg": "STG", "sec": "SEC", "prod": "LIVE"}
PIDS = {D.PROJECTS["stg"][0]: "stg", D.PROJECTS["sec"][0]: "sec", D.PROD[0]: "prod"}
NUMS = {D.PROJECTS["stg"][1]: "stg", D.PROJECTS["sec"][1]: "sec", D.PROD[1]: "prod"}

def classify_sa(email):
    """(classification, home project key or 'other' or None)."""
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

def presence(snap, member, exclude_key):
    out = []
    for k, P in snap["projects"].items():
        if k == exclude_key or "iam" not in P: continue
        roles = sorted({b["role"] for b in P["iam"].get("bindings", []) if member in b.get("members", [])})
        if roles: out.append("%s: %s" % (NAMES[k], ", ".join(roles)))
    return out

def sa_facts(snap, email):
    for k, P in snap["projects"].items():
        s_ = (P.get("sas") or {}).get(email)
        if s_ is None: continue
        imp = {}
        foreign = 0
        for b in (s_.get("iam") or {}).get("bindings", []):
            for m in b.get("members", []):
                t = D.kind_of(m); imp[t] = imp.get(t, 0) + 1
                home = None
                if m.startswith("serviceAccount:"): home = classify_sa(m.split(":", 1)[1])[1]
                elif m.startswith("principal"): nm = re.search(r"/projects/(\d+)/", m); home = NUMS.get(nm.group(1), "other") if nm else None
                if home and home != k: foreign += 1
        return {"found_in": NAMES[k], "disabled": s_.get("disabled"), "keys": None if s_.get("keys") is None else len(s_["keys"]),
                "act_as": imp, "act_as_from_other_projects": foreign}
    return None

QUESTIONS_SA = [
    "Is this the account you expect (e.g. the Firebase Admin SDK account of THIS project) and do you still use it?",
    "If it has user-managed keys: where are those key files, and could any of them be used from another environment?",
    "Who can act as it? Every principal listed under 'can act as it' can, through this binding, act as every service "
    "account of the project - including the github-* accounts this plan would create there.",
    "Is the project-level Token Creator role needed? (The Firebase Admin SDK uses it to sign custom tokens.) Removing "
    "it is a separate decision; this review changes nothing.",
]
QUESTIONS_USERS = [
    "Do you recognise every listed user, and is each one supposed to hold that role on LIVE?",
    "If one is not you: who is it, since when, and is that access still needed? (Audit log command in IMPLEMENTATION-PLAN.md section 22.)",
    "Removing access is a separate decision; this review changes nothing.",
]

def review(g, ids=None, private=False, me=None):
    rep = D.Report()
    with contextlib.redirect_stdout(io.StringIO()): snap = D.snapshot(g, rep)
    lines, seen = [], set()
    for key, P in snap["projects"].items():
        pid = (D.PROJECTS.get(key) or D.PROD)[0]
        for cat, fid, why, det in D.finding_details(key, pid, P):
            if ids and fid not in ids: continue
            seen.add(fid)
            lines += ["", "Finding %s  [%s]  %s (%s)" % (fid, cat, NAMES[key], pid), "  what: " + why]
            if det is None: lines.append("  detail: unavailable (re-run inspect)"); continue
            scope, role, member, cond = det
            lines.append("  binding: %s on %s; condition: %s" % (role, "the project" if scope == "project" else "a service account of this project",
                                                                 "none" if not cond else "present (not evaluated)"))
            if isinstance(member, list):        # privileged users
                for i, m in enumerate(member, 1):
                    email = m.split(":", 1)[1]
                    roles = sorted({b["role"] for b in P["iam"].get("bindings", []) if m in b.get("members", []) and b["role"] in D.PRIV_ROLES})
                    dom = email.rsplit("@", 1)[-1].lower()
                    lines.append("  user #%d: you (gcloud account): %s; roles: %s; domain: %s%s" % (
                        i, "YES" if me and email.lower() == me.lower() else "no", ", ".join(roles),
                        "consumer Google (gmail.com)" if dom in ("gmail.com", "googlemail.com") else "other domain",
                        ("; identity: " + email) if private else ""))
                lines += ["  review:"] + ["    - " + q for q in QUESTIONS_USERS]
                continue
            kind = D.kind_of(member); lines.append("  principal type: " + kind + ((" (" + member.split(":", 1)[1] + ")") if private else ""))
            if member.startswith("serviceAccount:"):
                email = member.split(":", 1)[1]
                cls, home = classify_sa(email)
                lines.append("  classification: " + cls)
                lines.append("  home project: %s; cross-environment (home differs from this project): %s" % (
                    NAMES.get(home, "non-Darts project" if home == "other" else "unknown"), "NO" if home == key else "YES"))
                f = sa_facts(snap, email)
                if f:
                    lines.append("  account facts (%s): disabled=%s; user-managed keys=%s; can act as it: %s; of which from other projects: %d" % (
                        f["found_in"], f["disabled"], "unreadable" if f["keys"] is None else f["keys"],
                        ", ".join("%d %s" % (n, t) for t, n in sorted(f["act_as"].items())) or "nobody listed", f["act_as_from_other_projects"]))
                else: lines.append("  account facts: not in the three Darts projects' inventories (external account) -> treat as cross-environment")
            pr = presence(snap, member, key)
            lines.append("  also holds roles in other Darts projects: " + ("; ".join(pr) if pr else "none"))
            lines += ["  review:"] + ["    - " + q for q in (QUESTIONS_SA if member.startswith("serviceAccount:") else
                                                         ["Who controls this principal, and can it reach another environment?"])]
    missing = sorted(set(ids or []) - seen)
    if missing: lines += ["", "Not found now (the binding changed or the id is wrong): " + ", ".join(missing)]
    lines += ["", "Nothing was accepted or changed. Accept a finding only after answering its questions, by passing its id",
              "to inspect/plan (--accept-binding) or owner_checks.sh (ACCEPT_BINDINGS)."]
    return "\n".join(lines), (1 if missing else 0)

def main(argv=None, g=None, isatty=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--id", action="append", default=[]); ap.add_argument("--private-identities", action="store_true")
    a = ap.parse_args(argv)
    for i in a.id:
        if not re.fullmatch(r"[0-9a-f]{12}", i): ap.error("ids are 12 hex characters")
    tty = sys.stdout.isatty() if isatty is None else isatty
    if a.private_identities and not tty:
        print("STOP: --private-identities prints e-mail addresses and only runs on an interactive terminal (not into a file or pipe)."); return 2
    me = None
    try: me = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True, timeout=60).stdout.strip() or None
    except (OSError, subprocess.SubprocessError): pass
    if g is not None and me is None: me = os.environ.get("REVIEW_TEST_ACCOUNT")
    text, code = review(g or D.Gcloud(), set(a.id) or None, a.private_identities, me)
    if a.private_identities: print("PRIVATE OUTPUT: contains e-mail addresses. Do not paste, screenshot or save it.")
    print(text); return code

if __name__ == "__main__":
    sys.exit(main())
