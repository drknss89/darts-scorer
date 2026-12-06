#!/usr/bin/env python3
"""Proposed location: tools/verify_env.py (on main, used by .github/workflows/env-verify.yml)

Read-only verification of one NON-PRODUCTION environment with the short-lived token of its verifier service account
(custom role dartsReadOnlyVerifier: no database data, no user records). Checks:
  IAM policy (+ no member from another Darts project, no Owner/Editor on service accounts), service accounts and
  user-managed keys, the Workload Identity providers (exact conditions), custom roles, Firebase web app config,
  Authentication config (email + Google enabled, authorised domains), Hosting sites/channels/latest releases,
  Realtime Database instances (names/state only).
Public-log safe: people's e-mail addresses are redacted, secrets (e.g. the Google sign-in client secret, which the
auth config API returns) are never printed or stored. Usage: verify_env.py --env sec|stg   (ACCESS_TOKEN in env)
Exit 1 if any check fails. Writes a Markdown table to $GITHUB_STEP_SUMMARY when set.
"""
import argparse, json, os, re, sys, urllib.error, urllib.request

PROD = ("darts-scorer-c9db4", "1060133831533")
EXPECT = {
  "sec": {
    "id": "darts-scorer-security", "num": "77242497342",
    "providers": {
      "github-actions-security/github-actions": "assertion.repository_id == '1447799420' && assertion.ref == 'refs/heads/security-hardening-v1' && assertion.event_name == 'push'",
      "github-sec-ops/github": "assertion.repository_id == '1447799420' && ((assertion.environment == 'sec-rules' && assertion.event_name == 'push' && assertion.ref == 'refs/heads/security-hardening-v1') || (assertion.environment == 'sec-verify' && ((assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_dispatch', 'schedule']) || (assertion.event_name == 'push' && assertion.ref == 'refs/heads/security-hardening-v1'))))",
    },
    "sa_roles": {
      "github-security-deployer": ["roles/firebasehosting.admin"],
      "github-sec-rules": ["projects/darts-scorer-security/roles/dartsRtdbRulesDeployer"],
      "github-sec-verify": ["projects/darts-scorer-security/roles/dartsReadOnlyVerifier"],
    },
    "web": {"apiKey": "AIzaSyC5tVclrrU2KTjJLFK6V4KCho8ju_NNiuA", "appId": "1:77242497342:web:ea849417520f15f4d3146f"},
    "domains": ["darts-scorer-security.web.app", "darts-scorer-security.firebaseapp.com"],
    "site": "darts-scorer-security",
  },
  "stg": {
    "id": "darts-scorer-staging", "num": "743665199590",
    "providers": {
      "github-stg/github": "assertion.repository_id == '1447799420' && ((assertion.environment == 'stg-hosting' && assertion.event_name == 'push' && assertion.ref.startsWith('refs/heads/staging/')) || (assertion.environment == 'stg-rules' && assertion.event_name == 'push' && assertion.ref == 'refs/heads/staging/security-hardening-v1') || (assertion.environment == 'stg-verify' && ((assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_dispatch', 'schedule']) || (assertion.event_name == 'push' && assertion.ref.startsWith('refs/heads/staging/')))))",
    },
    "sa_roles": {
      "github-stg-hosting": ["roles/firebasehosting.admin"],
      "github-stg-rules": ["projects/darts-scorer-staging/roles/dartsRtdbRulesDeployer"],
      "github-stg-verify": ["projects/darts-scorer-staging/roles/dartsReadOnlyVerifier"],
    },
    "web": {"apiKey": "AIzaSyCMNJID6i6ifj1aO7SGrSI_Ne4ium5ryps", "appId": "1:743665199590:web:9bb497fc244512ef2d8e27"},
    "domains": ["darts-scorer-staging.web.app", "darts-scorer-staging.firebaseapp.com"],
    "site": "darts-scorer-staging",
  },
}
OTHER_IDS = {"sec": ["darts-scorer-staging", "743665199590", *PROD], "stg": ["darts-scorer-security", "77242497342", *PROD]}
BROAD = {"roles/owner", "roles/editor", "roles/firebase.admin", "roles/iam.serviceAccountAdmin", "roles/iam.serviceAccountKeyAdmin",
         "roles/iam.securityAdmin", "roles/resourcemanager.projectIamAdmin", "roles/iam.serviceAccountTokenCreator"}

