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
import argparse, datetime, getpass, hashlib, hmac, json, os, re, secrets, subprocess, sys, urllib.error, urllib.parse, urllib.request

STG, PROD = "darts-scorer-staging", "darts-scorer-c9db4"
STG_INSTANCE = "darts-scorer-staging-default-rtdb"
PATHS = ("users", "games", "cams")
CONFIRM = "COMPARE PRODUCTION AUTH"

class Unverified(Exception): pass

# Revision 16: a failed external command used to be reported only as "failed (exit N)", which hid the cause (the
# Firebase CLI exits 2 for almost every error). Failures are now CLASSIFIED and carry one MASKED error line. Masking:
# e-mail addresses, tokens and URL query strings are removed; stdout of a failed command is never used or shown.
CLI_CLASSES = [
    ("CLI_AUTH", r"firebase login|Failed to authenticate|not logged in|No currently active project|credentials|reauth|invalid_grant|token.*(expired|revoked)"),
    ("PERMISSION", r"Permission denied|PERMISSION_DENIED|\b401\b|\b403\b|Unauthorized|does not have permission"),
    ("NOT_FOUND", r"\b404\b|not found|does not exist|Cannot find|Invalid project|No project"),
    ("CLI_USAGE", r"unknown option|unknown command|Unknown argument|is not a Firebase command|error: option|missing required"),
    ("NETWORK", r"ENOTFOUND|ECONNRESET|ETIMEDOUT|EAI_AGAIN|socket hang up|network|getaddrinfo"),
    ("API_DISABLED", r"SERVICE_DISABLED|has not been used in project|API .* disabled"),
]
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TOKEN_RX = re.compile(r"\b(ya29\.[\w.-]+|eyJ[\w-]+\.[\w-]+\.[\w-]+|[A-Za-z0-9_-]{40,})\b")

def mask(text):
    t = EMAIL_RX.sub("<email>", text or "")
    t = TOKEN_RX.sub("<token>", t)
    return re.sub(r"(https?://[^\s?]+)\?\S*", r"\1?<query>", t)

def classify(err):
    for name, rx in CLI_CLASSES:
        if re.search(rx, err or "", re.I): return name
    return "OTHER"

def last_line(err):
    lines = [l.strip() for l in (err or "").splitlines() if l.strip() and not l.strip().startswith(("Having trouble?", "i ", "\u2714"))]
    return mask(lines[-1])[:200] if lines else "no error output"

def sh(cmd):
    try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except FileNotFoundError: raise Unverified("%s: CLI_MISSING (%s is not installed or not on PATH)" % (" ".join(cmd[:3]), cmd[0]))
    except subprocess.TimeoutExpired: raise Unverified("%s: TIMEOUT after 300 s" % " ".join(cmd[:3]))
    if r.returncode != 0:
        raise Unverified("%s failed (exit %d, %s: %s)" % (" ".join(cmd[:3]), r.returncode, classify(r.stderr + "\n" + r.stdout), last_line(r.stderr or r.stdout)))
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

# ---------------------------------------------------------------------------------------------- --diagnose
INSTANCES_URL = "https://firebasedatabase.googleapis.com/v1beta/projects/%s/locations/-/instances"

def _probe_shape(raw):
    """Shape of a shallow read of '/': never the keys themselves except the three expected path names."""
    try: d = json.loads(raw or "null")
    except ValueError: return "not JSON"
    if d is None: return "null (empty database or no access)"
    if not isinstance(d, dict): return "not an object (%s)" % type(d).__name__
    return "object with %d top-level keys; users=%s games=%s cams=%s" % (len(d), *("yes" if k in d else "no" for k in PATHS))

