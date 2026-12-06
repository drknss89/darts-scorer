#!/usr/bin/env python3
"""Owner-only, READ-ONLY, privacy-preserving INDICATOR check for production data in staging (Phase I1 finding C4).
Revision 6: separated from the consolidated owner checks; two explicit modes.

  python3 proposals/infra/inspect/staging_isolation.py                       # STAGING ONLY (default)
  python3 proposals/infra/inspect/staging_isolation.py --compare-production  # ALSO reads production Auth ids/e-mails;
                                                                             # needs separate explicit owner approval and
                                                                             # a typed confirmation at the prompt
Default mode reads ONLY staging: Firebase Auth account ids, e-mails and creation times of darts-scorer-staging, shallow
key lists (no values) of /users, /games, /cams in the staging database, and the staging project's creation time.
It reads NOTHING from production. --compare-production additionally reads production Firebase Auth account ids and
e-mails (no other production data; the production database is never read). Nothing is written, deleted, exported or
saved; everything stays in memory, identifiers are reduced at once to HMAC-SHA256 values under a random key created
for this run and never shown, and only COUNTS are printed.

INDICATORS (each needs investigation; none is proof of an import):
  I-A staging accounts created before the staging project existed (normally only an Auth import keeps old creation
      times; clock or tooling anomalies are possible)                                                  [staging only]
  I-B staging /users keys with no staging account (user data without a matching sign-in)               [staging only]
  I-C staging Auth ids equal to production Auth ids (ids are generated per project; an import keeps them) [comparison]
  I-D staging /users keys equal to production Auth ids                                                  [comparison]
  I-E e-mails present in both projects, other than the owner's own (typed hidden, optional)             [comparison]
NOT DETECTABLE by this check (zero indicators is NOT proof of isolation): data copied under new ids or re-keyed,
game or history content copied into new records, accounts re-created by hand with the same e-mail when the owner's
exclusion list hides them, copies already deleted, and anything outside Auth, /users, /games and /cams.
Exit: 0 no indicators found (not proof) | 1 indicators found -> investigate | 2 UNVERIFIED (a read failed)
"""
import argparse, datetime, getpass, hashlib, hmac, json, os, secrets, subprocess, sys, urllib.error, urllib.parse, urllib.request

STG, PROD = "darts-scorer-staging", "darts-scorer-c9db4"
STG_INSTANCE = "darts-scorer-staging-default-rtdb"
PATHS = ("users", "games", "cams")
CONFIRM = "COMPARE PRODUCTION AUTH"

class Unverified(Exception): pass

def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0: raise Unverified("%s failed (exit %d)" % (" ".join(cmd[:3]), r.returncode))
    return r.stdout

