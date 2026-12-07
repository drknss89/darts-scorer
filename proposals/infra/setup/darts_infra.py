#!/usr/bin/env python3
"""
Darts Scorer: one-time keyless CI setup for the NON-PRODUCTION environments (issue #10). Run in Google Cloud Shell
as the project owner. Standard library only; calls `gcloud ... --format=json`.

  python3 darts_infra.py inspect              read-only inventory, staging-credential investigation, isolation evidence
  python3 darts_infra.py plan                 read-only: inspect + every change "apply" would make
  python3 darts_infra.py apply                makes the changes (type APPLY); writes a durable manifest first
  python3 darts_infra.py apply --resume RUN   continues an interrupted run with the same manifest
  python3 darts_infra.py verify [--run RUN]   read-only: exact comparison with the expected configuration
  python3 darts_infra.py rollback --run RUN   reverses ONLY what that run created/added (type ROLLBACK)
  python3 darts_infra.py rollback-plan --run RUN   prints what rollback would do; changes nothing

Fail-closed rules
  * Every gcloud call is classified: OK (verified result), NOT_FOUND (verified absence: the API said 404/not found),
    DENIED (insufficient permission), ERROR (any other failure, unparseable or incomplete output). Only OK and
    NOT_FOUND are evidence. DENIED/ERROR make the affected check UNVERIFIED, and any UNVERIFIED required check
    blocks apply and makes verify exit 2. An empty list is "verified empty" only when the command succeeded and
    returned a well-formed JSON list. gcloud list commands page through all results themselves.
  * Production (darts-scorer-c9db4 / 1060133831533) is read for isolation evidence only. Every write goes through
    one function that refuses any argument naming production.
  * Existing resources are never modified. A same-named resource with different content stops the run.
  * Rollback only touches what the manifest says this run created or added, and only if the live resource still
    carries this run's tag (resources) or was absent from the pre-run snapshot (bindings).
Output is safe for the public issue: people's addresses are redacted; no tokens, keys or secrets are requested.
"""
import argparse, hashlib, datetime, json, os, re, secrets, subprocess, sys, tempfile, time

REPO_ID = "1447799420"; REPO = "drknss89/darts-scorer"
ISSUER = "https://token.actions.githubusercontent.com"
PROD = ("darts-scorer-c9db4", "1060133831533")
PROJECTS = {"stg": ("darts-scorer-staging", "743665199590"), "sec": ("darts-scorer-security", "77242497342")}
WF = "drknss89/darts-scorer/.github/workflows/{}@refs/heads/main"
JWR_HOST, JWR_RULES, JWR_VERIFY = WF.format("trusted-stg-hosting.yml"), WF.format("trusted-rules-deploy.yml"), WF.format("env-verify.yml")
APIS = ["iam.googleapis.com", "iamcredentials.googleapis.com", "sts.googleapis.com", "cloudresourcemanager.googleapis.com",
        "firebase.googleapis.com", "firebasehosting.googleapis.com", "firebasedatabase.googleapis.com"]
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
CONDITIONS = {
  "stg": "assertion.repository_id == '%s' && (%s)" % (REPO_ID, " || ".join([
      _env("stg-hosting-live", "refs/heads/staging/live", JWR_HOST, dispatch=True),
      _env("stg-hosting-preview", "refs/heads/staging/security-hardening-v1", JWR_HOST, dispatch=True),
      _env("stg-rules", "refs/heads/staging/security-hardening-v1", JWR_RULES, dispatch=True),
      _env("stg-verify", None, JWR_VERIFY, push=False)])),
  "sec": "assertion.repository_id == '%s' && (%s)" % (REPO_ID, " || ".join([
      _env("sec-rules", "refs/heads/security-hardening-v1", JWR_RULES, dispatch=True),
      _env("sec-verify", None, JWR_VERIFY, push=False)])),
}
POOLS = {"stg": "github-stg", "sec": "github-sec-ops"}; PROVIDER = "github"
SEC_EXISTING = {"pool": "github-actions-security", "provider": "github-actions",
                "sa": "github-security-deployer@darts-scorer-security.iam.gserviceaccount.com",
                "condition": "assertion.repository_id == '1447799420' && assertion.ref == 'refs/heads/security-hardening-v1' && assertion.event_name == 'push'",
                "role": "roles/firebasehosting.admin"}
RULES_ROLE, VERIFY_ROLE, HOSTING_ROLE = "dartsRtdbRulesDeployer", "dartsReadOnlyVerifier", "dartsHostingDeployer"
ROLE_PERMS = {
  # Revision 5 (Phase I1 finding C3): least-privilege STG Hosting deployer instead of roles/firebasehosting.admin.
  # Hosting has only five permissions; deploy/preview/release/rollback all use sites.get + sites.update. Excluded:
  # sites.create, sites.delete, sites.list and every non-Hosting permission. Firebase documents that custom roles may
  # not control Hosting access: `plan` STOPs if either permission is not supported in custom roles, and the first
  # STG deploy proves it; there is NO automatic fallback to the predefined admin role (owner decision if it fails).
  HOSTING_ROLE: ["firebasehosting.sites.get", "firebasehosting.sites.update"],
  # No rules-only permission exists for Realtime Database; this set must be PROVEN in SEC (it implies data access).
  RULES_ROLE: ["firebase.projects.get", "firebasedatabase.instances.get", "firebasedatabase.instances.list",
               "firebasedatabase.instances.update"],
  # Read-only, no database data, no auth configuration (OAuth client secrets), no user records.
  VERIFY_ROLE: ["resourcemanager.projects.get", "resourcemanager.projects.getIamPolicy",
                "iam.serviceAccounts.list", "iam.serviceAccounts.get", "iam.serviceAccounts.getIamPolicy",
                "iam.serviceAccountKeys.list", "iam.roles.list", "iam.roles.get",
                "iam.workloadIdentityPools.list", "iam.workloadIdentityPools.get",
                "iam.workloadIdentityPoolProviders.list", "iam.workloadIdentityPoolProviders.get",
                "firebase.projects.get", "firebase.clients.list", "firebase.clients.get",
                "firebasehosting.sites.list", "firebasehosting.sites.get",
                "firebasedatabase.instances.list", "serviceusage.services.list"],
}
# Removed in revision 3: no rules-reader identity (rules attestation is credential-free, ci/rules_marker.py).
ROLES_FOR = {"stg": [RULES_ROLE, VERIFY_ROLE, HOSTING_ROLE], "sec": [RULES_ROLE, VERIFY_ROLE]}
# service account -> (env key, project role, [GitHub environments allowed to impersonate it])
SAS = {
  "github-stg-hosting": ("stg", "projects/darts-scorer-staging/roles/" + HOSTING_ROLE, ["stg-hosting-live", "stg-hosting-preview"]),
  "github-stg-rules":   ("stg", "projects/darts-scorer-staging/roles/" + RULES_ROLE, ["stg-rules"]),
  "github-stg-verify":  ("stg", "projects/darts-scorer-staging/roles/" + VERIFY_ROLE, ["stg-verify"]),
  "github-sec-rules":   ("sec", "projects/darts-scorer-security/roles/" + RULES_ROLE, ["sec-rules"]),
  "github-sec-verify":  ("sec", "projects/darts-scorer-security/roles/" + VERIFY_ROLE, ["sec-verify"]),
}
# Phases (revision 4): the rules-deployer identities (the only ones with database access) are created in a separate,
# later phase, and only after the GitHub approval gates are proven (github_inspect.py report, both gates PASS).
RULES_PHASE_SAS = {"github-stg-rules", "github-sec-rules"}
def roles_for(key, phase): return [r for r in ROLES_FOR[key] if phase == "rules" or r != RULES_ROLE]
def sas_for(phase): return {k: v for k, v in SAS.items() if phase == "rules" or k not in RULES_PHASE_SAS}
GATE_MAX_AGE_H = 24

