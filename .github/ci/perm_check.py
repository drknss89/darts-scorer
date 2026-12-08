#!/usr/bin/env python3
"""Proposed location: .github/ci/perm_check.py on main. Side-effect-free permission self-check of the short-lived
token, run right after WIF authentication and BEFORE the token is used for anything else.

It calls Cloud Resource Manager v1 projects.testIamPermissions, which changes nothing and needs no permission of its
own, but needs one of the OAuth scopes cloud-platform, cloud-platform.read-only or cloudplatformprojects. The
trusted workflows therefore request cloud-platform (Hosting) or cloud-platform.read-only (rules) in addition.

Result per project and answer (revision 6, every case distinguished):
  GRANTED(set)       200: the subset of the TESTED permissions the token holds
  DENIED             403 PERMISSION_DENIED without a scope/service reason: no visibility of that project
  SCOPE_INSUFFICIENT 403 ACCESS_TOKEN_SCOPE_INSUFFICIENT: the token lacks the required OAuth scope      -> STOP
  API_DISABLED       403 SERVICE_DISABLED: Resource Manager API not enabled for the caller's project      -> STOP
  UNSUPPORTED_TEST   400 INVALID_ARGUMENT: a listed permission cannot be tested on a project              -> STOP
  ERROR              anything else (401, 404, 429, 5xx, network, malformed)                               -> STOP
Own project must be GRANTED with every required and no forbidden permission. Every other Darts project must be
GRANTED(empty) or DENIED.

LIMITS (stated in every PASS line): the result covers ONLY the finite list of project-level permissions tested
here, on the three Darts projects. It is not proof of complete isolation: it does not see resource-level grants
(e.g. on a service account, bucket or database instance), other projects, permissions not in the list, or data-plane
access (database secrets, Firebase security rules). Google documents testIamPermissions for permission-aware tools,
not as an authorization check; the enforced controls remain IAM itself, the WIF conditions and `verify`.

  perm_check.py --profile stg-hosting|stg-rules|sec-rules        (token in ACCESS_TOKEN; prints permission NAMES only)
"""
import argparse, json, os, re, sys, urllib.error, urllib.request

PROJECTS = {"stg": "darts-scorer-staging", "sec": "darts-scorer-security", "live": "darts-scorer-c9db4"}
COMMON_FORBIDDEN = ["iam.serviceAccounts.actAs", "iam.serviceAccounts.getAccessToken", "iam.serviceAccountKeys.create",
                    "iam.serviceAccounts.setIamPolicy", "resourcemanager.projects.setIamPolicy", "resourcemanager.projects.getIamPolicy",
                    "iam.roles.update", "iam.workloadIdentityPoolProviders.update", "firebaseauth.users.get",
                    "firebaseauth.configs.get", "serviceusage.services.enable", "firebase.projects.update"]
PROFILES = {
    "stg-hosting": {"project": "stg", "required": ["firebasehosting.sites.get", "firebasehosting.sites.update"],
                    "forbidden": ["firebasehosting.sites.create", "firebasehosting.sites.delete", "firebasehosting.sites.list",
                                  "firebasedatabase.instances.get", "firebasedatabase.instances.update", "firebasedatabase.instances.list"]},
    "stg-rules": {"project": "stg", "required": ["firebasedatabase.instances.get", "firebasedatabase.instances.update"],
                  "forbidden": ["firebasedatabase.instances.create", "firebasedatabase.instances.delete",
                                "firebasehosting.sites.update", "firebasehosting.sites.create"]},
    "sec-rules": {"project": "sec", "required": ["firebasedatabase.instances.get", "firebasedatabase.instances.update"],
                  "forbidden": ["firebasedatabase.instances.create", "firebasedatabase.instances.delete",
                                "firebasehosting.sites.update", "firebasehosting.sites.create"]},
}

class Stop(Exception): pass

def base():
    tb = os.environ.get("PERM_TEST_BASE", "")
    if tb:
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("PERM_TEST_BASE must be http://127.0.0.1:<port>")
        return tb
    return "https://cloudresourcemanager.googleapis.com"