def http_get(url, headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: raise Unverified("HTTP %s from %s" % (e.code, urllib.parse.urlsplit(url).netloc))
    except (urllib.error.URLError, OSError, ValueError) as e: raise Unverified("%s from %s" % (e.__class__.__name__, urllib.parse.urlsplit(url).netloc))

class Reader:
    """All external reads in one place (replaced by a fake in the tests). The production database is never read."""
    def __init__(self): self._tok = None
    def token(self):
        if self._tok is None: self._tok = sh(["gcloud", "auth", "print-access-token"]).strip()
        return self._tok
    def project_created(self, pid):
        return sh(["gcloud", "projects", "describe", pid, "--format=value(createTime)"]).strip()
    def auth_users(self, pid):
        out, page = [], None
        while True:
            q = {"maxResults": "500"}
            if page: q["nextPageToken"] = page
            d = http_get("https://identitytoolkit.googleapis.com/v1/projects/%s/accounts:batchGet?%s" % (pid, urllib.parse.urlencode(q)),
                         {"Authorization": "Bearer " + self.token(), "X-Goog-User-Project": pid})
            out += d.get("users", []); page = d.get("nextPageToken")
            if not page: return out
    def staging_shallow_keys(self, path):
        raw = sh(["firebase", "database:get", "/" + path, "--shallow", "--project", STG, "--instance", STG_INSTANCE])
        try: d = json.loads(raw or "null")
        except ValueError: raise Unverified("unparseable shallow read")
        if d is None: return []
        if not isinstance(d, dict): raise Unverified("unexpected shallow read shape")
        return list(d)

def ts(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()

def run(reader, compare=False, own_emails=()):
    key = secrets.token_bytes(32)                      # this run only; never stored or shown
    H = lambda v: hmac.new(key, v.encode(), hashlib.sha256).digest()
    res = {"mode": "staging + production Auth comparison" if compare else "staging only (production not read)", "status": {}, "counts": {}}
    def get(label, fn, *a):
        try: v = fn(*a); res["status"][label] = "OK"; return v
        except Unverified as e: res["status"][label] = "UNVERIFIED (%s)" % e; return None
    created = get("staging project creation time", reader.project_created, STG)
    su = get("staging Auth accounts", reader.auth_users, STG)
    keys = {k: get("staging /%s keys" % k, reader.staging_shallow_keys, k) for k in PATHS}
    pu = get("production Auth accounts (ids, e-mails only)", reader.auth_users, PROD) if compare else None
    sets = {}
    if su is not None:
        sets["s_uid"] = {H(u["localId"]) for u in su if u.get("localId")}
        sets["s_mail"] = {H(u["email"].lower()) for u in su if u.get("email")}
        res["counts"]["staging Auth accounts"] = len(sets["s_uid"])
    for k, v in keys.items():
        if v is not None: sets["s_" + k] = {H(x) for x in v}; res["counts"]["staging /%s keys" % k] = len(v)
    ind = {}
    if su is not None and created:
        try:
            t0 = ts(created) * 1000
            ind["I-A staging accounts created before the staging project"] = sum(1 for u in su if u.get("createdAt") and int(u["createdAt"]) < t0)
        except (ValueError, TypeError): ind["I-A staging accounts created before the staging project"] = None
    else: ind["I-A staging accounts created before the staging project"] = None
    ind["I-B staging /users keys without a staging account"] = len(sets["s_users"] - sets["s_uid"]) if "s_users" in sets and "s_uid" in sets else None
    if compare:
        own = {H(e.strip().lower()) for e in own_emails if e.strip()}
        if pu is not None:
            sets["p_uid"] = {H(u["localId"]) for u in pu if u.get("localId")}
            sets["p_mail"] = {H(u["email"].lower()) for u in pu if u.get("email")}
            res["counts"]["production Auth accounts"] = len(sets["p_uid"])
        both = lambda a, b: len(sets[a] & sets[b]) if a in sets and b in sets else None
        ind["I-C staging Auth ids equal to production Auth ids"] = both("s_uid", "p_uid")
        ind["I-D staging /users keys equal to production Auth ids"] = both("s_users", "p_uid")
        ind["I-E e-mails in both projects (owner's own excluded)"] = (len((sets["s_mail"] & sets["p_mail"]) - own)
                                                                     if "s_mail" in sets and "p_mail" in sets else None)
        res["own_emails_given"] = len(own)
    res["indicators"] = ind
    if any(v is None for v in ind.values()): res["verdict"], res["exit"] = "UNVERIFIED (a required read failed); not a pass", 2
    elif any(ind.values()): res["verdict"], res["exit"] = "INDICATORS FOUND: investigate (not proof of an import)", 1
    else: res["verdict"], res["exit"] = "NO INDICATORS FOUND by this %s check. This is NOT proof of isolation (see limits)." % (
        "comparison" if compare else "staging-only"), 0
    del key
    return res

def report(res):
    L = ["Staging data indicator check (read-only; counts only; no identifiers). Mode: " + res["mode"], ""]
    for k, v in res["status"].items(): L.append("  read      %-46s %s" % (k, v))
    L.append("")
    for k, v in res["counts"].items(): L.append("  count     %-46s %d" % (k, v))
    L.append("")
    for k, v in res["indicators"].items(): L.append("  indicator %-56s %s" % (k, "UNVERIFIED" if v is None else v))
    if "own_emails_given" in res: L.append("  owner e-mails excluded (hashed in memory): %d" % res["own_emails_given"])
    L += ["", "VERDICT: " + res["verdict"],
          "Limits: re-keyed or independently copied data, copied content in new records and deleted copies are not detectable."]
    return "\n".join(L)

def main(argv=None, reader=None, interactive=True):
    ap = argparse.ArgumentParser(description="read-only staging data indicator check")
    ap.add_argument("--compare-production", action="store_true", help="ALSO read production Auth ids/e-mails (separate owner approval)")
    a = ap.parse_args(argv)
    own = []
    if a.compare_production:
        if interactive:
            if not sys.stdin.isatty(): print("STOP: --compare-production needs an interactive terminal for the confirmation"); return 2
            if input("This reads production Firebase Auth account ids and e-mails into memory. Type '%s' to continue: " % CONFIRM) != CONFIRM:
                print("not confirmed; nothing was read"); return 2
            s = getpass.getpass("Optional: your own e-mail addresses used in BOTH projects, comma separated (hidden; Enter to skip): ")
            own = [x for x in s.split(",") if x.strip()]
    res = run(reader or Reader(), a.compare_production, own)
    print(report(res))
    return res["exit"]

if __name__ == "__main__":
    sys.exit(main())
