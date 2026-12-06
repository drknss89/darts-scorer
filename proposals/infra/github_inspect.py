#!/usr/bin/env python3
"""
Darts Scorer: READ-ONLY GitHub inspection (issue #10, Phase 1). Replaces github-settings.sh (its `apply` part is
withdrawn until a later, separately approved phase).

Run by Ryan where `gh` is logged in as drknss89 (e.g. Cloud Shell: `gh auth login`, then afterwards `gh auth logout`):
    python3 github_inspect.py            prints the report and writes a private JSON snapshot
                                         (~/darts-github-snapshots/<time>.json, folder 0700, file 0600)
Only GET requests are made (enforced below). No secret VALUES exist in these APIs and none are requested; no token is
read or printed. Every answer is classified:
    PRESENT / ABSENT  verified from a complete, well-formed answer (all pages)
    DENIED            the API refused (401/403): nothing can be concluded
    UNVERIFIED        any other failure, malformed or incomplete answer: nothing can be concluded
Exit code: 0 everything verified, 2 something DENIED/UNVERIFIED (the report says what).
The snapshot is the baseline that any future settings change must diff against and restore from.
"""
import datetime, json, os, re, subprocess, sys, tempfile

REPO = "drknss89/darts-scorer"; REPO_ID = 1447799420; OWNER = "drknss89"
STAGING_SECRET = "FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING"
SNAP_DIR = os.path.expanduser(os.environ.get("DARTS_GH_SNAP_DIR", "~/darts-github-snapshots"))

class Ans:
    def __init__(s, state, data=None, detail=""): s.state, s.data, s.detail = state, data, detail
    ok = property(lambda s: s.state == "OK")