rows, fails = [], 0
def res(ok, what, detail=""):
    global fails
    fails += 0 if ok else 1
    rows.append(("PASS" if ok else "FAIL", what, detail)); print(("  PASS  " if ok else "  FAIL  ") + what + (f" — {detail}" if detail else ""))
def info(what, detail=""):
    rows.append(("info", what, detail)); print("  info  " + what + (f" — {detail}" if detail else ""))
def redact(s):
    return re.sub(r"(user|group|deleted:user|domain):[^,; ]+", r"\1:<redacted>", s)

def api(method, url, body=None):
    tok = os.environ["ACCESS_TOKEN"]
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "replace")[:300]}

ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=list(EXPECT)); a = ap.parse_args()
E = EXPECT[a.env]; P, N = E["id"], E["num"]
if P in PROD or N in PROD: sys.exit("STOP: production refused")
print(f"Verifying {a.env} = {P} ({N}), read-only")

# 1. project IAM policy
code, pol = api("POST", f"https://cloudresourcemanager.googleapis.com/v1/projects/{P}:getIamPolicy", {"options": {"requestedPolicyVersion": 3}})
if code != 200: res(False, "read project IAM policy", f"HTTP {code}")
else:
    members = {}
    for b in pol.get("bindings", []):
        for m in b.get("members", []): members.setdefault(m, set()).add(b["role"])
    cross = [m for m in members if any(o in m for o in OTHER_IDS[a.env])]
    res(not cross, "no IAM member belongs to another Darts project or production", ", ".join(redact(m) for m in cross))
    own_sa = lambda m: m.startswith("serviceAccount:") and m.endswith(f"@{P}.iam.gserviceaccount.com") and "firebase-adminsdk" not in m
    sa_broad = [f"{m}: {sorted(r & BROAD)}" for m, r in members.items() if own_sa(m) and r & BROAD]
    res(not sa_broad, "no Owner/Editor/IAM-admin style role on a non-Google-managed service account", "; ".join(sa_broad))
    for sa, want in E["sa_roles"].items():
        got = sorted(members.get(f"serviceAccount:{sa}@{P}.iam.gserviceaccount.com", set()))
        res(got == sorted(want), f"{sa} project roles exactly {want}", f"got {got}")
    people = sum(1 for m in members if m.startswith(("user:", "group:")))
    info("human principals with any role", f"{people} (redacted)")

# 2. service accounts and keys
code, sas = api("GET", f"https://iam.googleapis.com/v1/projects/{P}/serviceAccounts?pageSize=100")
if code != 200: res(False, "list service accounts", f"HTTP {code}")
else:
    for s in sas.get("accounts", []):
        email = s["email"]
        c2, keys = api("GET", f"https://iam.googleapis.com/v1/projects/{P}/serviceAccounts/{email}/keys?keyTypes=USER_MANAGED")
        n = len(keys.get("keys", [])) if c2 == 200 else None
        if email.split("@")[0] in E["sa_roles"] or email.startswith("github-"):
            res(n == 0, f"{email} has no user-managed keys", f"{n} key(s)" if n else "")
            c3, sp = api("POST", f"https://iam.googleapis.com/v1/projects/{P}/serviceAccounts/{email}:getIamPolicy", {})
            binds = [(b["role"], m) for b in sp.get("bindings", []) for m in b.get("members", [])] if c3 == 200 else None
            okb = binds is not None and all(r == "roles/iam.workloadIdentityUser" and m.startswith("principalSet://") for r, m in binds)
            res(okb, f"{email} can only be impersonated through Workload Identity", redact(str(binds)))
        else:
            info(f"{email}", f"user-managed keys: {n}, disabled: {s.get('disabled', False)}")

# 3. Workload Identity providers (exact)
for path, cond in E["providers"].items():
    pool, prov = path.split("/")
    code, p = api("GET", f"https://iam.googleapis.com/v1/projects/{N}/locations/global/workloadIdentityPools/{pool}/providers/{prov}")
    if code != 200: res(False, f"provider {path}", f"HTTP {code}"); continue
    res(p.get("attributeCondition") == cond, f"provider {path} condition exact")
    res(p.get("oidc", {}).get("issuerUri") == "https://token.actions.githubusercontent.com" and p.get("state") == "ACTIVE" and not p.get("disabled"),
        f"provider {path} issuer GitHub, ACTIVE")
