"""In-memory stand-in for the parts of gcloud that darts_infra.py uses (tests only).
Faults: self.faults = [(substring_of_command, (code, stdout, stderr))]; self.crash_after = N raises after N writes."""
import copy, json, re

class Crash(Exception): pass

def nf(what): return (1, "", "ERROR: (gcloud) NOT_FOUND: %s was not found." % what)

class FakeCloud:
    def __init__(self):
        self.p = {}
        for pid, num in (("darts-scorer-staging", "743665199590"), ("darts-scorer-security", "77242497342"), ("darts-scorer-c9db4", "1060133831533")):
            self.p[pid] = {"num": num, "parent": None, "iam": {"bindings": [{"role": "roles/owner", "members": ["user:owner.person@gmail.com"]}], "etag": "x"},
                           "sas": {}, "pools": {}, "roles": {}, "apis": {"iam.googleapis.com", "firebase.googleapis.com"}}
        sec = self.p["darts-scorer-security"]
        e = "github-security-deployer@darts-scorer-security.iam.gserviceaccount.com"
        sec["sas"][e] = {"description": "", "disabled": False, "keys": [],
                         "iam": {"bindings": [{"role": "roles/iam.workloadIdentityUser", "members": [
                             "principalSet://iam.googleapis.com/projects/77242497342/locations/global/workloadIdentityPools/github-actions-security/attribute.repository_id/1447799420"]}]}}
        sec["iam"]["bindings"].append({"role": "roles/firebasehosting.admin", "members": ["serviceAccount:" + e]})
        sec["pools"]["github-actions-security"] = {"state": "ACTIVE", "description": "", "providers": {"github-actions": {
            "name": "projects/77242497342/locations/global/workloadIdentityPools/github-actions-security/providers/github-actions",
            "state": "ACTIVE", "attributeCondition": "assertion.repository_id == '1447799420' && assertion.ref == 'refs/heads/security-hardening-v1' && assertion.event_name == 'push'",
            "attributeMapping": {"google.subject": "assertion.sub", "attribute.repository_id": "assertion.repository_id"},
            "oidc": {"issuerUri": "https://token.actions.githubusercontent.com"}}}}
        self.faults = []; self.writes = []; self.crash_after = None
        self.testable_unsupported = set()
        # revision 15: realistic list-testable-permissions. api_disabled: {permission: api}; the entry carries
        # apiDisabled=true while that API is not enabled in the project (stale_reads more reads after enabling it);
        # omit_supported: omit customRolesSupportLevel when SUPPORTED (real API shape).
        self.api_disabled, self.stale_reads, self.omit_supported, self.testable_reads = {}, 0, False, []

    # --------------------------------------------------------------------------------------------------------
    def __call__(self, args):
        cmd = " ".join(args)
        for sub, res in self.faults:
            if sub in cmd: return res
        a = [x for x in args if x not in ("--format=json", "--quiet")]
        opt = lambda k: a[a.index(k) + 1] if k in a else None
        is_write = any(w in a for w in ("create", "create-oidc", "enable", "add-iam-policy-binding", "remove-iam-policy-binding", "delete"))
        if is_write:
            if self.crash_after is not None and len(self.writes) >= self.crash_after: raise Crash("interrupted")
            self.writes.append(cmd)
        pid = opt("--project")
        try:
            return self._dispatch(a, opt, pid)
        except KeyError as ex:
            return nf(str(ex))

    def _dispatch(self, a, opt, pid):
        J = lambda o: (0, json.dumps(o), "")
        if a[:3] == ["iam", "policies", "list"]:
            num = [x for x in a if x.startswith("--attachment-point=")][0].split("/")[-1]
            pid = next(p for p, v in self.p.items() if v["num"] == num)
            mode = getattr(self, "deny_mode", {}).get(pid)
            if mode: return mode                                   # (code, stdout, stderr) as observed in real gcloud
            if ("deny", pid) in getattr(self, "deny_fail", set()): return (1, "", "ERROR: (gcloud.iam.policies.list) PERMISSION_DENIED: denied")
            return J(getattr(self, "deny", {}).get(pid, []))
        if a[:2] == ["projects", "describe"]:
            P = self.p[a[2]]; d = {"projectId": a[2], "projectNumber": P["num"]}
            if P["parent"]: d["parent"] = P["parent"]
            return J(d)
        if a[:2] == ["projects", "get-iam-policy"]: return J(self.p[a[2]]["iam"])
        if a[:2] == ["projects", "add-iam-policy-binding"]:
            self._bind(self.p[a[2]]["iam"], opt("--role"), opt("--member")); return (0, "", "")
        if a[:2] == ["projects", "remove-iam-policy-binding"]:
            return self._unbind(self.p[a[2]]["iam"], opt("--role"), opt("--member"))
        if a[:2] == ["services", "list"]: return J([{"config": {"name": x}} for x in sorted(self.p[pid]["apis"])])
        if a[:2] == ["services", "enable"]: self.p[pid]["apis"].add(a[2]); return (0, "", "")
        if a[:2] == ["iam", "list-testable-permissions"]:
            perms = set()
            import darts_infra as D
            for v in D.ROLE_PERMS.values(): perms |= set(v)
            tp = a[2].rsplit("/", 1)[-1]; self.testable_reads.append(tp)
            out = []
            for x in sorted(perms):
                e = {"name": x, "stage": "GA"}
                lvl = "NOT_SUPPORTED" if x in self.testable_unsupported else "SUPPORTED"
                if not (self.omit_supported and lvl == "SUPPORTED"): e["customRolesSupportLevel"] = lvl
                api = self.api_disabled.get(x)
                if api and (api not in self.p[tp]["apis"] or self.stale_reads > 0): e["apiDisabled"] = True
                out.append(e)
            if any(self.api_disabled.get(x) in self.p[tp]["apis"] for x in self.api_disabled) and self.stale_reads > 0: self.stale_reads -= 1
            return J(out)
        if a[:3] == ["iam", "service-accounts", "list"]:
            return J([{"email": e, "disabled": s["disabled"], "description": s["description"]} for e, s in self.p[pid]["sas"].items()])
        if a[:4] == ["iam", "service-accounts", "keys", "list"]:
            return J([{"name": "projects/x/serviceAccounts/y/keys/" + k, "validAfterTime": "2026-11-20T00:00:00Z", "disabled": False}
                      for k in self.p[pid]["sas"][opt("--iam-account")]["keys"]])
        if a[:3] == ["iam", "service-accounts", "get-iam-policy"]: return J(self.p[pid]["sas"][a[3]]["iam"])
        if a[:3] == ["iam", "service-accounts", "describe"]:
            s = self.p[pid]["sas"][a[3]]; return J({"email": a[3], "description": s["description"], "disabled": s["disabled"]})
        if a[:3] == ["iam", "service-accounts", "create"]:
            e = "%s@%s.iam.gserviceaccount.com" % (a[3], pid)
            if e in self.p[pid]["sas"]: return (1, "", "ERROR: ALREADY_EXISTS")
            self.p[pid]["sas"][e] = {"description": opt("--description"), "disabled": False, "keys": [], "iam": {"bindings": []}}; return (0, "", "")
        if a[:3] == ["iam", "service-accounts", "delete"]: del self.p[pid]["sas"][a[3]]; return (0, "", "")
        if a[:3] == ["iam", "service-accounts", "add-iam-policy-binding"]:
            self._bind(self.p[pid]["sas"][a[3]]["iam"], opt("--role"), opt("--member")); return (0, "", "")
        if a[:3] == ["iam", "service-accounts", "remove-iam-policy-binding"]:
            return self._unbind(self.p[pid]["sas"][a[3]]["iam"], opt("--role"), opt("--member"))
        if a[:3] == ["iam", "roles", "list"]:
            return J([{"name": "projects/%s/roles/%s" % (pid, r), "deleted": v.get("deleted", False)} for r, v in self.p[pid]["roles"].items()])
        if a[:3] == ["iam", "roles", "describe"] and a[3].startswith("roles/"):      # predefined role metadata (revision 11)
            v = getattr(self, "predef", {}).get(a[3])
            return J({"name": a[3], "includedPermissions": sorted(v), "stage": "GA"}) if v is not None else (1, "", "ERROR: NOT_FOUND: role")
        if a[:3] == ["run", "services", "list"]: return J(getattr(self, "workloads", {}).get((pid, "run"), []))
        if a[:2] == ["functions", "list"]: return J(getattr(self, "workloads", {}).get((pid, "functions"), []))
        if a[:3] == ["iam", "roles", "describe"]:
            v = self.p[pid]["roles"][a[3]]; return J(dict(v, name="projects/%s/roles/%s" % (pid, a[3])))
        if a[:3] == ["iam", "roles", "create"]:
            self.p[pid]["roles"][a[3]] = {"includedPermissions": sorted(opt("--permissions").split(",")), "stage": opt("--stage"),
                                          "description": opt("--description"), "title": opt("--title")}; return (0, "", "")
        if a[:3] == ["iam", "roles", "delete"]: self.p[pid]["roles"][a[3]]["deleted"] = True; return (0, "", "")
        W = ["iam", "workload-identity-pools"]
        if a[:3] == W + ["list"]:
            return J([{"name": "projects/%s/locations/global/workloadIdentityPools/%s" % (self.p[pid]["num"], n), "state": v["state"],
                       "description": v["description"]} for n, v in self.p[pid]["pools"].items()])
        if a[:3] == W + ["describe"]:
            v = self.p[pid]["pools"][a[3]]; return J({"name": a[3], "state": v["state"], "description": v["description"]})
        if a[:3] == W + ["create"]:
            self.p[pid]["pools"][a[3]] = {"state": "ACTIVE", "description": opt("--description"), "providers": {}}; return (0, "", "")
        if a[:3] == W + ["delete"]: self.p[pid]["pools"][a[3]]["state"] = "DELETED"; return (0, "", "")
        if a[:4] == W + ["providers", "list"]: return J(list(self.p[pid]["pools"][opt("--workload-identity-pool")]["providers"].values()))
        if a[:4] == W + ["providers", "describe"]: return J(self.p[pid]["pools"][opt("--workload-identity-pool")]["providers"][a[4]])
        if a[:4] == W + ["providers", "create-oidc"]:
            pool = opt("--workload-identity-pool")
            mapping = dict(kv.split("=", 1) for kv in opt("--attribute-mapping").split(","))
            self.p[pid]["pools"][pool]["providers"][a[4]] = {
                "name": "projects/%s/locations/global/workloadIdentityPools/%s/providers/%s" % (self.p[pid]["num"], pool, a[4]),
                "state": "ACTIVE", "attributeCondition": opt("--attribute-condition"), "attributeMapping": mapping,
                "oidc": {"issuerUri": opt("--issuer-uri")}, "description": opt("--description")}
            return (0, "", "")
        if a[:4] == W + ["providers", "delete"]:
            self.p[pid]["pools"][opt("--workload-identity-pool")]["providers"][a[4]]["state"] = "DELETED"; return (0, "", "")
        return (2, "", "ERROR: fake does not know: " + " ".join(a))

    @staticmethod
    def _bind(pol, role, member):
        for b in pol.setdefault("bindings", []):
            if b["role"] == role and not b.get("condition"):
                if member not in b["members"]: b["members"].append(member)
                return
        pol["bindings"].append({"role": role, "members": [member]})
    @staticmethod
    def _unbind(pol, role, member):
        for b in pol.get("bindings", []):
            if b["role"] == role and member in b["members"]:
                b["members"].remove(member)
                if not b["members"]: pol["bindings"].remove(b)
                return (0, "", "")
        return (1, "", "ERROR: NOT_FOUND: binding")

    def comparable(self):
        """State minus things rollback deliberately leaves (enabled APIs, soft-deleted tombstones)."""
        c = copy.deepcopy(self.p)
        for P in c.values():
            P.pop("apis")
            P["roles"] = {k: v for k, v in P["roles"].items() if not v.get("deleted")}
            P["pools"] = {k: v for k, v in P["pools"].items() if v["state"] != "DELETED"}
            for v in P["pools"].values(): v["providers"] = {k: x for k, x in v["providers"].items() if x["state"] != "DELETED"}
            for b in P["iam"]["bindings"]: b["members"] = sorted(b["members"])
            P["iam"]["bindings"] = sorted(P["iam"]["bindings"], key=lambda b: b["role"])
        return c
