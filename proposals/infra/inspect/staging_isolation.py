#!/usr/bin/env python3
"""Owner-only, READ-ONLY, privacy-preserving check: was production user or game data ever copied into staging?
(Phase I1 finding C4, recorded as UNVERIFIED until this check runs.)

Run by Ryan in Cloud Shell with his own Google/Firebase login:
    python3 proposals/infra/inspect/staging_isolation.py

What it reads (never writes, never deletes, never exports, never saves a file):
  * Firebase Auth user lists of darts-scorer-staging and darts-scorer-c9db4 (Identity Toolkit accounts:batchGet,
    paged, owner token from `gcloud auth print-access-token`): user id, e-mail, creation time;
  * SHALLOW key lists (no values) of /users, /games, /cams in the STAGING database only (`firebase database:get
    --shallow`). Data minimization: nothing is read from the production database; production is read only for its
    Auth user ids and e-mails (needed for E1, E3, R1);
  * the creation time of the staging project.
Everything stays in memory. Identifiers are reduced at once to HMAC-SHA256 values under a random key created for
this run and never stored or shown, then only SET SIZES and OVERLAP COUNTS are compared. Nothing identifying (no
e-mail, user id, game code, token or record) is printed. Optionally Ryan can type (hidden) his own e-mail addresses
so that his own sign-ins in both projects are not counted as a copy; they are also only HMAC'd.

Evidence of a copy (any one is enough):
  E1 a staging Auth user id equals a production Auth user id (ids are per project; only an import keeps them);
  E2 a staging Auth account was created BEFORE the staging project existed (only an import can do that);
  E3 a staging /users key equals a production Auth user id (user data copied with its key).
Needs review: R1 e-mails present in both projects other than the owner's own; R2 staging /users keys with no staging
account. Informational: staging /games and /cams key counts.
Limits: data copied under NEW identifiers, or game content re-keyed, is not detectable by key comparison; this check
deliberately does not read record contents.
Exit: 0 no evidence of a copy | 1 evidence found | 2 UNVERIFIED (a read failed) | 3 review needed
"""
import datetime, getpass, hashlib, hmac, json, os, secrets, subprocess, sys, urllib.error, urllib.parse, urllib.request

STG, PROD = "darts-scorer-staging", "darts-scorer-c9db4"
INSTANCES = {STG: "darts-scorer-staging-default-rtdb", PROD: os.environ.get("DARTS_PROD_INSTANCE", "darts-scorer-c9db4-default-rtdb")}
PATHS = ("users", "games", "cams")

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
    """All external reads in one place (replaced by a fake in the tests)."""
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
    def shallow_keys(self, pid, path):
        raw = sh(["firebase", "database:get", "/" + path, "--shallow", "--project", pid, "--instance", INSTANCES[pid]])
        try: d = json.loads(raw or "null")
        except ValueError: raise Unverified("unparseable shallow read")
        if d is None: return []
        if not isinstance(d, dict): raise Unverified("unexpected shallow read shape")
        return list(d)

def ts(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()

def run(reader, own_emails=()):
    key = secrets.token_bytes(32)                      # this run only; never stored or shown
    H = lambda v: hmac.new(key, v.encode(), hashlib.sha256).digest()
    res = {"status": {}, "counts": {}}
    def get(label, fn, *a):
        try: v = fn(*a); res["status"][label] = "OK"; return v
        except Unverified as e: res["status"][label] = "UNVERIFIED (%s)" % e; return None
    created = get("staging project creation time", reader.project_created, STG)
    au = {p: get("Auth users %s" % p, reader.auth_users, p) for p in (STG, PROD)}
    keys = {(STG, k): get("/%s keys %s" % (k, STG), reader.shallow_keys, STG, k) for k in PATHS}
    own = {H(e.strip().lower()) for e in own_emails if e.strip()}
    sets = {}
    for p, users in au.items():
        if users is None: continue
        sets[(p, "uid")] = {H(u["localId"]) for u in users if u.get("localId")}
        sets[(p, "email")] = {H(u["email"].lower()) for u in users if u.get("email")}
    for (p, k), v in keys.items():
        if v is not None: sets[(p, k)] = {H(x) for x in v}
    c = res["counts"]
    for p in (STG, PROD):
        for k in ("uid",) + PATHS:
            if (p, k) in sets: c["%s %s" % (p, "Auth accounts" if k == "uid" else "/" + k + " keys")] = len(sets[(p, k)])
    def both(a, b): return len(sets[a] & sets[b]) if a in sets and b in sets else None
    ev = {"E1 staging Auth ids equal to production Auth ids": both((STG, "uid"), (PROD, "uid")),
          "E3 staging /users keys equal to production Auth ids": both((STG, "users"), (PROD, "uid"))}
    if au[STG] is not None and created:
        try:
            t0 = ts(created) * 1000
            ev["E2 staging accounts created before the staging project"] = sum(1 for u in au[STG] if u.get("createdAt") and int(u["createdAt"]) < t0)
        except (ValueError, TypeError): ev["E2 staging accounts created before the staging project"] = None
    else: ev["E2 staging accounts created before the staging project"] = None
    rv = {"R1 e-mails in both projects (excluding the owner's own)": (len((sets[(STG, "email")] & sets[(PROD, "email")]) - own)
                                                                    if (STG, "email") in sets and (PROD, "email") in sets else None),
          "R2 staging /users keys without a staging account": (len(sets[(STG, "users")] - sets[(STG, "uid")])
                                                              if (STG, "users") in sets and (STG, "uid") in sets else None)}
    info = {"I1 staging /games keys": len(sets[(STG, "games")]) if (STG, "games") in sets else None,
            "I2 staging /cams keys": len(sets[(STG, "cams")]) if (STG, "cams") in sets else None}
    res.update(evidence=ev, review=rv, info=info, own_emails_given=len(own))
    if any(v for v in ev.values()): res["verdict"], res["exit"] = "EVIDENCE OF A PRODUCTION COPY", 1
    elif any(v is None for v in list(ev.values()) + list(rv.values())): res["verdict"], res["exit"] = "UNVERIFIED (a required read failed)", 2
    elif any(v for v in rv.values()): res["verdict"], res["exit"] = "REVIEW NEEDED", 3
    else: res["verdict"], res["exit"] = "NO EVIDENCE OF A PRODUCTION COPY (key-level check; see limits)", 0
    del key
    return res

def report(res):
    L = ["Staging isolation check (read-only; counts only; no identifiers)", ""]
    for k, v in res["status"].items(): L.append("  read  %-40s %s" % (k, v))
    L.append("")
    for k, v in res["counts"].items(): L.append("  count %-48s %d" % (k, v))
    for title, d in (("evidence", res["evidence"]), ("review", res["review"]), ("info", res["info"])):
        L.append("")
        for k, v in d.items(): L.append("  %-7s %-62s %s" % (title, k, "UNVERIFIED" if v is None else v))
    L += ["", "  owner e-mails excluded (hashed in memory): %d" % res["own_emails_given"], "", "VERDICT: " + res["verdict"]]
    return "\n".join(L)

def main(argv=None, reader=None, ask=True):
    own = []
    if ask and sys.stdin.isatty():
        s = getpass.getpass("Optional: your own e-mail addresses used in BOTH projects, comma separated (hidden; Enter to skip): ")
        own = [x for x in s.split(",") if x.strip()]
    res = run(reader or Reader(), own)
    print(report(res))
    return res["exit"]

if __name__ == "__main__":
    sys.exit(main())