code, pools = api("GET", f"https://iam.googleapis.com/v1/projects/{N}/locations/global/workloadIdentityPools")
known = {x.split("/")[0] for x in E["providers"]}
extra = [x["name"].split("/")[-1] for x in pools.get("workloadIdentityPools", []) if x["name"].split("/")[-1] not in known and x.get("state") == "ACTIVE"] if code == 200 else ["?"]
res(not extra, "no unexpected active Workload Identity pools", ", ".join(extra))

# 4. custom roles
for role, must_not in (("dartsReadOnlyVerifier", ("firebasedatabase.instances.get", "firebaseauth.users.get")),
                       ("dartsRtdbRulesDeployer", ("firebasedatabase.instances.delete", "firebasedatabase.instances.create"))):
    code, r = api("GET", f"https://iam.googleapis.com/v1/projects/{P}/roles/{role}")
    perms = set(r.get("includedPermissions", [])) if code == 200 else None
    res(perms is not None and not (perms & set(must_not)), f"custom role {role} present without {list(must_not)}", f"HTTP {code}" if perms is None else f"{len(perms)} permissions")

# 5. Firebase web app config
code, apps = api("GET", f"https://firebase.googleapis.com/v1beta1/projects/{P}/webApps")
found = False
for app in apps.get("apps", []) if code == 200 else []:
    c2, cfg = api("GET", f"https://firebase.googleapis.com/v1beta1/projects/{P}/webApps/{app['appId']}/config")
    if c2 == 200 and cfg.get("appId") == E["web"]["appId"]:
        found = True
        res(cfg.get("apiKey") == E["web"]["apiKey"] and cfg.get("projectId") == P, "web app config matches the deployed client config")
res(found, "expected web app registered", E["web"]["appId"])

# 6. Authentication configuration (no user records; secrets never printed)
code, cfg = api("GET", f"https://identitytoolkit.googleapis.com/admin/v2/projects/{P}/config")
if code != 200: res(False, "read auth config", f"HTTP {code}")
else:
    res(bool(cfg.get("signIn", {}).get("email", {}).get("enabled")), "email/password sign-in enabled")
    doms = cfg.get("authorizedDomains", [])
    res(all(d in doms for d in E["domains"]), "own Hosting domains authorised", ", ".join(E["domains"]))
    bad = [d for d in doms if any(o in d for o in OTHER_IDS[a.env])]
    res(not bad, "no other Darts project's domain authorised", ", ".join(bad))
    info("authorised domains", ", ".join(doms))
code, g = api("GET", f"https://identitytoolkit.googleapis.com/admin/v2/projects/{P}/defaultSupportedIdpConfigs/google.com")
res(code == 200 and g.get("enabled") is True, "Google sign-in enabled")
g = None   # discard (contains the OAuth client secret)

# 7. Hosting
code, sites = api("GET", f"https://firebasehosting.googleapis.com/v1beta1/projects/{P}/sites")
names = [s["name"].split("/")[-1] for s in sites.get("sites", [])] if code == 200 else []
res(E["site"] in names, f"Hosting site {E['site']} exists", ", ".join(names))
for s in names:
    c2, ch = api("GET", f"https://firebasehosting.googleapis.com/v1beta1/sites/{s}/channels")
    for c in ch.get("channels", []) if c2 == 200 else []:
        rel = c.get("release", {})
        info(f"hosting {s}/{c['name'].split('/')[-1]}", f"version {rel.get('version', {}).get('name', '-').split('/')[-1]}, "
             f"released {rel.get('releaseTime', '-')}, message {str(rel.get('message', ''))[:80]!r}, expires {c.get('expireTime', 'never')}")

# 8. Realtime Database instances (metadata only)
code, inst = api("GET", f"https://firebasedatabase.googleapis.com/v1beta/projects/{N}/locations/-/instances")
dbs = [(i["name"].split("/")[-1], i.get("state"), i.get("databaseUrl")) for i in inst.get("instances", [])] if code == 200 else []
res(any(d[0] == f"{P}-default-rtdb" for d in dbs), "default database instance present", str(dbs))

summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary:
    with open(summary, "a") as f:
        f.write(f"### Read-only verification: {a.env} ({P})\n\n| | Check | Detail |\n|---|---|---|\n")
        for s, w, d in rows: f.write(f"| {s} | {w} | {d.replace('|', '/')} |\n")
print(f"\n{fails} failure(s)"); sys.exit(1 if fails else 0)