def check_gate(path):
    """Refuse the rules phase unless a fresh github_inspect.py report shows BOTH approval gates PASS."""
    import datetime
    try:
        with open(path) as f: r = json.load(f)
        taken = datetime.datetime.strptime(r["taken"], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.timezone.utc)
        rows = [tuple(x[:2]) for x in r["rows"]]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit("STOP: gate report unreadable (%s); the rules phase needs github_inspect.py output" % e.__class__.__name__)
    age = (datetime.datetime.now(datetime.timezone.utc) - taken).total_seconds() / 3600
    if age > GATE_MAX_AGE_H or age < -0.1: raise SystemExit("STOP: gate report is %.1f h old; run github_inspect.py again" % age)
    for env in ("sec-rules", "stg-rules"):
        states = [st for st, what in rows if what == "approval gate %s" % env]
        if states != ["PASS"]: raise SystemExit("STOP: approval gate %s is %s in the report; rules identities are not created" % (env, states or "missing"))
    return True

# Revision 11: the newer basic roles Admin (roles/admin) and Writer (roles/writer) are Owner/Editor counterparts
# (IAM "Roles overview"); they are treated at least as strictly as Owner/Editor (fail-closed: more findings, not fewer).
IMPERSONATION_ROLES = {"roles/admin", "roles/writer", "roles/owner", "roles/editor", "roles/iam.serviceAccountTokenCreator", "roles/iam.serviceAccountUser",
                       "roles/iam.workloadIdentityUser", "roles/iam.serviceAccountAdmin", "roles/iam.serviceAccountKeyAdmin"}
STATE_DIR = os.path.expanduser(os.environ.get("DARTS_INFRA_DIR", "~/darts-infra"))

def email(sa, env): return "%s@%s.iam.gserviceaccount.com" % (sa, PROJECTS[env][0])
def member_for(env, gh_env):
    return "principalSet://iam.googleapis.com/projects/%s/locations/global/workloadIdentityPools/%s/attribute.environment/%s" % (
        PROJECTS[env][1], POOLS[env], gh_env)
def redact(s):
    s = re.sub(r"\b(user|group|deleted:user|domain):[^\s,;\"']+", r"\1:<redacted>", str(s))
    return re.sub(r"\bserviceAccount:(?!github-)[^\s,;\"']+", "serviceAccount:<redacted>", s)   # only our github-* SAs are named

# ------------------------------------------------------------------------------------------------------------------
class Res:
    """Outcome of one gcloud call. status: OK | NOT_FOUND | DENIED | ERROR"""
    def __init__(self, status, data=None, detail=""):
        self.status, self.data, self.detail = status, data, detail
    @property
    def ok(self): return self.status == "OK"
    def __repr__(self): return "Res(%s)" % self.status

def classify(code, out, err, want_json):
    e = err or ""
    if code != 0:
        # Only explicit API status words count. Anything else (network, quota, crash, "command not found") is ERROR.
        if re.search(r"\bPERMISSION_DENIED\b|\b403\b", e):
            return Res("DENIED", detail=redact(e.strip()[:300]))
        if re.search(r"\bNOT_FOUND\b|\b404\b", e) and code == 1:
            return Res("NOT_FOUND", detail=redact(e.strip()[:300]))
        return Res("ERROR", detail=redact(err.strip()[:300]) or "exit %d" % code)
    if not want_json: return Res("OK", out)
    try: return Res("OK", json.loads(out) if out.strip() else None)
    except ValueError: return Res("ERROR", detail="unparseable output (possibly truncated)")

def testable_status(x):
    """Revision 8, shared by `plan` and owner check O4: (usable, label) for one list-testable-permissions entry.
    customRolesSupportLevel ABSENT = SUPPORTED (the API omits an enum field holding its default value). Present values
    must be exactly SUPPORTED or TESTING; NOT_SUPPORTED, null, empty, non-string or unknown values are not usable.
    onlyInPredefinedRoles / apiDisabled must be absent or a boolean; true makes the permission not usable (apiDisabled:
    the service API is off in that project, so the permission would not work yet). Anything malformed is not usable."""
    if not isinstance(x, dict) or not isinstance(x.get("name"), str): return False, "MALFORMED entry"
    if "customRolesSupportLevel" not in x: lvl, label = "SUPPORTED", "SUPPORTED (field omitted = API default)"
    else:
        lvl = x["customRolesSupportLevel"]
        if not isinstance(lvl, str) or not lvl: return False, "MALFORMED level %r" % (lvl,)
        label = lvl
    for f in ("onlyInPredefinedRoles", "apiDisabled"):
        if f in x and not isinstance(x[f], bool): return False, "MALFORMED %s %r" % (f, x[f])
    if lvl not in ("SUPPORTED", "TESTING"): return False, label if lvl == "NOT_SUPPORTED" else "UNKNOWN level %s" % lvl
    if x.get("onlyInPredefinedRoles"): return False, label + ", onlyInPredefinedRoles"
    if x.get("apiDisabled"): return False, label + ", apiDisabled"
    return True, label

def permission_support(entries, names):
    """Revision 9: shared by `plan` and owner check O4. {name: (usable, label)} for each wanted permission. Exactly one
    entry per name is required: ABSENT and DUPLICATE are not usable (even if the duplicates agree)."""
    out = {}
    for n in names:
        hits = [x for x in entries if isinstance(x, dict) and x.get("name") == n]
        if len(hits) != 1: out[n] = (False, "ABSENT" if not hits else "DUPLICATE")
        else: out[n] = testable_status(hits[0])
    return out

# Revision 15. Which service API each permission in ROLE_PERMS belongs to (the REST service that serves the resource:
# workload identity pools/providers, service accounts, keys and roles are all served by iam.googleapis.com).
# Explicit and reviewed: a permission missing here can never be deferred.
PERM_API_PREFIX = {"iam.": "iam.googleapis.com", "firebasehosting.": "firebasehosting.googleapis.com",
                   "firebasedatabase.": "firebasedatabase.googleapis.com", "firebase.": "firebase.googleapis.com",
                   "resourcemanager.": "cloudresourcemanager.googleapis.com", "serviceusage.": "serviceusage.googleapis.com"}

def perm_api(name):
    hits = [api for pre, api in PERM_API_PREFIX.items() if name.startswith(pre)]
    return max(hits, key=len) if hits else None    # longest prefix ("firebasehosting." before "firebase.")

def plan_permission_status(entries, names, enabled_now, enabled_by_plan):
    """Revision 15, `plan` only. {name: (state, label)} with state OK, DEFERRED or STOP.
    DEFERRED only when ALL hold: exactly one entry; its ONLY obstacle is apiDisabled=true (support level SUPPORTED or
    TESTING, not onlyInPredefinedRoles, well-formed); the permission's API (PERM_API_PREFIX) is NOT enabled now; and
    THIS plan enables that API in this project. apiDisabled for an API that is already enabled is a contradiction
    (STOP); apiDisabled for an API the plan does not enable is STOP. A deferred permission must be usable at apply
    time before the role is created (apply_revalidate); nothing is assumed eligible."""
    out = {}
    for n, (ok, label) in permission_support(entries, names).items():
        if ok: out[n] = ("OK", label); continue
        hits = [x for x in entries if isinstance(x, dict) and x.get("name") == n]
        if len(hits) != 1 or hits[0].get("apiDisabled") is not True:
            out[n] = ("STOP", label); continue
        ok2, label2 = testable_status(dict(hits[0], apiDisabled=False))
        api = perm_api(n)
        if not ok2: out[n] = ("STOP", label)
        elif api is None: out[n] = ("STOP", label + "; API of this permission unknown, cannot defer")
        elif api in enabled_now: out[n] = ("STOP", label + "; but %s is already enabled (contradiction)" % api)
        elif api not in enabled_by_plan: out[n] = ("STOP", label + "; %s is not enabled by this plan" % api)
        else: out[n] = ("DEFERRED", label + "; %s is enabled by this plan; revalidated at apply before the role is created" % api)
    return out

REVALIDATE_TRIES = int(os.environ.get("DARTS_REVALIDATE_TRIES", "10"))
REVALIDATE_WAIT_S = float(os.environ.get("DARTS_REVALIDATE_WAIT_S", "30"))
SLEEP = time.sleep

def apply_revalidate(g, pid, perms):
    """Revision 15, apply only: before creating a custom role, every permission must be STRICTLY usable
    (permission_support; no deferral). Re-reads up to REVALIDATE_TRIES times (API enablement propagates), waiting
    REVALIDATE_WAIT_S between reads. Returns the final support map; the caller STOPs unless all usable."""
    sup = {}
    for i in range(max(1, REVALIDATE_TRIES)):
        r = g.read("iam", "list-testable-permissions", "//cloudresourcemanager.googleapis.com/projects/" + pid, kind="list")
        if r.ok and isinstance(r.data, list):
            sup = permission_support(r.data, perms)
            if all(v[0] for v in sup.values()): return sup
        else: sup = {p: (False, "list unreadable (%s)" % r.status) for p in perms}
        if i + 1 < REVALIDATE_TRIES: SLEEP(REVALIDATE_WAIT_S)
    return sup