def _reasons(body):
    try: e = json.loads(body or b"{}").get("error", {})
    except ValueError: return "", "", set()
    rs = {d.get("reason", "") for d in e.get("details", []) if isinstance(d, dict)}
    return e.get("status", ""), e.get("message", ""), rs

def probe(project, perms, token):
    """('GRANTED', set) | ('DENIED', None) | (problem, detail) for SCOPE_INSUFFICIENT, API_DISABLED, UNSUPPORTED_TEST, ERROR."""
    req = urllib.request.Request("%s/v1/projects/%s:testIamPermissions" % (base(), project), method="POST",
                                 data=json.dumps({"permissions": perms}).encode(),
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: body, code = r.read(), r.status
    except urllib.error.HTTPError as e: body, code = e.read(), e.code
    except (urllib.error.URLError, OSError) as e: return "ERROR", e.__class__.__name__
    if code == 200:
        try: g = json.loads(body or b"{}").get("permissions", [])
        except ValueError: return "ERROR", "malformed answer"
        if not isinstance(g, list) or not set(g) <= set(perms): return "ERROR", "answer lists permissions that were not asked"
        return "GRANTED", set(g)
    status, msg, rs = _reasons(body)
    if code == 403 and ("ACCESS_TOKEN_SCOPE_INSUFFICIENT" in rs or "insufficient authentication scopes" in msg.lower()):
        return "SCOPE_INSUFFICIENT", "token lacks cloud-platform / cloud-platform.read-only scope"
    if code == 403 and ("SERVICE_DISABLED" in rs or "has not been used" in msg or "is disabled" in msg):
        return "API_DISABLED", "Cloud Resource Manager API disabled for the caller's project"
    if code == 403 and status in ("PERMISSION_DENIED", ""): return "DENIED", None
    if code == 400 and (status == "INVALID_ARGUMENT" or "permission" in msg.lower()):
        return "UNSUPPORTED_TEST", "a listed permission cannot be tested on a project resource"
    return "ERROR", "HTTP %s %s" % (code, status)

def check(profile, token):
    P = PROFILES[profile]; own = PROJECTS[P["project"]]; problems, notes = [], []
    probe_list = P["required"] + P["forbidden"] + COMMON_FORBIDDEN
    kind, g = probe(own, probe_list, token)
    if kind != "GRANTED": raise Stop("%s on own project %s (%s)" % (kind, own, g or "no visibility"))
    miss = [p for p in P["required"] if p not in g]
    extra = sorted(g - set(P["required"]))
    if miss: problems.append("%s: required permission(s) missing: %s" % (own, miss))
    if extra: problems.append("%s: tested permission(s) beyond the least-privilege role: %s" % (own, extra))
    for k, other in PROJECTS.items():
        if other == own: continue
        kind, x = probe(other, probe_list, token)
        if kind == "GRANTED":
            if x: problems.append("%s: cross-project permission(s) granted: %s" % (other, sorted(x)))
            else: notes.append("%s: none of the %d tested permissions" % (other, len(probe_list)))
        elif kind == "DENIED": notes.append("%s: no visibility (permission denied)" % other)
        else: raise Stop("%s on %s (%s)" % (kind, other, x))
    return problems, notes, len(probe_list)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--profile", required=True, choices=list(PROFILES)); a = ap.parse_args(argv)
    try: problems, notes, n = check(a.profile, os.environ["ACCESS_TOKEN"])
    except Stop as e: print("STOP: permission self-check UNVERIFIED: %s" % e); return 1
    if problems:
        print("STOP: the identity does not have exactly its least-privilege permissions:\n  " + "\n  ".join(problems)); return 1
    print("permission self-check PASS (%s) for the %d TESTED project-level permissions only: exactly %s on its own project; %s. "
          "Not a proof of complete isolation (untested permissions, resource-level grants, other projects and data-plane "
          "access are not covered)." % (a.profile, n, PROFILES[a.profile]["required"], "; ".join(notes)))
    return 0

if __name__ == "__main__":
    sys.exit(main())