def gh_runner(path):
    p = subprocess.run(["gh", "api", "-X", "GET", "-H", "Accept: application/vnd.github+json", path], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr

class GH:
    def __init__(self, runner=gh_runner): self.runner = runner
    def get(self, path):
        if not re.fullmatch(r"[A-Za-z0-9_./?=&%-]+", path): return Ans("UNVERIFIED", detail="unsafe path")
        code, out, err = self.runner(path)
        if code != 0:
            m = re.search(r"\(HTTP (\d{3})\)", err or "")
            st = int(m.group(1)) if m else None
            if st in (401, 403): return Ans("DENIED", detail="HTTP %d" % st)
            if st == 404: return Ans("NOT_FOUND", detail="HTTP 404")
            return Ans("UNVERIFIED", detail=("HTTP %s" % st) if st else "gh failed")
        try: return Ans("OK", json.loads(out))
        except ValueError: return Ans("UNVERIFIED", detail="unparseable answer")
    def pages(self, path, key=None):
        """All pages (per_page=100). Any failed or malformed page -> the whole list is not OK."""
        items, page = [], 1
        while True:
            a = self.get("%s%sper_page=100&page=%d" % (path, "&" if "?" in path else "?", page))
            if not a.ok: return a
            chunk = a.data.get(key) if key else a.data
            if not isinstance(chunk, list): return Ans("UNVERIFIED", detail="malformed list")
            if key and "total_count" in a.data and not isinstance(a.data["total_count"], int): return Ans("UNVERIFIED", detail="malformed total")
            items += chunk
            if len(chunk) < 100:
                if key and isinstance(a.data.get("total_count"), int) and a.data["total_count"] != len(items):
                    return Ans("UNVERIFIED", detail="incomplete: %d of %d" % (len(items), a.data["total_count"]))
                return Ans("OK", items)
            page += 1
            if page > 100: return Ans("UNVERIFIED", detail="too many pages")

class Report:
    def __init__(self): self.rows = []; self.snap = {}
    def sec(self, t): print("\n=== %s ===" % t)
    def line(self, state, what, detail=""):
        self.rows.append((state, what, detail)); print("  %-11s %s%s" % (state, what, (" — " + detail) if detail else ""))
    def bad(self, what, a): self.line(a.state if a.state in ("DENIED", "UNVERIFIED") else "UNVERIFIED", what, a.detail)

GATES = {"sec-rules": "security-hardening-v1", "stg-rules": "staging/security-hardening-v1"}
OWNER_ID = 93632931

def approval_gate_problems(name, ent):
    """Revision 3: the approval gate of a rules environment must be exactly: required reviewer drknss89 (and nobody
    else, so no automation account can approve), no admin bypass, custom branch policy with exactly its one branch.
    None of the GitHub data is trusted further than this read; incomplete data is a problem, never a pass."""
    p = []
    if ent is None: return ["environment %s missing" % name]
    rules = ent.get("protection_rules") or []
    rev = [r for r in rules if r.get("type") == "required_reviewers"]
    if len(rev) != 1: p.append("no required-reviewers rule")
    else:
        who = [(x.get("type"), (x.get("reviewer") or {}).get("id")) for x in rev[0].get("reviewers") or []]
        if who != [("User", OWNER_ID)]: p.append("reviewers must be exactly drknss89, found %s" % who)
    if ent.get("can_admins_bypass") is not False: p.append("admin bypass is not off")
    dbp = ent.get("deployment_branch_policy") or {}
    if not (dbp.get("custom_branch_policies") is True and dbp.get("protected_branches") is False): p.append("branch policy is not custom")
    if ent.get("branch_policies") != [GATES[name]]: p.append("branch policies %r, want [%r]" % (ent.get("branch_policies"), GATES[name]))
    return p

def run(g, rep):
    # ---- repository and caller
    rep.sec("Repository and the identity running this inspection")
    a = g.get("repos/" + REPO)
    if not a.ok: rep.bad("repository", a); return rep
    d = a.data; rep.snap["repo"] = {k: d.get(k) for k in ("id", "full_name", "visibility", "default_branch", "permissions", "allow_forking")}
    if d.get("id") != REPO_ID: rep.line("UNVERIFIED", "unexpected repository id", str(d.get("id"))); return rep
    me = g.get("user")
    who = me.data.get("login") if me.ok else None
    rep.line("PRESENT" if who else "UNVERIFIED", "signed in as", str(who))
    admin = bool((d.get("permissions") or {}).get("admin"))
    rep.line("PRESENT" if admin else "UNVERIFIED", "caller has admin on the repository (needed to see settings)", str(admin))
    if who != OWNER: rep.line("UNVERIFIED", "run this as %s, the owner; results below may be incomplete" % OWNER)

    # ---- collaborators and pending invitations
    rep.sec("Collaborators (direct and outside) and pending invitations")
    c = g.pages("repos/%s/collaborators?affiliation=all" % REPO)
    if c.ok:
        rep.snap["collaborators"] = [{"login": x.get("login"), "role": x.get("role_name"), "permissions": x.get("permissions")} for x in c.data]
        for x in rep.snap["collaborators"]: rep.line("PRESENT", "collaborator %s" % x["login"], "role=%s" % x["role"])
    else: rep.bad("collaborators", c)
    i = g.pages("repos/%s/invitations" % REPO)
    if i.ok:
        rep.snap["invitations"] = [{"invitee": (x.get("invitee") or {}).get("login"), "permissions": x.get("permissions")} for x in i.data]
        rep.line("PRESENT" if i.data else "ABSENT", "pending invitations", ", ".join("%s (%s)" % (x["invitee"], x["permissions"]) for x in rep.snap["invitations"]) or "none")
    else: rep.bad("pending invitations", i)

    # ---- rulesets and classic branch protection
    rep.sec("Rulesets and branch protection")
    r = g.pages("repos/%s/rulesets?includes_parents=true" % REPO)
    if r.ok:
        rep.snap["rulesets"] = []
        for x in r.data:
            dd = g.get("repos/%s/rulesets/%s" % (REPO, x.get("id")))
            if not dd.ok: rep.bad("ruleset %s details" % x.get("name"), dd); rep.snap["rulesets"].append({"id": x.get("id"), "_state": dd.state}); continue
            rep.snap["rulesets"].append(dd.data)
            rep.line("PRESENT", "ruleset %s" % dd.data.get("name"), "enforcement=%s rules=%s bypass=%s" % (
                dd.data.get("enforcement"), [y.get("type") for y in dd.data.get("rules", [])], [(y.get("actor_type"), y.get("actor_id"), y.get("bypass_mode")) for y in dd.data.get("bypass_actors", [])]))
        if not r.data: rep.line("ABSENT", "rulesets", "none configured")
    else: rep.bad("rulesets", r)
    b = g.pages("repos/%s/branches?protected=true" % REPO)
    if b.ok:
        rep.snap["protected_branches"] = {}
        for x in b.data:
            p = g.get("repos/%s/branches/%s/protection" % (REPO, x.get("name")))
            rep.snap["protected_branches"][x.get("name")] = p.data if p.ok else {"_state": p.state}
            if p.ok: rep.line("PRESENT", "classic protection on %s" % x.get("name"))
            else: rep.bad("classic protection on %s" % x.get("name"), p)
        if not b.data: rep.line("ABSENT", "branches with classic protection or rules applied", "none")
    else: rep.bad("protected branches", b)

    # ---- environments, their protection, branch policies and secret names
    rep.sec("Deployment environments")
    e = g.pages("repos/%s/environments" % REPO, "environments")
    env_names = []
    if e.ok:
        rep.snap["environments"] = {}
        for x in e.data:
            n = x.get("name"); env_names.append(n)
            ent = {"protection_rules": x.get("protection_rules"), "deployment_branch_policy": x.get("deployment_branch_policy"),
                   "can_admins_bypass": x.get("can_admins_bypass")}
            if (x.get("deployment_branch_policy") or {}).get("custom_branch_policies"):
                bp = g.pages("repos/%s/environments/%s/deployment-branch-policies" % (REPO, n), "branch_policies")
                ent["branch_policies"] = [y.get("name") for y in bp.data] if bp.ok else {"_state": bp.state}
                if not bp.ok: rep.bad("branch policies of %s" % n, bp)
            rep.snap["environments"][n] = ent
            rep.line("PRESENT", "environment %s" % n, "rules=%s branches=%s" % ([y.get("type") for y in x.get("protection_rules") or []], ent.get("branch_policies", ent["deployment_branch_policy"])))
        if not e.data: rep.line("ABSENT", "environments", "none")
        for n in GATES:   # only meaningful after G1; before that ABSENT is expected
            pr = approval_gate_problems(n, rep.snap["environments"].get(n))
            rep.line("PASS" if not pr else "FAIL", "approval gate %s" % n, "; ".join(pr) or "reviewer drknss89 only, no admin bypass, branch %s only" % GATES[n])
    else: rep.bad("environments", e)

    # ---- secret and variable NAMES (values are never returned by GitHub)
    rep.sec("Secret and variable names (never values)")
    found_staging, staging_known = [], True
    def names(path, key, label):
        nonlocal staging_known
        a = g.pages(path, key)
        if not a.ok: rep.bad(label, a); staging_known = False; return
        lst = [{"name": x.get("name"), "updated_at": x.get("updated_at")} for x in a.data]
        rep.snap.setdefault("secret_names", {})[label] = lst
        rep.line("PRESENT" if lst else "ABSENT", label, ", ".join("%s (updated %s)" % (x["name"], x["updated_at"]) for x in lst) or "none")
        if any(x["name"] == STAGING_SECRET for x in lst): found_staging.append(label)
    names("repos/%s/actions/secrets" % REPO, "secrets", "repository Actions secrets")
    names("repos/%s/dependabot/secrets" % REPO, "secrets", "repository Dependabot secrets")
    names("repos/%s/codespaces/secrets" % REPO, "secrets", "repository Codespaces secrets")
    if e.ok:
        for n in env_names: names("repos/%s/environments/%s/secrets" % (REPO, n), "secrets", "environment %s secrets" % n)
    else: staging_known = False
    v = g.pages("repos/%s/actions/variables" % REPO, "variables")
    if v.ok: rep.line("PRESENT" if v.data else "ABSENT", "repository variable names", ", ".join(x.get("name", "?") for x in v.data) or "none")
    else: rep.bad("repository variables", v)

    rep.sec("Existing staging credential: secret %s" % STAGING_SECRET)
    if found_staging: rep.line("PRESENT", "secret name exists", "; ".join(found_staging))
    elif staging_known: rep.line("ABSENT", "secret name exists nowhere in this repository (all lists complete)")
    else: rep.line("UNVERIFIED", "at least one secret list could not be read; presence UNKNOWN")
    rep.line("UNVERIFIED", "matching Google key", "GitHub cannot show it; checked by darts_infra.py inspect in Cloud Shell")

    # ---- deploy keys, webhooks, Actions settings, Pages
    rep.sec("Deploy keys, webhooks, Actions and Pages settings")
    k = g.pages("repos/%s/keys" % REPO)
    if k.ok:
        rep.snap["deploy_keys"] = [{"id": x.get("id"), "title": x.get("title"), "read_only": x.get("read_only"), "created_at": x.get("created_at")} for x in k.data]
        rep.line("PRESENT" if k.data else "ABSENT", "deploy keys", ", ".join("%s read_only=%s" % (x["title"], x["read_only"]) for x in rep.snap["deploy_keys"]) or "none")
    else: rep.bad("deploy keys", k)
    h = g.pages("repos/%s/hooks" % REPO)
    if h.ok:
        rep.snap["webhooks"] = [{"id": x.get("id"), "host": re.sub(r"^https?://([^/]+).*$", r"\1", (x.get("config") or {}).get("url", "")), "events": x.get("events"), "active": x.get("active")} for x in h.data]
        rep.line("PRESENT" if h.data else "ABSENT", "webhooks (host only)", ", ".join(x["host"] for x in rep.snap["webhooks"]) or "none")
    else: rep.bad("webhooks", h)
    for path, label in (("repos/%s/actions/permissions" % REPO, "Actions permissions"),
                        ("repos/%s/actions/permissions/workflow" % REPO, "default GITHUB_TOKEN permissions (can it approve PRs?)"),
                        ("repos/%s/pages" % REPO, "GitHub Pages source")):
        a = g.get(path)
        if a.ok: rep.snap[label] = a.data; rep.line("PRESENT", label, json.dumps({k: a.data.get(k) for k in ("enabled", "allowed_actions", "default_workflow_permissions", "can_approve_pull_request_reviews", "source", "build_type", "html_url") if k in a.data}))
        elif a.state == "NOT_FOUND" and "pages" in path: rep.line("ABSENT", label)
        else: rep.bad(label, a)

    # ---- GitHub Apps installed on the owner's account
    rep.sec("GitHub Apps installed on %s (installation permissions act as the app itself)" % OWNER)
    ins = g.pages("user/installations", "installations")
    if ins.ok:
        rep.snap["installations"] = []
        for x in ins.data:
            ent = {"id": x.get("id"), "app_slug": x.get("app_slug"), "repository_selection": x.get("repository_selection"),
                   "permissions": x.get("permissions"), "suspended_at": x.get("suspended_at")}
            if x.get("repository_selection") == "selected":
                rr = g.pages("user/installations/%s/repositories" % x.get("id"), "repositories")
                ent["repositories"] = [y.get("full_name") for y in rr.data] if rr.ok else {"_state": rr.state}
                if not rr.ok: rep.bad("repositories of %s" % x.get("app_slug"), rr)
            rep.snap["installations"].append(ent)
            perms = ent["permissions"] or {}
            flag = " ADMINISTRATION=%s" % perms["administration"] if "administration" in perms else ""
            rep.line("PRESENT", "app %s" % ent["app_slug"], "repos=%s%s permissions=%s" % (
                ent.get("repositories", "all"), flag, ",".join("%s:%s" % kv for kv in sorted(perms.items()))))
        if not ins.data: rep.line("ABSENT", "installed apps", "none")
    else: rep.bad("installed GitHub Apps", ins)
    rep.line("UNVERIFIED", "apps AUTHORISED to act as %s (user tokens)" % OWNER,
             "no API lists these; check github.com/settings/apps/authorizations by hand")
    return rep

def save(rep):
    os.makedirs(SNAP_DIR, mode=0o700, exist_ok=True); os.chmod(SNAP_DIR, 0o700)
    t = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    fd, tmp = tempfile.mkstemp(dir=SNAP_DIR)
    with os.fdopen(fd, "w") as f: json.dump({"taken": t, "repo": REPO, "rows": rep.rows, "snapshot": rep.snap}, f, indent=1)
    path = os.path.join(SNAP_DIR, t + ".json"); os.replace(tmp, path); return path

def main(runner=gh_runner, write=True):
    rep = run(GH(runner), Report())
    n = sum(1 for r in rep.rows if r[0] in ("DENIED", "UNVERIFIED") and not r[1].startswith(("matching Google key", "apps AUTHORISED")))
    if write: print("\nSnapshot (private, do not post): %s" % save(rep))
    print("Result: %s" % ("all verified" if n == 0 else "%d item(s) DENIED/UNVERIFIED: nothing can be concluded about them" % n))
    return 0 if n == 0 else 2

if __name__ == "__main__":
    sys.exit(main())