DENY_CATEGORIES = [("API_DISABLED", r"SERVICE_DISABLED|has not been used in project|API .* is disabled|it is disabled"),
                   ("PERMISSION_DENIED", r"\bPERMISSION_DENIED\b|\b403\b|does not have .*permission"),
                   ("SYNTAX", r"INVALID_ARGUMENT|unrecognized arguments|[Ii]nvalid (choice|value)|argument --|\b400\b"),
                   ("UNSUPPORTED_RESOURCE", r"\bNOT_FOUND\b|\b404\b|not supported|UNIMPLEMENTED"),
                   ("UNAUTHENTICATED", r"UNAUTHENTICATED|\b401\b|reauthenticat|gcloud auth login")]

def deny_category(err):
    for name, rx in DENY_CATEGORIES:
        if re.search(rx, err or ""): return name
    return "OTHER"

def parse_deny_listing(code, out, err):
    """Revision 9: classify one `gcloud iam policies list ... --kind=denypolicies --format=json` answer.
    Expected schemas (the API's ListPoliciesResponse is {"policies": [Policy...], "nextPageToken": string}; proto3 JSON
    omits an empty list, so no policies = {}):
      * JSON object whose keys are only "policies" / "nextPageToken": policies must be a list of objects that each have
        a string "name"; a non-empty nextPageToken means more pages that were NOT read -> INCOMPLETE (not a pass);
      * JSON list of such objects (gcloud's usual flattened list output);
      * no output with exit 0 AND gcloud's "Listed 0 items." notice.
    Anything else is not a pass: errors -> category (deny_category); exit 0 with no output and no notice ->
    EMPTY_UNCONFIRMED; unknown keys -> UNKNOWN_SCHEMA; other JSON or bad items -> MALFORMED.
    Returns Res(status, data=[policy ids] on OK, detail=text)."""
    if code != 0:
        e = (err or "").strip()
        return Res(deny_category(err), detail=redact(e.splitlines()[-1][:200] if e else "exit %d" % code))
    if not (out or "").strip():
        return Res("OK", [], "empty output with 'Listed 0 items.'") if re.search(r"Listed 0 items", err or "") else \
               Res("EMPTY_UNCONFIRMED", detail="exit 0 without output or 'Listed 0 items.'")
    try: d = json.loads(out)
    except ValueError: return Res("MALFORMED", detail="unparseable output")
    form = "list"
    if isinstance(d, dict):
        form = "object envelope"
        extra = sorted(set(d) - {"policies", "nextPageToken"})
        if extra: return Res("UNKNOWN_SCHEMA", detail="unexpected top-level keys: %d" % len(extra))
        if "nextPageToken" in d and not isinstance(d["nextPageToken"], str): return Res("MALFORMED", detail="nextPageToken is not a string")
        if d.get("nextPageToken"): return Res("INCOMPLETE", detail="more pages (nextPageToken present) were not read")
        d = d.get("policies", [])
    if not isinstance(d, list): return Res("MALFORMED", detail="policies are not a list")
    if any(not isinstance(x, dict) or not isinstance(x.get("name"), str) for x in d): return Res("MALFORMED", detail="policy entries without a name")
    return Res("OK", [x["name"].split("/")[-1] for x in d], "%s, %d policies" % (form, len(d)))

def deny_policies(g, num):
    """List deny policies on cloudresourcemanager.googleapis.com/projects/<NUMBER> (the documented gcloud form)."""
    code, out, err = g.runner(["iam", "policies", "list", "--attachment-point=cloudresourcemanager.googleapis.com/projects/%s" % num,
                               "--kind=denypolicies", "--format=json"])
    return parse_deny_listing(code, out, err)

