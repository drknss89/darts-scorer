#!/usr/bin/env python3
"""Proposed location: .github/ci/verify_env.py on main (run by env-verify.yml with the verifier identity).

Read-only, exact verification of ONE non-production environment, public-log safe.
Every API answer is classified OK / NOT_FOUND / DENIED / ERROR; lists are paged to the end (nextPageToken) and a
missing or malformed page makes the check UNVERIFIED, never PASS. Exit: 0 all PASS, 1 any FAIL, 2 any UNVERIFIED.

The verifier role has NO firebaseauth.* permission: the authentication admin API also returns OAuth client secrets,
so authentication is checked only through the PUBLIC endpoints the web client itself uses (web API key, no IAM):
authorised domains (required) and sign-in provider switches (best effort; allowlisted fields only). Deployed rules
are NOT checked here (that needs database data access); the rules workflow checks them before and after each change.
Scope: direct allow policies of this project and its service accounts. Inherited policies (a parent folder or
organisation), deny policies and effective access are NOT evaluated; a parent makes the isolation check UNVERIFIED.
Usage: verify_env.py --env sec|stg     (ACCESS_TOKEN = verifier token)
"""
import argparse, json, os, re, sys, urllib.error, urllib.parse, urllib.request

REPO_ID = "1447799420"; ISSUER = "https://token.actions.githubusercontent.com"
WF = "drknss89/darts-scorer/.github/workflows/{}@refs/heads/main"
JWR_HOST, JWR_RULES, JWR_VERIFY = WF.format("trusted-stg-hosting.yml"), WF.format("trusted-rules-deploy.yml"), WF.format("env-verify.yml")
MAPPING = {"google.subject": "assertion.sub", "attribute.repository_id": "assertion.repository_id",
           "attribute.environment": "assertion.environment", "attribute.ref": "assertion.ref",
           "attribute.event_name": "assertion.event_name", "attribute.job_workflow_ref": "assertion.job_workflow_ref"}
DISPATCH = "assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_dispatch', 'schedule']"
def _env(env, ref, jwr, push=True, dispatch=False):
    # dispatch=True: a manual run on the SAME branch is also accepted. The trusted workflow gives such a run only the
    # read-only integrity check (rules) or a rollback to the previously live version (Hosting); never new content.
    ev = (("assertion.event_name in ['push', 'workflow_dispatch']" if dispatch else "assertion.event_name == 'push'")
          + " && assertion.ref == '%s'" % ref) if push else DISPATCH
    return ("(assertion.environment == '%s' && %s && assertion.job_workflow_ref == '%s' && "
            "assertion.runner_environment == 'github-hosted')" % (env, ev, jwr))
