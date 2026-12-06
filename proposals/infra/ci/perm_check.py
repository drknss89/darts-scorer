#!/usr/bin/env python3
"""Proposed location: .github/ci/perm_check.py on main. Revision 5 (Phase I1 finding C3): side-effect-free permission
self-check of the short-lived token, run right after WIF authentication and BEFORE the token is used for anything.

It calls Cloud Resource Manager projects.testIamPermissions (needs no permission; returns the subset of the listed
permissions the caller holds; changes nothing) and requires:
  * on the token's own project: EVERY required permission granted, NO forbidden permission granted;
  * on every other Darts project (STG/SEC/LIVE): NOTHING granted (negative cross-project test).
This is both the negative permission proof of the least-privilege roles and a guard on every run: if anyone widens
the identity (e.g. adds roles/firebasehosting.admin), the job stops before deploying.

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

def granted(project, perms, token):
    req = urllib.request.Request("%s/v1/projects/%s:testIamPermissions" % (base(), project), method="POST",
                                 data=json.dumps({"permissions": perms}).encode(),
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: d = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        if e.code == 403: return set()            # no access at all to that project: nothing granted
        raise Stop("testIamPermissions on %s: HTTP %s" % (project, e.code))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise Stop("testIamPermissions on %s failed (%s)" % (project, e.__class__.__name__))
    g = d.get("permissions", [])
    if not isinstance(g, list) or not set(g) <= set(perms): raise Stop("unexpected testIamPermissions answer")
    return set(g)

def check(profile, token):
    P = PROFILES[profile]; own = PROJECTS[P["project"]]; problems = []
    probe = P["required"] + P["forbidden"] + COMMON_FORBIDDEN
    g = granted(own, probe, token)
    miss = [p for p in P["required"] if p not in g]
    extra = sorted(g - set(P["required"]))
    if miss: problems.append("%s: required permission(s) missing: %s" % (own, miss))
    if extra: problems.append("%s: permission(s) beyond the least-privilege role: %s" % (own, extra))
    for k, other in PROJECTS.items():
        if other == own: continue
        x = granted(other, probe, token)
        if x: problems.append("%s: cross-project permission(s) granted: %s" % (other, sorted(x)))
    return problems

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--profile", required=True, choices=list(PROFILES)); a = ap.parse_args(argv)
    try: problems = check(a.profile, os.environ["ACCESS_TOKEN"])
    except Stop as e: print("STOP: permission self-check UNVERIFIED: %s" % e); return 1
    if problems:
        print("STOP: the identity does not have exactly its least-privilege permissions:\n  " + "\n  ".join(problems)); return 1
    print("permission self-check PASS (%s): exactly %s on its own project; nothing on any other Darts project" % (a.profile, PROFILES[a.profile]["required"]))
    return 0

if __name__ == "__main__":
    sys.exit(main())