def diagnose(run_cmd=None, http=None):
    """Revision 16: READ-ONLY, STAGING-ONLY diagnosis of the shallow-read failure. Prints tool presence, CLI login
    state (count only), the staging database instance(s) from the Realtime Database management API (metadata), and
    two probes of the shallow read of '/' (Firebase CLI and REST with the gcloud token), each as status + shape only.
    Returns (text, exit): 0 every step OK, 2 otherwise. Never prints database keys (other than whether users/games/cams
    exist at the top level), values, e-mail addresses or tokens. Production is not touched."""
    def default_run(cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300); return r.returncode, r.stdout, r.stderr
        except FileNotFoundError: return 127, "", "%s: command not found" % cmd[0]
        except subprocess.TimeoutExpired: return 124, "", "timeout"
    def default_http(url, headers):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r: return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e: return e.code, (e.read() or b"").decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as e: return 0, e.__class__.__name__
    run_cmd, http = run_cmd or default_run, http or default_http
    L, ok = ["Staging shallow-read diagnosis (read-only; staging only; no keys, values, e-mails or tokens)", ""], True
    def step(label, good, detail): 
        nonlocal ok
        ok = ok and good; L.append("  %-4s %-34s %s" % ("OK" if good else "FAIL", label, detail))
    c, o, e = run_cmd(["firebase", "--version"])
    step("Firebase CLI installed", c == 0, ("version " + o.strip()[:20]) if c == 0 else "%s: %s" % (classify(e), last_line(e)))
    c, o, e = run_cmd(["firebase", "login:list", "--non-interactive"])
    n = len(EMAIL_RX.findall(o)) if c == 0 else 0
    step("Firebase CLI login", c == 0 and n > 0, ("%d account(s) logged in" % n) if c == 0 else "%s: %s" % (classify(e + o), last_line(e or o)))
    c, o, e = run_cmd(["gcloud", "config", "get-value", "account"])
    step("gcloud account set", c == 0 and "@" in o, "yes" if c == 0 and "@" in o else "no")
    c, tok, e = run_cmd(["gcloud", "auth", "print-access-token"]); tok = tok.strip() if c == 0 else ""
    step("gcloud access token", bool(tok), "obtained (not shown)" if tok else "%s: %s" % (classify(e), last_line(e)))
    url = None
    if tok:
        st, body = http(INSTANCES_URL % STG, {"Authorization": "Bearer " + tok, "X-Goog-User-Project": STG})
        try: inst = (json.loads(body) or {}).get("instances", []) if st == 200 else None
        except ValueError: inst = None
        if inst is None: step("database instances (management API)", False, "HTTP %s: %s" % (st, classify(body) if st else body))
        else:
            want = [i for i in inst if i.get("name", "").endswith("/instances/" + STG_INSTANCE)]
            for i in inst:
                L.append("       instance %s: type %s, state %s, location %s" % (i.get("name", "?").rsplit("/", 1)[-1], i.get("type"), i.get("state"),
                                                                             (i.get("name", "").split("/locations/") + ["?"])[1].split("/")[0]))
            good = len(want) == 1 and want[0].get("state") == "ACTIVE"
            step("expected instance " + STG_INSTANCE, good, "found, ACTIVE" if good else "not found or not ACTIVE (%d instance(s) listed)" % len(inst))
            if want: url = want[0].get("databaseUrl")
    c, o, e = run_cmd(["firebase", "database:get", "/", "--shallow", "--project", STG, "--instance", STG_INSTANCE])
    step("CLI shallow read of /", c == 0, _probe_shape(o) if c == 0 else "exit %d, %s: %s" % (c, classify(e + "\n" + o), last_line(e or o)))
    if tok and url:
        st, body = http(url.rstrip("/") + "/.json?shallow=true", {"Authorization": "Bearer " + tok})
        step("REST shallow read of / (gcloud token)", st == 200, ("HTTP 200, " + _probe_shape(body)) if st == 200 else "HTTP %s: %s" % (st, classify(body)))
    elif tok: step("REST shallow read of /", False, "skipped: database URL not resolved")
    L += ["", "DIAGNOSIS: %s" % ("all steps OK" if ok else "see FAIL lines; nothing was changed")]
    return mask("\n".join(L)), (0 if ok else 2)

def main(argv=None, reader=None, interactive=True):
    ap = argparse.ArgumentParser(description="read-only staging data indicator check")
    ap.add_argument("--compare-production", action="store_true", help="ALSO read production Auth ids/e-mails (separate owner approval)")
    ap.add_argument("--diagnose", action="store_true", help="read-only, staging-only diagnosis of the database shallow-read step (revision 16)")
    a = ap.parse_args(argv)
    if a.diagnose:
        if a.compare_production: ap.error("--diagnose is staging-only; do not combine it with --compare-production")
        text, code = diagnose(); print(text); return code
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