PROD = ("darts-scorer-c9db4", "1060133831533")
EXPECT = {
  "sec": {"id": "darts-scorer-security", "num": "77242497342", "pool": "github-sec-ops",
          "condition": "assertion.repository_id == '%s' && (%s)" % (REPO_ID, " || ".join([
              _env("sec-rules", "refs/heads/security-hardening-v1", JWR_RULES, dispatch=True), _env("sec-verify", None, JWR_VERIFY, push=False)])),
          "pools": {"github-sec-ops": {"github"}, "github-actions-security": {"github-actions"}},
          "existing": {"github-actions-security/github-actions":
                       "assertion.repository_id == '1447799420' && assertion.ref == 'refs/heads/security-hardening-v1' && assertion.event_name == 'push'"},
          "sas": {"github-security-deployer": ("roles/firebasehosting.admin", None),
                  "github-sec-rules": ("projects/darts-scorer-security/roles/dartsRtdbRulesDeployer", ["sec-rules"]),
                  "github-sec-verify": ("projects/darts-scorer-security/roles/dartsReadOnlyVerifier", ["sec-verify"])},
          "web": {"apiKey": "AIzaSyC5tVclrrU2KTjJLFK6V4KCho8ju_NNiuA", "appId": "1:77242497342:web:ea849417520f15f4d3146f"},
          "domains": {"darts-scorer-security.web.app", "darts-scorer-security.firebaseapp.com"}, "site": "darts-scorer-security"},
  "stg": {"id": "darts-scorer-staging", "num": "743665199590", "pool": "github-stg",
          "condition": "assertion.repository_id == '%s' && (%s)" % (REPO_ID, " || ".join([
              _env("stg-hosting-live", "refs/heads/staging/live", JWR_HOST, dispatch=True),
              _env("stg-hosting-preview", "refs/heads/staging/security-hardening-v1", JWR_HOST, dispatch=True),
              _env("stg-rules", "refs/heads/staging/security-hardening-v1", JWR_RULES, dispatch=True), _env("stg-verify", None, JWR_VERIFY, push=False)])),
          "pools": {"github-stg": {"github"}}, "existing": {},
          "sas": {"github-stg-hosting": ("projects/darts-scorer-staging/roles/dartsHostingDeployer", ["stg-hosting-live", "stg-hosting-preview"]),
                  "github-stg-rules": ("projects/darts-scorer-staging/roles/dartsRtdbRulesDeployer", ["stg-rules"]),
                  "github-stg-verify": ("projects/darts-scorer-staging/roles/dartsReadOnlyVerifier", ["stg-verify"])},
          "web": {"apiKey": "AIzaSyCMNJID6i6ifj1aO7SGrSI_Ne4ium5ryps", "appId": "1:743665199590:web:9bb497fc244512ef2d8e27"},
          "domains": {"darts-scorer-staging.web.app", "darts-scorer-staging.firebaseapp.com"}, "site": "darts-scorer-staging"},
}
ROLES_FOR = {"stg": ["dartsRtdbRulesDeployer", "dartsReadOnlyVerifier", "dartsHostingDeployer"], "sec": ["dartsRtdbRulesDeployer", "dartsReadOnlyVerifier"]}
ROLE_PERMS = {
  "dartsHostingDeployer": ["firebasehosting.sites.get", "firebasehosting.sites.update"],
  "dartsRtdbRulesDeployer": ["firebase.projects.get", "firebasedatabase.instances.get", "firebasedatabase.instances.list", "firebasedatabase.instances.update"],
  "dartsReadOnlyVerifier": ["firebase.clients.get", "firebase.clients.list", "firebase.projects.get", "firebasedatabase.instances.list",
      "firebasehosting.sites.get", "firebasehosting.sites.list", "iam.roles.get", "iam.roles.list", "iam.serviceAccountKeys.list",
      "iam.serviceAccounts.get", "iam.serviceAccounts.getIamPolicy", "iam.serviceAccounts.list", "iam.workloadIdentityPoolProviders.get",
      "iam.workloadIdentityPoolProviders.list", "iam.workloadIdentityPools.get", "iam.workloadIdentityPools.list",
      "resourcemanager.projects.get", "resourcemanager.projects.getIamPolicy", "serviceusage.services.list"],
}
AUTH_ALLOWED_FIELDS = {"projectId", "authorizedDomains", "allowPasswordUser", "idpConfig", "provider", "enabled", "kind"}

# --------------------------------------------------------------------------------------------------------------
class R:
    def __init__(s, status, data=None): s.status, s.data = status, data
    ok = property(lambda s: s.status == "OK")

def http_json(method, url, body=None, auth=True):
    h = {"Content-Type": "application/json"}
    if auth: h["Authorization"] = "Bearer " + os.environ["ACCESS_TOKEN"]
    tb = os.environ.get("VERIFY_TEST_BASE")
    if tb:  # tests only
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): return R("ERROR")
        url = tb + "/" + url.split("://", 1)[1]
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            try: return R("OK", json.loads(raw) if raw.strip() else {})
            except ValueError: return R("ERROR")
    except urllib.error.HTTPError as e:
        return R({404: "NOT_FOUND", 401: "DENIED", 403: "DENIED"}.get(e.code, "ERROR"))
    except (urllib.error.URLError, OSError): return R("ERROR")