class Gcloud:
    def __init__(self, runner=None): self.runner = runner or self._run
    @staticmethod
    def _run(args):
        p = subprocess.run(["gcloud"] + args, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr
    def read(self, *args, kind="any"):
        code, out, err = self.runner(list(args) + ["--format=json"])
        r = classify(code, out, err, True)
        if r.ok and kind == "list" and not isinstance(r.data, list):
            return Res("ERROR", detail="expected a JSON list")
        if r.ok and kind == "obj" and not isinstance(r.data, dict):
            return Res("ERROR", detail="expected a JSON object")
        return r
    def write(self, *args):
        for a in args:
            if PROD[0] in a or PROD[1] in a: raise SystemExit("STOP: refusing a write that names production")
        code, out, err = self.runner(list(args) + ["--quiet"])
        return classify(code, out, err, False)

# ------------------------------------------------------------------------------------------------------------------
class Report:
    """Check results. Levels: PASS, FAIL, UNVERIFIED (could not be established), INFO."""
    def __init__(self): self.rows = []
    def add(self, level, what, detail="", required=True):
        self.rows.append((level, what, redact(detail), required))
        print("  %-10s %s%s" % (level, what, (" — " + redact(detail)) if detail else ""))
    def check(self, cond, what, detail="", required=True): self.add("PASS" if cond else "FAIL", what, detail, required)
    def unverified(self, what, res, required=True):
        self.add("UNVERIFIED", what, "%s: %s" % (res.status, res.detail), required)
    def info(self, what, detail=""): self.add("INFO", what, detail, False)
    def section(self, t): print("\n=== %s ===" % t)
    def outcome(self):
        req = [r for r in self.rows if r[3]]
        if any(r[0] == "FAIL" for r in req): return 1
        if any(r[0] == "UNVERIFIED" for r in req): return 2
        return 0

# ------------------------------------------------------------------------------------------------------------------
def snapshot(g, rep, envs=("stg", "sec"), with_prod=True):
    """Read-only inventory. Returns dict; every part records its Res status so nothing missing is mistaken for absent."""
    snap = {"taken": datetime.datetime.now(datetime.timezone.utc).isoformat(), "projects": {}}
    targets = [(e,) + PROJECTS[e] for e in envs] + ([("prod",) + PROD] if with_prod else [])
    for key, pid, num in targets:
        rep.section("Inventory %s (%s)" % (key.upper(), pid))
        P = {"status": {}}; snap["projects"][key] = P
        try:
            _inventory(g, rep, key, pid, num, P)
        except (KeyError, TypeError, AttributeError, IndexError) as ex:
            for part in ("iam", "sas", "pools", "roles", "apis"): P.pop(part, None)
            P["status"]["malformed"] = repr(ex)[:200]
            rep.add("UNVERIFIED", "%s inventory: malformed/incomplete API response" % pid, repr(ex)[:200])
    return snap

def _inventory(g, rep, key, pid, num, P):
    if True:
        r = g.read("projects", "describe", pid, kind="obj")
        P["status"]["describe"] = r.status
        if not r.ok: rep.unverified("project %s readable" % pid, r); return
        rep.check(str(r.data.get("projectNumber")) == num, "%s is project number %s" % (pid, num), str(r.data.get("projectNumber")))
        parent = r.data.get("parent")
        P["parent"] = parent
        if parent:
            rep.add("UNVERIFIED", "%s has a parent %s/%s: inherited IAM is NOT inspected" % (pid, parent.get("type"), parent.get("id")), required=True)
        else:
            rep.info("%s has no parent organisation or folder (no inherited allow policies)" % pid)
        r = g.read("projects", "get-iam-policy", pid, kind="obj"); P["status"]["iam"] = r.status
        if r.ok: P["iam"] = r.data
        else: rep.unverified("%s project IAM policy" % pid, r)
        r = g.read("iam", "service-accounts", "list", "--project", pid, kind="list"); P["status"]["sas"] = r.status
        if not r.ok: rep.unverified("%s service accounts" % pid, r)
        else:
            P["sas"] = {}
            for s in r.data:
                e = s.get("email")
                if not e: rep.add("UNVERIFIED", "%s service account entry without email" % pid); continue
                ent = {"disabled": s.get("disabled", False), "description": s.get("description", "")}
                k = g.read("iam", "service-accounts", "keys", "list", "--iam-account", e, "--project", pid, "--managed-by=user", kind="list")
                ent["keys_status"] = k.status
                ent["keys"] = [{"id": x.get("name", "").split("/")[-1][:8], "created": x.get("validAfterTime"), "disabled": x.get("disabled", False)}
                               for x in (k.data or [])] if k.ok else None
                if not k.ok: rep.unverified("user-managed keys of %s" % e, k)
                p = g.read("iam", "service-accounts", "get-iam-policy", e, "--project", pid, kind="obj")
                ent["iam_status"] = p.status; ent["iam"] = p.data if p.ok else None
                if not p.ok: rep.unverified("IAM policy of service account %s" % e, p)
                P["sas"][e] = ent
        r = g.read("iam", "workload-identity-pools", "list", "--location", "global", "--project", pid, "--show-deleted", kind="list")
        P["status"]["pools"] = r.status
        if not r.ok: rep.unverified("%s Workload Identity pools" % pid, r)
        else:
            P["pools"] = {}
            for pool in r.data:
                pn = pool["name"].split("/")[-1]
                pr = g.read("iam", "workload-identity-pools", "providers", "list", "--workload-identity-pool", pn,
                            "--location", "global", "--project", pid, "--show-deleted", kind="list")
                P["pools"][pn] = {"state": pool.get("state"), "disabled": pool.get("disabled", False),
                                  "description": pool.get("description", ""), "providers_status": pr.status,
                                  "providers": {x["name"].split("/")[-1]: x for x in pr.data} if pr.ok else None}
                if not pr.ok: rep.unverified("providers of pool %s/%s" % (pid, pn), pr)
        r = g.read("iam", "roles", "list", "--project", pid, "--show-deleted", kind="list"); P["status"]["roles"] = r.status
        if not r.ok: rep.unverified("%s custom roles" % pid, r)
        else:
            P["roles"] = {}
            for ro in r.data:
                rn = ro["name"].split("/")[-1]
                d = g.read("iam", "roles", "describe", rn, "--project", pid, kind="obj")
                P["roles"][rn] = d.data if d.ok else {"_status": d.status}
                if not d.ok: rep.unverified("custom role %s/%s" % (pid, rn), d)
        d = deny_policies(g, num)
        P["status"]["deny"] = d.status
        if d.ok: P["deny"] = d.data
        else: rep.add("UNVERIFIED", "%s IAM deny policies could not be listed" % pid, "%s: %s" % (d.status, d.detail), True)
        if key == "prod": return      # revision 8: LIVE custom roles and deny policies are read too (metadata only)
        r = g.read("services", "list", "--enabled", "--project", pid, kind="list"); P["status"]["apis"] = r.status
        if r.ok: P["apis"] = sorted(x.get("config", {}).get("name") or x.get("name", "").split("/")[-1] for x in r.data)
        else: rep.unverified("%s enabled APIs" % pid, r)

def foreign_markers(key):
    out = []
    for k, (pid, num) in list(PROJECTS.items()) + [("prod", PROD)]:
        if k != key: out += [pid, num]
    return out

def analyse(snap, rep):
    """Isolation and impersonation evidence from DIRECT allow policies only."""
    rep.section("Isolation and impersonation paths (direct allow policies only)")
    for key, P in snap["projects"].items():
        pid = (PROJECTS.get(key) or PROD)[0]
        marks = foreign_markers(key)
        if "iam" not in P: rep.add("UNVERIFIED", "%s: cross-project members (IAM policy unavailable)" % pid); continue
        bad, imp = [], []
        for b in P["iam"].get("bindings", []):
            for m in b.get("members", []):
                if any(x in m for x in marks): bad.append("%s %s" % (b["role"], m))
                if b["role"] in IMPERSONATION_ROLES: imp.append("%s %s%s" % (b["role"], m, " [conditional]" if b.get("condition") else ""))
        rep.check(not bad, "%s: no project-level member from another Darts project" % pid, "; ".join(bad))
        rep.info("%s: project-level principals able to act as ANY service account here" % pid, "; ".join(imp) or "none")
        if "sas" not in P: rep.add("UNVERIFIED", "%s: service-account level impersonation (list unavailable)" % pid); continue
        for e, s in P["sas"].items():
            if s["iam"] is None: continue   # already UNVERIFIED in snapshot
            fx = [m for b in s["iam"].get("bindings", []) for m in b.get("members", []) if any(x in m for x in marks)]
            rep.check(not fx, "%s: no foreign principal may impersonate it" % e, "; ".join(fx))
        if "pools" in P:
            for pn, pool in P["pools"].items():
                if pool["providers"] is None: continue
                for prn, pr in pool["providers"].items():
                    rep.info("%s pool %s provider %s" % (pid, pn, prn), "state=%s disabled=%s issuer=%s condition=%s" % (
                        pr.get("state"), pr.get("disabled", False), pr.get("oidc", {}).get("issuerUri"), pr.get("attributeCondition")))
    P = snap["projects"].get("prod", {})
    if "pools" in P:
        active = [p for p, v in P["pools"].items() if v.get("state") == "ACTIVE"]
        rep.check(not active, "production has no active Workload Identity pool (no CI path into production)", ", ".join(active))
    else:
        rep.add("UNVERIFIED", "production Workload Identity pools (could not be listed)")
    effective_access_report(snap, rep)
    rep.info("Scope of this evidence", "direct allow policies on 3 projects and their service accounts (+ public/group/domain "
             "principals, keys, broad service accounts, deny-policy presence); EFFECTIVE access is NOT computed (group "
             "membership, Google-managed service agents' internal grants and data-plane secrets need Policy Analyzer "
             "and console checks; see IMPLEMENTATION-PLAN.md section 17)")

BROAD_ROLES = {"roles/admin", "roles/writer", "roles/owner", "roles/editor", "roles/firebase.admin", "roles/firebasedatabase.admin", "roles/firebaseauth.admin",
               "roles/firebase.sdkAdminServiceAgent", "roles/firebasehosting.admin", "roles/iam.serviceAccountAdmin",
               "roles/resourcemanager.projectIamAdmin", "roles/iam.securityAdmin"}

PRIV_ROLES = IMPERSONATION_ROLES | {"roles/iam.securityAdmin", "roles/resourcemanager.projectIamAdmin", "roles/iam.workloadIdentityPoolAdmin",
                                     "roles/iam.roleAdmin", "roles/firebase.admin", "roles/firebasedatabase.admin",
                                     "roles/firebasehosting.admin", "roles/firebaseauth.admin"}
GOOGLE_AGENT = re.compile(r"^serviceAccount:(service-\d+@gcp-sa-[a-z0-9-]+\.iam\.gserviceaccount\.com|\d+@cloudservices\.gserviceaccount\.com"
                          r"|service-\d+@[a-z0-9-]+\.iam\.gserviceaccount\.com|firebase-service-account@firebase-sa-management\.iam\.gserviceaccount\.com)$")
ACCEPTED = set()          # finding ids the owner has attested (--accept-binding), for this invocation only

def privileged_user_set(P, roles=None):
    """Revision 8: canonical, order-independent identity of the 'privileged users' finding = every (user, privileged
    role, condition) binding of the project. Replacing a user, changing a role or a condition changes the id."""
    rows = sorted({json.dumps([m, b["role"], b.get("condition")], sort_keys=True)
                   for b in (P.get("iam") or {}).get("bindings", []) if b["role"] in (PRIV_ROLES if roles is None else roles)
                   for m in b.get("members", []) if m.startswith("user:")})
    return "users:" + hashlib.sha256("\n".join(rows).encode()).hexdigest()

def finding_id(pid, scope, role, member, cond):
    return hashlib.sha256(("%s|%s|%s|%s|%s" % (pid, scope, role, member, json.dumps(cond, sort_keys=True))).encode()).hexdigest()[:12]

def kind_of(member):
    k = member.split(":", 1)[0]
    if GOOGLE_AGENT.match(member): return "google-managed service agent"
    return {"user": "user", "group": "group", "domain": "domain", "serviceAccount": "service account",
            "principalSet": "workload identity set", "principal": "workload identity"}.get(k, k)

def relevant_findings(key, pid, P):
    """Bindings relevant to CROSS-ENVIRONMENT access before privileged automation is enabled (revision 6):
    (a) group/domain principals with a privileged role (membership unknown);
    (b) conditional bindings on a privileged role (condition not evaluated);
    (c) non-human principals (service accounts, workload identities) that can impersonate service accounts or administer
        IAM at project level - an impersonation path into every service account of the project, incl. ours;
    (d) any non-owner principal on the IAM policy of an existing service account in STG/SEC (direct impersonation path);
    (e) more than one human user with privileged project roles (someone besides the owner).
    Google-managed service agents are listed separately (trusted by design, not evaluated)."""
    out, users, agents = [], set(), set()
    for b in (P.get("iam") or {}).get("bindings", []):
        r, cond = b["role"], b.get("condition")
        for m in b.get("members", []):
            k = kind_of(m)
            if k == "google-managed service agent":
                if r in PRIV_ROLES: agents.add(r)
                continue
            if r not in PRIV_ROLES: continue
            if k == "user": users.add(m)
            if k in ("group", "domain"): out.append(("a", "project", r, m, cond, "%s principal with %s; membership not expanded" % (k, r)))
            if cond: out.append(("b", "project", r, m, cond, "conditional %s for a %s (condition not evaluated)" % (r, k)))
            if k in ("service account", "workload identity set", "workload identity") and r in IMPERSONATION_ROLES:
                out.append(("c", "project", r, m, cond, "%s holds %s on the project (can impersonate every service account here)" % (k, r)))
    if len(users) > 1:
        out.append(("e", "project", "privileged-users", privileged_user_set(P), None, "%d distinct users hold privileged project roles" % len(users)))
    if key in ("stg", "sec"):
        for e, s_ in (P.get("sas") or {}).items():
            for b in (s_.get("iam") or {}).get("bindings", []):
                for m in b.get("members", []):
                    k = kind_of(m)
                    if k in ("workload identity set", "workload identity") and "/projects/%s/" % PROJECTS[key][1] in m:
                        continue   # this project's own pools (ours: exact check in verify; SEC Hosting: unchanged check)
                    if k == "google-managed service agent": continue
                    out.append(("d", e, b["role"], m, b.get("condition"), "%s may act as %s via %s" % (k, "<a service account in this project>", b["role"])))
    return [(c, finding_id(pid, sc, r, m, cond), why) for c, sc, r, m, cond, why in out], sorted(agents)

def finding_details(key, pid, P):
    """Same findings with their raw members, for the owner's private review tool only (never written to reports)."""
    rows, _ = relevant_findings(key, pid, P)
    det = []
    for b in (P.get("iam") or {}).get("bindings", []):
        for m in b.get("members", []):
            det.append(("project", b["role"], m, b.get("condition")))
    for e, s_ in (P.get("sas") or {}).items():
        for b in (s_.get("iam") or {}).get("bindings", []):
            for m in b.get("members", []): det.append((e, b["role"], m, b.get("condition")))
    by_id = {finding_id(pid, sc, r, m, c): (sc, r, m, c) for sc, r, m, c in det}
    users = sorted({m for b in (P.get("iam") or {}).get("bindings", []) if b["role"] in PRIV_ROLES for m in b.get("members", [])
                    if m.startswith("user:")})
    if len(users) > 1: by_id[finding_id(pid, "project", "privileged-users", privileged_user_set(P), None)] = ("project", "privileged", users, None)
    return [(c, fid, why, by_id.get(fid)) for c, fid, why in rows]

def effective_access_report(snap, rep):
    """Revision 5/6: indicators from direct policies, and a BLOCKING relevance gate for cross-environment access."""
    rep.section("Effective-access indicators and cross-environment relevance (direct policies; read-only)")
    for key, P in snap["projects"].items():
        pid = (PROJECTS.get(key) or PROD)[0]
        if "iam" not in P: continue
        members = [(b["role"], m, bool(b.get("condition"))) for b in P["iam"].get("bindings", []) for m in b.get("members", [])]
        pub = [m for _, m, _ in members if m in ("allUsers", "allAuthenticatedUsers")]
        if "sas" in P:
            pub += ["%s on a service account" % m for e, s_ in P["sas"].items() if s_["iam"] for b in s_["iam"].get("bindings", [])
                    for m in b.get("members", []) if m in ("allUsers", "allAuthenticatedUsers")]
        rep.check(not pub, "%s: no public principal (allUsers / allAuthenticatedUsers) in project or service-account policies" % pid, "; ".join(pub))
        found, agents = relevant_findings(key, pid, P)
        for cat, fid, why in found:
            if fid in ACCEPTED: rep.info("%s: [%s] %s" % (pid, cat, why), "id %s accepted by the owner (--accept-binding)" % fid)
            else: rep.add("UNVERIFIED", "%s: [%s] %s" % (pid, cat, why), "id %s: confirm it cannot reach another environment, then pass --accept-binding %s" % (fid, fid), True)
        if not found: rep.info("%s: no group/domain, conditional, non-human impersonation or extra-admin findings" % pid)
        if agents: rep.info("%s: Google-managed service agents hold privileged roles (trusted by design; not evaluated)" % pid, ", ".join(agents))
        if "sas" in P:
            keyed = sum(1 for s_ in P["sas"].values() if s_["keys"])
            unknown = sum(1 for s_ in P["sas"].values() if s_["keys"] is None)
            rep.info("%s: service accounts with user-managed keys" % pid, "%d of %d%s" % (keyed, len(P["sas"]), (", %d unreadable" % unknown) if unknown else ""))
        if "deny" in P: rep.info("%s: IAM deny policies" % pid, "%d" % len(P["deny"]))

def staging_key_report(snap, rep):
    rep.section("Staging credential investigation: FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING")
    P = snap["projects"].get("stg", {})
    if "sas" not in P: rep.add("UNVERIFIED", "STG service accounts could not be listed: key presence UNKNOWN"); return
    found = False
    for e, s in P["sas"].items():
        if s["keys"] is None: continue
        for k in s["keys"]:
            found = True
            roles = sorted({b["role"] for b in P.get("iam", {}).get("bindings", []) if "serviceAccount:" + e in b.get("members", [])})
            rep.add("FAIL", "user-managed key on %s" % e, "key %s… created %s disabled=%s; project roles %s" % (k["id"], k["created"], k["disabled"], roles), required=False)
    unknown = [e for e, s in P["sas"].items() if s["keys"] is None]
    if unknown: rep.add("UNVERIFIED", "keys of %d STG service account(s) could not be listed" % len(unknown), ", ".join(unknown))
    elif not found: rep.add("PASS", "verified: no user-managed service-account keys exist in darts-scorer-staging", required=False)

# ------------------------------------------------------------------------------------------------------------------
class Manifest:
    def __init__(self, path, data): self.path, self.data = path, data
    @classmethod
    def new(cls, snap):
        rid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
        d = os.path.join(STATE_DIR, "runs", rid); os.makedirs(d, mode=0o700, exist_ok=False)
        m = cls(os.path.join(d, "manifest.json"), {"run": rid, "tag": "darts-infra:" + rid, "snapshot_before": snap, "ops": [], "rollback": []})
        m.save(); return m
    @classmethod
    def load(cls, rid):
        p = os.path.join(STATE_DIR, "runs", rid, "manifest.json")
        with open(p) as f: return cls(p, json.load(f))
    def save(self):
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path))
        with os.fdopen(fd, "w") as f: json.dump(self.data, f, indent=1); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, self.path)
    def op(self, kind, target, **kw):
        for o in self.data["ops"]:
            if o["kind"] == kind and o["target"] == target and o["state"] == "done": return o
        o = {"kind": kind, "target": target, "state": "started", "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), **kw}
        self.data["ops"].append(o); self.save(); return o
    def finish(self, o, ok, detail=""):
        o["state"] = "done" if ok else "failed"; o["detail"] = detail; self.save()

def exact_perms(d): return sorted(d.get("includedPermissions", []))

def tag_in(obj): 
    m = re.search(r"darts-infra:[0-9TZ]+-[0-9a-f]{6}", json.dumps(obj or {}))
    return m.group(0) if m else None

def apply_changes(g, snap, rep, m=None, dry=True, phase="base"):
    """Plans against the CURRENT inventory `snap`; ownership is judged against the manifest's pre-run snapshot.
    Creates only what is missing. Never modifies anything that existed before this run. On resume, a resource that
    appeared after the pre-run snapshot must carry THIS run's tag, otherwise the run stops."""
    planned = []
    tag = m.data["tag"] if m else None
    before = m.data["snapshot_before"]["projects"] if m else snap["projects"]
    def adopt(kind, target, obj=None):
        """Existing now. Ours (created earlier in this run) -> record done; pre-existing -> leave; foreign -> STOP."""
        if m is None: return
        if obj is not None:
            t = tag_in(obj)
            if t != tag: raise SystemExit("STOP: %s exists but was not created by this run (tag %s); not touching it" % (target, t))
        o = m.op(kind, target, args=None, adopted=True)
        if o["state"] != "done": m.finish(o, True, "found present on resume")
    def do(kind, target, args):
        planned.append((kind, target, args))
        if dry: print("  WOULD  gcloud " + " ".join(args)); return
        o = m.op(kind, target, args=args)
        if o["state"] == "done": print("  DONE   (earlier) %s %s" % (kind, target)); return
        print("  RUN    gcloud " + " ".join(args))
        r = g.write(*args)
        m.finish(o, r.ok, r.detail)
        if not r.ok: raise SystemExit("STOP: %s %s failed (%s: %s). Manifest: %s\n"
                                      "Recovery: fix the cause, then `apply --resume %s`, or `rollback --run %s`." % (
                                      kind, target, r.status, r.detail, m.path, m.data["run"], m.data["run"]))
    testable = {}
    if phase == "rules":   # all-or-nothing: no write at all unless the base phase is complete in BOTH projects
        for key in ("stg", "sec"):
            P = snap["projects"][key]
            if not ((P.get("pools") or {}).get(POOLS[key]) or {}).get("providers", {}).get(PROVIDER):
                raise SystemExit("STOP: the base phase is not complete in %s (pool/provider missing); run it and verify first" % PROJECTS[key][0])
    for key in ("stg", "sec"):
        pid, num = PROJECTS[key]; P = snap["projects"][key]; B = before[key]
        rep.section("Changes for %s (%s)" % (key.upper(), pid))
        miss = [n for n in ("iam", "sas", "pools", "roles", "apis") if n not in P or n not in B]
        if miss: raise SystemExit("STOP: inventory of %s incomplete (%s); nothing can be planned safely" % (pid, ", ".join(miss)))
        enabled_by_plan = set()
        for api in APIS:
            if api in P["apis"]:
                if api not in B["apis"]: adopt("api_enabled", "%s:%s" % (pid, api))
            else:
                do("api_enabled", "%s:%s" % (pid, api), ["services", "enable", api, "--project", pid]); enabled_by_plan.add(api)
        r = g.read("iam", "list-testable-permissions", "//cloudresourcemanager.googleapis.com/projects/" + pid, kind="list")
        if not r.ok: raise SystemExit("STOP: cannot list custom-role-supported permissions in %s (%s)" % (pid, r.status))
        if not isinstance(r.data, list): raise SystemExit("STOP: testable-permission list of %s is malformed" % pid)
        for role in roles_for(key, phase):
            perms = ROLE_PERMS[role]
            # Revision 15: the plan is read-only, so APIs it would enable are still off and their permissions report
            # apiDisabled. plan: such permissions are DEFERRED (listed, never assumed eligible); apply: every
            # permission must be strictly usable (revalidated after the APIs were enabled) BEFORE the role is created.
            if dry:
                st = plan_permission_status(r.data, perms, set(P["apis"]), enabled_by_plan)
                bad = ["%s (%s)" % (x, st[x][1]) for x in perms if st[x][0] == "STOP"]
                if bad: raise SystemExit("STOP: not allowed in custom roles in %s: %s (report; no substitution)" % (pid, bad))
                for x in perms:
                    if st[x][0] == "DEFERRED": rep.add("DEFERRED", "%s/%s: %s" % (pid, role, x), st[x][1], required=False)
            else:
                sup = permission_support(r.data, perms)
                # wait/re-read ONLY when every obstacle is apiDisabled (propagation after enabling); a genuinely
                # unsupported, duplicate, absent or malformed permission STOPs at once
                only_api = all(ok or (lbl.endswith(", apiDisabled")) for ok, lbl in sup.values())
                if not all(v[0] for v in sup.values()) and only_api: sup = apply_revalidate(g, pid, perms)
                bad = ["%s (%s)" % (x, sup[x][1]) for x in perms if not sup[x][0]]
                if bad: raise SystemExit("STOP: before creating %s/%s: permissions not usable in custom roles after revalidation: %s "
                                         "(no substitution; the APIs this run enabled are recorded in the manifest and stay enabled, also after rollback; "
                                         "wait or fix, then `apply --resume` (re-checks again) or `rollback`)"
                                         % (pid, role, bad))
            have = P["roles"].get(role); target = "%s/%s" % (pid, role)
            if have is None:
                do("role_created", target, ["iam", "roles", "create", role, "--project", pid, "--title", role, "--stage", "GA",
                   "--description", "Darts Scorer CI, issue #10 (%s)" % (tag or "darts-infra:<run>"), "--permissions", ",".join(sorted(perms))])
                continue
            if "_status" in have or have.get("deleted"): raise SystemExit("STOP: role %s unreadable or deleted; not automatic" % target)
            if exact_perms(have) != sorted(perms): raise SystemExit("STOP: role %s exists with different permissions; not changing it" % target)
            if role in B["roles"]: rep.info("role %s pre-existing and exact; reused, never modified or removed by rollback" % target)
            else: adopt("role_created", target, have)
        pool = POOLS[key]; pv = P["pools"].get(pool); prov = None
        if pv is None:
            do("pool_created", "%s/%s" % (pid, pool), ["iam", "workload-identity-pools", "create", pool, "--location", "global", "--project", pid,
               "--display-name", "GitHub Actions " + pool, "--description", "%s (%s) only; %s" % (REPO, REPO_ID, tag or "darts-infra:<run>")])
        else:
            if pv.get("state") != "ACTIVE": raise SystemExit("STOP: pool %s/%s exists but is %s; not automatic" % (pid, pool, pv.get("state")))
            if pv.get("providers") is None: raise SystemExit("STOP: providers of %s/%s unreadable" % (pid, pool))
            if pool not in B["pools"]: adopt("pool_created", "%s/%s" % (pid, pool), pv)
            else: rep.info("pool %s/%s pre-existing; reused, never removed by rollback" % (pid, pool))
            prov = pv["providers"].get(PROVIDER)
        ptarget = "%s/%s/%s" % (pid, pool, PROVIDER)
        if prov is None:
            do("provider_created", ptarget, ["iam", "workload-identity-pools", "providers", "create-oidc", PROVIDER,
               "--workload-identity-pool", pool, "--location", "global", "--project", pid, "--issuer-uri", ISSUER,
               "--attribute-mapping", ",".join("%s=%s" % kv for kv in MAPPING.items()),
               "--attribute-condition", CONDITIONS[key], "--display-name", "GitHub OIDC", "--description", tag or "darts-infra:<run>"])
        else:
            o = prov.get("oidc", {})
            if not (prov.get("attributeCondition") == CONDITIONS[key] and prov.get("attributeMapping") == MAPPING
                    and o.get("issuerUri") == ISSUER and not o.get("allowedAudiences") and prov.get("state") == "ACTIVE" and not prov.get("disabled")):
                raise SystemExit("STOP: provider %s exists with different configuration or state; not changing it" % ptarget)
            if PROVIDER in ((B["pools"].get(pool) or {}).get("providers") or {}): rep.info("provider %s pre-existing and exact; reused" % ptarget)
            else: adopt("provider_created", ptarget, prov)
        for sa, (k2, role, envs) in sas_for(phase).items():
            if k2 != key: continue
            e = email(sa, key); cur = P["sas"].get(e)
            if cur is None:
                do("sa_created", e, ["iam", "service-accounts", "create", sa, "--project", pid, "--display-name", sa,
                   "--description", "Keyless GitHub identity for %s; no keys; %s" % ("/".join(envs), tag or "darts-infra:<run>")])
                cur = {"iam": {}, "keys": []}
            else:
                if cur["keys"] is None or cur["iam"] is None: raise SystemExit("STOP: %s keys or policy unreadable" % e)
                if cur["keys"]: raise SystemExit("STOP: %s has user-managed keys; not continuing" % e)
            bound = any(b["role"] == role and "serviceAccount:" + e in b.get("members", []) and not b.get("condition")
                        for b in P["iam"].get("bindings", []))
            if cur is not None and e in P["sas"] and e in B["sas"]:
                complete = bound and all(any(x["role"] == "roles/iam.workloadIdentityUser" and member_for(key, ge) in x.get("members", [])
                                             for x in (cur["iam"] or {}).get("bindings", [])) for ge in envs)
                if not complete:
                    raise SystemExit("STOP: %s existed before this run and would need changes; it will not be adopted or modified" % e)
                rep.info("%s pre-existing and already exactly configured (%s); nothing to do, never removed by this run's rollback" % (e, tag_in(cur) or "untagged"))
                continue
            if e in P["sas"] and e not in B["sas"]: adopt("sa_created", e, cur)
            btarget = "%s|%s|%s" % (pid, role, e)
            if not bound:
                do("project_binding_added", btarget, ["projects", "add-iam-policy-binding", pid, "--member", "serviceAccount:" + e, "--role", role, "--condition=None"])
            else: adopt("project_binding_added", btarget)
            for ge in envs:
                mem = member_for(key, ge); st = "%s|%s" % (e, mem)
                if any(b["role"] == "roles/iam.workloadIdentityUser" and mem in b.get("members", []) for b in (cur["iam"] or {}).get("bindings", [])):
                    adopt("sa_binding_added", st)
                else:
                    do("sa_binding_added", st, ["iam", "service-accounts", "add-iam-policy-binding", e, "--project", pid,
                       "--role", "roles/iam.workloadIdentityUser", "--member", mem])
    return planned

# ------------------------------------------------------------------------------------------------------------------
def inventory_diff(before, after):
    """Flat before/after comparison of two snapshots: ['stg sas.github-stg-rules: absent -> present', ...].
    Completeness is enforced separately: snapshot() reports every failed inspection as a required UNVERIFIED row
    (verify then ends BLOCKED, exit 2), and plan/apply refused to start with any such row in the before snapshot."""
    out = []
    def flat(x, pre=""):
        if isinstance(x, dict):
            r = {}
            for k, v in x.items(): r.update(flat(v, "%s.%s" % (pre, k) if pre else str(k)))
            return r
        return {pre: x}
    for key in sorted(set(before.get("projects", {})) | set(after.get("projects", {}))):
        b, a = flat(before["projects"].get(key) or {}), flat(after["projects"].get(key) or {})
        for k in sorted(set(b) | set(a)):
            if b.get(k, "<absent>") != a.get(k, "<absent>"):
                out.append("%s %s: %s -> %s" % (key, k, "absent" if k not in b else "changed", "absent" if k not in a else "present"))
    return out

def verify(g, rep, run=None, phase="rules"):
    snap = snapshot(g, rep)
    before = run.data["snapshot_before"] if run else None
    if run:
        run.data["snapshot_after"] = snap
        run.data["inventory_diff"] = inventory_diff(before, snap)
        run.save()
        rep.section("Inventory before -> after (run %s)" % run.data["run"])
        for line in run.data["inventory_diff"]:
            rep.info(line)
    for key in ("stg", "sec"):
        pid, num = PROJECTS[key]; P = snap["projects"][key]
        rep.section("Exact verification %s (%s)" % (key.upper(), pid))
        if "pools" in P:
            want_pools = {POOLS[key]: {PROVIDER}}
            if key == "sec": want_pools[SEC_EXISTING["pool"]] = {SEC_EXISTING["provider"]}
            active = {p: v for p, v in P["pools"].items() if v.get("state") == "ACTIVE"}
            rep.check(set(active) == set(want_pools), "active pools exactly %s" % sorted(want_pools), "found %s" % sorted(active))
            for pn, provs in want_pools.items():
                pv = active.get(pn)
                if not pv: continue
                if pv["providers"] is None: rep.add("UNVERIFIED", "providers of %s" % pn); continue
                act = {k: v for k, v in pv["providers"].items() if v.get("state") == "ACTIVE" and not v.get("disabled")}
                rep.check(set(act) == provs, "pool %s active providers exactly %s" % (pn, sorted(provs)), "found %s" % sorted(act))
            pr = ((active.get(POOLS[key]) or {}).get("providers") or {}).get(PROVIDER)
            if pr:
                o = pr.get("oidc", {})
                rep.check(pr.get("attributeCondition") == CONDITIONS[key], "provider %s condition exact" % POOLS[key])
                rep.check(pr.get("attributeMapping") == MAPPING, "provider %s attribute mapping exact" % POOLS[key], json.dumps(pr.get("attributeMapping")))
                rep.check(o.get("issuerUri") == ISSUER, "provider %s issuer %s" % (POOLS[key], ISSUER), str(o.get("issuerUri")))
                rep.check(not o.get("allowedAudiences"), "provider %s audience = default (its own resource name)" % POOLS[key], str(o.get("allowedAudiences")))
                rep.check(pr.get("state") == "ACTIVE" and not pr.get("disabled"), "provider %s enabled" % POOLS[key])
            if key == "sec":
                ex = ((active.get(SEC_EXISTING["pool"]) or {}).get("providers") or {}).get(SEC_EXISTING["provider"])
                rep.check(bool(ex) and ex.get("attributeCondition") == SEC_EXISTING["condition"], "existing SEC Hosting provider condition unchanged")
                if before:
                    b0 = (((before["projects"]["sec"].get("pools") or {}).get(SEC_EXISTING["pool"]) or {}).get("providers") or {}).get(SEC_EXISTING["provider"])
                    strip = lambda d: {k: v for k, v in (d or {}).items() if k not in ("etag", "updateTime")}
                    rep.check(strip(b0) == strip(ex), "existing SEC Hosting provider identical to the pre-run snapshot")
        else: rep.add("UNVERIFIED", "%s pools/providers" % pid)
        if "roles" in P:
            for role in roles_for(key, phase):
                perms = ROLE_PERMS[role]; d = P["roles"].get(role)
                if d is None: rep.check(False, "custom role %s present" % role); continue
                if "_status" in d: rep.add("UNVERIFIED", "custom role %s" % role); continue
                got = exact_perms(d)
                rep.check(got == sorted(perms) and not d.get("deleted") and d.get("stage") == "GA", "custom role %s permissions exact, GA, not deleted" % role,
                          "extra %s missing %s" % (sorted(set(got) - set(perms)), sorted(set(perms) - set(got))))
        else: rep.add("UNVERIFIED", "%s custom roles" % pid)
        if "iam" in P and "sas" in P:
            sas_here = dict((email(s, key), v) for s, v in sas_for(phase).items() if v[0] == key)
            if phase == "base":
                for s_ in RULES_PHASE_SAS:
                    if SAS[s_][0] == key: rep.check(email(s_, key) not in P["sas"], "%s absent until the rules phase" % email(s_, key))
            if key == "sec": sas_here[SEC_EXISTING["sa"]] = ("sec", SEC_EXISTING["role"], None)
            for e, (_, role, envs) in sas_here.items():
                got = sorted((b["role"], json.dumps(b.get("condition"), sort_keys=True)) for b in P["iam"].get("bindings", [])
                             if "serviceAccount:" + e in b.get("members", []))
                rep.check(got == [(role, "null")], "%s project roles exactly [%s], unconditional" % (e, role), str(got))
                s = P["sas"].get(e)
                if s is None: rep.check(False, "%s exists" % e); continue
                rep.check(not s["disabled"], "%s enabled" % e)
                if s["keys"] is None: rep.add("UNVERIFIED", "%s keys" % e)
                else: rep.check(s["keys"] == [], "%s has no user-managed keys" % e, str(len(s["keys"])))
                if s["iam"] is None: rep.add("UNVERIFIED", "%s impersonation policy" % e); continue
                binds = sorted((b["role"], m, json.dumps(b.get("condition"), sort_keys=True)) for b in s["iam"].get("bindings", []) for m in b.get("members", []))
                if envs is None:
                    rep.info("existing %s impersonation bindings (unchanged by this tool)" % e, redact(str(binds)))
                    if before:
                        b0 = before["projects"]["sec"]["sas"].get(e, {}).get("iam")
                        rep.check(b0 is not None and sorted((b["role"], m, json.dumps(b.get("condition"), sort_keys=True))
                                  for b in b0.get("bindings", []) for m in b.get("members", [])) == binds,
                                  "existing %s impersonation bindings identical to the pre-run snapshot" % e)
                else:
                    want = sorted(("roles/iam.workloadIdentityUser", member_for(key, ge), "null") for ge in envs)
                    rep.check(binds == want, "%s impersonable ONLY by %s" % (e, envs), redact(str(binds)))
        else: rep.add("UNVERIFIED", "%s IAM and service accounts" % pid)
    analyse(snap, rep)
    return snap

# ------------------------------------------------------------------------------------------------------------------
def rollback(g, rep, m, dry=True):
    """Reverse ONLY this run's changes, newest first. Pre-existing resources are never touched."""
    tag = m.data["tag"]; before = m.data["snapshot_before"]["projects"]
    todo = [o for o in reversed(m.data["ops"]) if o["state"] in ("done", "started", "failed")]
    def pre_existing_binding(o):
        if o["kind"] == "project_binding_added":
            pid, role, e = o["target"].split("|"); key = [k for k, v in PROJECTS.items() if v[0] == pid][0]
            return any(b["role"] == role and "serviceAccount:" + e in b.get("members", []) for b in before[key]["iam"].get("bindings", []))
        e, mem = o["target"].split("|"); key = "stg" if "darts-scorer-staging" in e else "sec"
        pol = (before[key]["sas"].get(e) or {}).get("iam") or {}
        return any(b["role"] == "roles/iam.workloadIdentityUser" and mem in b.get("members", []) for b in pol.get("bindings", []))
    for o in todo:
        k, t = o["kind"], o["target"]
        done = any(r["target"] == t and r["kind"] == k and r["state"] == "done" for r in m.data["rollback"])
        if done: print("  DONE   (earlier) undo %s %s" % (k, t)); continue
        args, guard = None, None
        if k == "project_binding_added":
            pid, role, e = t.split("|")
            if pre_existing_binding(o): rep.info("binding existed before the run; left in place", t); continue
            args = ["projects", "remove-iam-policy-binding", pid, "--member", "serviceAccount:" + e, "--role", role, "--condition=None"]
        elif k == "sa_binding_added":
            e, mem = t.split("|"); pid = e.split("@")[1].split(".")[0]
            if pre_existing_binding(o): rep.info("binding existed before the run; left in place", t); continue
            args = ["iam", "service-accounts", "remove-iam-policy-binding", e, "--project", pid, "--role", "roles/iam.workloadIdentityUser", "--member", mem]
        elif k == "sa_created":
            pid = t.split("@")[1].split(".")[0]
            guard = g.read("iam", "service-accounts", "describe", t, "--project", pid, kind="obj")
            args = ["iam", "service-accounts", "delete", t, "--project", pid]
        elif k == "provider_created":
            pid, pool, prov = t.split("/")
            guard = g.read("iam", "workload-identity-pools", "providers", "describe", prov, "--workload-identity-pool", pool, "--location", "global", "--project", pid, kind="obj")
            args = ["iam", "workload-identity-pools", "providers", "delete", prov, "--workload-identity-pool", pool, "--location", "global", "--project", pid]
        elif k == "pool_created":
            pid, pool = t.split("/")
            guard = g.read("iam", "workload-identity-pools", "describe", pool, "--location", "global", "--project", pid, kind="obj")
            args = ["iam", "workload-identity-pools", "delete", pool, "--location", "global", "--project", pid]
        elif k == "role_created":
            pid, role = t.split("/")
            guard = g.read("iam", "roles", "describe", role, "--project", pid, kind="obj")
            args = ["iam", "roles", "delete", role, "--project", pid]
        elif k == "api_enabled":
            rep.info("API enabled by this run is left enabled (harmless; disable manually if wanted)", t); continue
        if guard is not None:
            if guard.status == "NOT_FOUND": rep.info("not present (never created or already removed)", t); continue
            if not guard.ok: raise SystemExit("STOP: cannot confirm ownership of %s (%s); not touching it" % (t, guard.status))
            if tag not in json.dumps(guard.data):
                raise SystemExit("STOP: %s does not carry this run's tag %s; it is not ours to remove" % (t, tag))
            if guard.data.get("deleted") or guard.data.get("state") == "DELETED": rep.info("already deleted", t); continue
        if dry: print("  WOULD  gcloud " + " ".join(args)); continue
        r = {"kind": k, "target": t, "state": "started"}; m.data["rollback"].append(r); m.save()
        res = g.write(*args)
        r["state"] = "done" if res.ok or res.status == "NOT_FOUND" else "failed"; r["detail"] = res.detail; m.save()
        if r["state"] == "failed": raise SystemExit("STOP: undo of %s failed (%s). Re-run rollback after fixing." % (t, res.status))
        print("  UNDONE %s %s" % (k, t))

# ------------------------------------------------------------------------------------------------------------------
def main(argv=None, g=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["inspect", "plan", "apply", "verify", "rollback", "rollback-plan"])
    ap.add_argument("--resume"); ap.add_argument("--run"); ap.add_argument("--yes", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--phase", choices=["base", "rules"], help="plan/apply/verify: base first; rules only after the approval gates PASS")
    ap.add_argument("--gate-report", help="apply --phase rules: fresh github_inspect.py report (both approval gates PASS)")
    ap.add_argument("--accept-binding", action="append", default=[], metavar="ID",
                    help="owner attests that this cross-environment finding (id printed by inspect) cannot reach another environment")
    a = ap.parse_args(argv); g = g or Gcloud(); rep = Report()
    if a.mode in ("plan", "apply", "verify") and not a.phase: ap.error("--phase base|rules is required for " + a.mode)
    ACCEPTED.clear(); ACCEPTED.update(x.strip().lower() for x in a.accept_binding)
    if a.mode == "apply" and a.phase == "rules":
        if not a.resume: ap.error("apply --phase rules continues the base run: --resume <run id>")
        if not a.gate_report: ap.error("apply --phase rules needs --gate-report <github_inspect.py report>")
        check_gate(a.gate_report)
    if a.mode in ("inspect", "plan", "apply"):
        snap = snapshot(g, rep); analyse(snap, rep); staging_key_report(snap, rep)
        blocked = [r for r in rep.rows if r[0] == "UNVERIFIED" and r[3]]
        if a.mode == "inspect":
            print("\nResult: %d FAIL, %d UNVERIFIED (required)" % (sum(r[0] == "FAIL" and r[3] for r in rep.rows), len(blocked)))
            return rep.outcome()
        if blocked:
            print("\nBLOCKED: %d required inspection(s) could not be completed; nothing will be planned or changed." % len(blocked)); return 2
        if a.mode == "plan":
            p = apply_changes(g, snap, rep, dry=True, phase=a.phase)
            nd = sum(1 for r in rep.rows if r[0] == "DEFERRED")
            print("\nPlan: %d change(s). Nothing was changed." % len(p))
            if nd: print("Deferred validation: %d permission(s) report apiDisabled only because this plan enables their API; "
                         "apply re-checks them after enabling it and STOPs before creating the role unless all are usable." % nd)
            return 0
        if not a.yes and input("Type APPLY to make these changes in darts-scorer-staging and darts-scorer-security: ") != "APPLY":
            raise SystemExit("not confirmed")
        m = Manifest.load(a.resume) if a.resume else Manifest.new(snap)
        print("Manifest: %s (keep it; rollback needs it)" % m.path)
        m.data.setdefault("phases", []).append(a.phase); m.save()
        apply_changes(g, snap, rep, m=m, dry=False, phase=a.phase)
        print("\nApplied (%s phase). Now run: python3 darts_infra.py verify --phase %s --run %s" % (a.phase, a.phase, m.data["run"])); return 0
    if a.mode == "verify":
        verify(g, rep, Manifest.load(a.run) if a.run else None, phase=a.phase)
        o = rep.outcome(); print("\nVerify result: %s" % {0: "PASS", 1: "FAIL", 2: "BLOCKED (unverified items)"}[o]); return o
    m = Manifest.load(a.run or "")
    if a.mode == "rollback-plan": rollback(g, rep, m, dry=True); return 0
    if not a.yes and input("Type ROLLBACK to remove what run %s created: " % m.data["run"]) != "ROLLBACK": raise SystemExit("not confirmed")
    rollback(g, rep, m, dry=False)
    print("\nRollback complete. Note: access tokens issued before (max 10 minutes) stay valid until they expire."); return 0

if __name__ == "__main__":
    sys.exit(main())