def list_all(url, key):
    """Pages to the end. Any non-OK page or a malformed page -> ERROR (never a partial list)."""
    items, token, pages = [], None, 0
    while True:
        u = url + ("&" if "?" in url else "?") + "pageSize=100" + ("&pageToken=" + urllib.parse.quote(token) if token else "")
        r = http_json("GET", u)
        if not r.ok: return r
        if not isinstance(r.data, dict) or not isinstance(r.data.get(key, []), list): return R("ERROR")
        items += r.data.get(key, []); token = r.data.get("nextPageToken"); pages += 1
        if not token: return R("OK", items)
        if pages > 50: return R("ERROR")

rows = []
def res(level, what, detail="", required=True):
    detail = re.sub(r"\b(user|group|deleted:user|domain):[^\s,;'\"\]]+", r"\1:<redacted>", str(detail))
    rows.append((level, what, detail, required)); print("  %-10s %s%s" % (level, what, " — " + detail if detail else ""))
def chk(c, what, detail="", required=True): res("PASS" if c else "FAIL", what, detail, required)
def unv(what, r, required=True): res("UNVERIFIED", what, r.status, required)

def run(env):
    E = EXPECT[env]; P, N = E["id"], E["num"]
    others = [x for k, v in EXPECT.items() if k != env for x in (v["id"], v["num"])] + list(PROD)
    print("Verifying %s = %s (%s), read-only" % (env, P, N))
    r = http_json("GET", "https://cloudresourcemanager.googleapis.com/v1/projects/%s" % P)
    if not r.ok: unv("project readable", r)
    else:
        chk(str(r.data.get("projectNumber")) == N, "project number %s" % N)
        if r.data.get("parent"): res("UNVERIFIED", "project has a parent; inherited IAM not inspected", r.data["parent"].get("type"))
    # IAM
    pol = http_json("POST", "https://cloudresourcemanager.googleapis.com/v1/projects/%s:getIamPolicy" % P, {"options": {"requestedPolicyVersion": 3}})
    if not pol.ok: unv("project IAM policy", pol)
    else:
        binds = pol.data.get("bindings", [])
        cross = ["%s %s" % (b["role"], m) for b in binds for m in b.get("members", []) if any(o in m for o in others)]
        chk(not cross, "no project-level member from another Darts project or production", "; ".join(cross))
        for sa, (role, envs) in E["sas"].items():
            e = "serviceAccount:%s@%s.iam.gserviceaccount.com" % (sa, P)
            got = sorted((b["role"], json.dumps(b.get("condition"))) for b in binds if e in b.get("members", []))
            chk(got == [(role, "null")], "%s project roles exactly [%s], unconditional" % (sa, role), str(got))
        res("INFO", "human principals with a project role", str(sum(1 for b in binds for m in b.get("members", []) if m.startswith(("user:", "group:")))), False)
    # service accounts, keys, impersonation
    sal = list_all("https://iam.googleapis.com/v1/projects/%s/serviceAccounts" % P, "accounts")
    if not sal.ok: unv("service accounts", sal)
    else:
        emails = {a.get("email") for a in sal.data}
        for sa, (role, envs) in E["sas"].items():
            e = "%s@%s.iam.gserviceaccount.com" % (sa, P)
            if e not in emails: chk(False, "%s exists" % e); continue
            k = http_json("GET", "https://iam.googleapis.com/v1/projects/%s/serviceAccounts/%s/keys?keyTypes=USER_MANAGED" % (P, e))
            if not k.ok or not isinstance(k.data.get("keys", []), list): unv("%s keys" % sa, k if not k.ok else R("ERROR"))
            else: chk(k.data.get("keys", []) == [], "%s has no user-managed keys" % sa, str(len(k.data.get("keys", []))))
            sp = http_json("POST", "https://iam.googleapis.com/v1/projects/%s/serviceAccounts/%s:getIamPolicy" % (P, e), {"options": {"requestedPolicyVersion": 3}})
            if not sp.ok: unv("%s impersonation policy" % sa, sp); continue
            got = sorted((b["role"], m, json.dumps(b.get("condition"))) for b in sp.data.get("bindings", []) for m in b.get("members", []))
            if envs is None:
                res("INFO", "%s impersonation bindings (pre-existing, unchanged)" % sa, str(got), False)
                chk(all(r_ == "roles/iam.workloadIdentityUser" and m.startswith("principalSet://iam.googleapis.com/projects/%s/" % N) for r_, m, _ in got) and got,
                    "%s impersonable only through this project's Workload Identity" % sa, str(got))
            else:
                want = sorted(("roles/iam.workloadIdentityUser", "principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/attribute.environment/%s" % (N, E["pool"], ge), "null") for ge in envs)
                chk(got == want, "%s impersonable ONLY by GitHub environment(s) %s" % (sa, envs), str(got))
        unknown_keys = []
        for e in sorted(emails):
            if e.split("@")[0] in E["sas"]: continue
            k = http_json("GET", "https://iam.googleapis.com/v1/projects/%s/serviceAccounts/%s/keys?keyTypes=USER_MANAGED" % (P, e))
            if not k.ok: unv("keys of %s" % e, k); continue
            if k.data.get("keys"): unknown_keys.append("%s (%d)" % (e, len(k.data["keys"])))
        res("INFO", "other service accounts with user-managed keys", ", ".join(unknown_keys) or "none", False)
    # Workload Identity: exact pools, providers, mapping, condition, issuer, audience, state
    pl = list_all("https://iam.googleapis.com/v1/projects/%s/locations/global/workloadIdentityPools" % N, "workloadIdentityPools")
    if not pl.ok: unv("Workload Identity pools", pl)
    else:
        active = {p["name"].split("/")[-1]: p for p in pl.data if p.get("state") == "ACTIVE" and not p.get("disabled")}
        chk(set(active) == set(E["pools"]), "active pools exactly %s" % sorted(E["pools"]), str(sorted(active)))
        for pn, want in E["pools"].items():
            if pn not in active: continue
            prl = list_all("https://iam.googleapis.com/v1/projects/%s/locations/global/workloadIdentityPools/%s/providers" % (N, pn), "workloadIdentityPoolProviders")
            if not prl.ok: unv("providers of %s" % pn, prl); continue
            act = {x["name"].split("/")[-1]: x for x in prl.data if x.get("state") == "ACTIVE" and not x.get("disabled")}
            chk(set(act) == want, "pool %s active providers exactly %s" % (pn, sorted(want)), str(sorted(act)))
            for prn, pr in act.items():
                path = "%s/%s" % (pn, prn); o = pr.get("oidc", {})
                if path in E["existing"]:
                    chk(pr.get("attributeCondition") == E["existing"][path], "existing provider %s condition unchanged" % path)
                else:
                    chk(pr.get("attributeCondition") == E["condition"], "provider %s condition exact" % path)
                    chk(pr.get("attributeMapping") == MAPPING, "provider %s attribute mapping exact" % path, json.dumps(pr.get("attributeMapping")))
                chk(o.get("issuerUri") == ISSUER, "provider %s issuer" % path, str(o.get("issuerUri")))
                chk(not o.get("allowedAudiences"), "provider %s default audience" % path, str(o.get("allowedAudiences")))
    # custom roles: exact permission sets
    for role in ROLES_FOR[env]:
        perms = ROLE_PERMS[role]
        r = http_json("GET", "https://iam.googleapis.com/v1/projects/%s/roles/%s" % (P, role))
        if not r.ok: unv("custom role %s" % role, r); continue
        got = sorted(r.data.get("includedPermissions", []))
        chk(got == sorted(perms) and not r.data.get("deleted") and r.data.get("stage") == "GA", "custom role %s exact" % role,
            "extra %s missing %s" % (sorted(set(got) - set(perms)), sorted(set(perms) - set(got))))
    # Firebase web app config (public values)
    wa = list_all("https://firebase.googleapis.com/v1beta1/projects/%s/webApps" % P, "apps")
    if not wa.ok: unv("web apps", wa)
    elif not any(a.get("appId") == E["web"]["appId"] for a in wa.data): chk(False, "expected web app registered", E["web"]["appId"])
    else:
        c = http_json("GET", "https://firebase.googleapis.com/v1beta1/projects/%s/webApps/%s/config" % (P, E["web"]["appId"]))
        if not c.ok: unv("web app config", c)
        else: chk(c.data.get("apiKey") == E["web"]["apiKey"] and c.data.get("projectId") == P, "web app config matches the deployed client")
    # Authentication through PUBLIC endpoints only (no IAM; nothing secret requested)
    key = urllib.parse.quote(E["web"]["apiKey"])
    a = http_json("GET", "https://identitytoolkit.googleapis.com/v1/projects?key=%s" % key, auth=False)
    if not a.ok: unv("authorised domains (public endpoint)", a)
    else:
        doms = set(a.data.get("authorizedDomains", []))
        chk(a.data.get("projectId") == P, "auth project id")
        chk(E["domains"] <= doms, "own Hosting domains authorised", ", ".join(sorted(E["domains"])))
        chk(not [d for d in doms if any(o in d for o in others)], "no other Darts project's domain authorised")
    b = http_json("GET", "https://www.googleapis.com/identitytoolkit/v3/relyingparty/getProjectConfig?key=%s" % key, auth=False)
    if not b.ok: res("UNVERIFIED", "sign-in providers (public legacy endpoint unavailable; admin check by Ryan)", b.status, required=False)
    else:
        keys = set(b.data) | {k for i in b.data.get("idpConfig", []) for k in i}
        if any(re.search("secret|private|password", k, re.I) and k != "allowPasswordUser" for k in keys):
            res("FAIL", "public endpoint returned a secret-looking field; stop using it (nothing printed)", required=True)
        else:
            chk(b.data.get("allowPasswordUser") is True, "email/password sign-in enabled", required=False)
            g = [i for i in b.data.get("idpConfig", []) if str(i.get("provider", "")).upper() in ("GOOGLE", "GOOGLE.COM")]
            chk(bool(g) and g[0].get("enabled") is True, "Google sign-in enabled", required=False)
    # Hosting: sites, channels, latest releases (metadata)
    sl = list_all("https://firebasehosting.googleapis.com/v1beta1/projects/%s/sites" % P, "sites")
    if not sl.ok: unv("Hosting sites", sl)
    else:
        names = [s["name"].split("/")[-1] for s in sl.data]
        chk(E["site"] in names, "Hosting site %s exists" % E["site"], ", ".join(names))
        for s in names:
            cl = list_all("https://firebasehosting.googleapis.com/v1beta1/sites/%s/channels" % s, "channels")
            if not cl.ok: unv("channels of %s" % s, cl, required=False); continue
            for c in cl.data:
                rel = c.get("release", {})
                res("INFO", "hosting %s/%s" % (s, c["name"].split("/")[-1]), "version %s released %s message %r expires %s" % (
                    rel.get("version", {}).get("name", "-").split("/")[-1], rel.get("releaseTime", "-"), str(rel.get("message", ""))[:80], c.get("expireTime", "never")), False)
    # Realtime Database instances (metadata only)
    il = list_all("https://firebasedatabase.googleapis.com/v1beta/projects/%s/locations/-/instances" % N, "instances")
    if not il.ok: unv("database instances", il)
    else: chk(any(i.get("name", "").endswith("/" + P + "-default-rtdb") for i in il.data), "default database instance present")
    res("INFO", "not checked here by design", "deployed database rules (needs data access; checked by the rules workflow); "
        "inherited/deny policies and effective access", False)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=list(EXPECT)); a = ap.parse_args(argv)
    rows.clear(); run(a.env)
    req = [r for r in rows if r[3]]
    code = 1 if any(r[0] == "FAIL" for r in req) else 2 if any(r[0] == "UNVERIFIED" for r in req) else 0
    s = os.environ.get("GITHUB_STEP_SUMMARY")
    if s:
        with open(s, "a") as f:
            f.write("### Read-only verification: %s — %s\n\n| | Check | Detail |\n|---|---|---|\n" % (a.env, ["PASS", "FAIL", "UNVERIFIED"][code]))
            for lv, w, d, _ in rows: f.write("| %s | %s | %s |\n" % (lv, w, d.replace("|", "/")))
    print("\nResult: %s" % ["PASS", "FAIL", "BLOCKED (unverified)"][code]); return code

if __name__ == "__main__":
    sys.exit(main())
